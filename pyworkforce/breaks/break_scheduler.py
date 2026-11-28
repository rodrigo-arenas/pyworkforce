from itertools import accumulate
from numbers import Integral
from operator import index

import numpy as np
import pandas as pd
from ortools.sat.python import cp_model

from pyworkforce.base import BaseWorkforce
from pyworkforce.shifts import validate_shift_coverage
from pyworkforce.utils._cp_sat import add_enforced, method, objective_value
from pyworkforce.utils.validation import check_positive_float, check_positive_integer


class BreakScheduler(BaseWorkforce):
    """
    Schedules breaks for agent slots within each shift to maintain minimum
    coverage throughout the planning horizon.

    Each shift/day combination has ``scheduled_resources[shift][day]`` anonymous
    agent slots. The solver assigns a start period to every break for every slot
    while enforcing:

    * **Break window** – each break must start at least ``min_start_after``
      periods into the shift and must finish at least ``max_end_before`` periods
      before the shift ends. Offsets are measured from the first and last
      active periods. A break must fit entirely within active periods,
      including when the shift has a gap.
    * **No overlap** – two breaks assigned to the same slot cannot overlap.
    * **Coverage** – at every period the number of agents *on break* must not
      exceed ``total_scheduled − min_coverage``.

    Parameters
    ----------
    num_days : int
        Number of days in the planning horizon.
    periods : int
        Number of periods per day (e.g. 48 for 30-minute slots in a 24-hour day).
    shifts_coverage : dict
        ``{"shift_name": coverage_array}`` where ``coverage_array`` has length
        ``periods`` and uses 1 when the shift is active, otherwise 0.
    scheduled_resources : dict
        ``{"shift_name": [count_day0, count_day1, …]}`` — number of agent slots
        per shift per day (typically the output of the scheduling step).
    breaks : list[dict]
        Each element defines one break type::

            {
                "name":             str,   # unique identifier
                "duration_periods": int,   # length of the break in periods
                "min_start_after":  int,   # periods into shift before break may start (default 0)
                "max_end_before":   int,   # periods remaining after break must end (default 0)
            }

    min_coverage : list
        2-D array ``[num_days][periods]`` — minimum agents that must remain
        available (not on break) at each period.  Pass the same
        ``required_resources`` array used in the scheduling step to preserve
        the service level agreed there.
    max_search_time : float, default 120.0
        Maximum solver wall-clock time in seconds.
    num_search_workers : int, default 2
        Number of parallel search workers.

    Attributes
    ----------
    solution_ : dict or None
        Populated by :meth:`solve`.

    Examples
    --------
    >>> from pyworkforce.breaks import BreakScheduler
    >>> shifts_coverage = {"Morning": [0, 0, 1, 1, 1, 1, 1, 1, 0, 0]}
    >>> scheduled_resources = {"Morning": [5]}
    >>> breaks = [{"name": "Lunch", "duration_periods": 1,
    ...            "min_start_after": 1, "max_end_before": 1}]
    >>> min_coverage = [[0, 0, 3, 3, 3, 3, 3, 3, 0, 0]]
    >>> scheduler = BreakScheduler(
    ...     num_days=1, periods=10,
    ...     shifts_coverage=shifts_coverage,
    ...     scheduled_resources=scheduled_resources,
    ...     breaks=breaks,
    ...     min_coverage=min_coverage,
    ... )
    >>> result = scheduler.solve()
    >>> result["status"] in ("OPTIMAL", "FEASIBLE")
    True
    """

    def __init__(
        self,
        num_days: int,
        periods: int,
        shifts_coverage: dict,
        scheduled_resources: dict,
        breaks: list,
        min_coverage: list,
        max_search_time: float = 120.0,
        num_search_workers: int = 2,
    ):
        check_positive_integer("num_days", num_days)
        check_positive_integer("periods", periods)
        check_positive_float("max_search_time", max_search_time)
        check_positive_integer("num_search_workers", num_search_workers)

        if not shifts_coverage:
            raise ValueError("shifts_coverage must not be empty")

        missing = set(shifts_coverage) - set(scheduled_resources)
        if missing:
            raise ValueError(f"scheduled_resources is missing keys for shifts: {sorted(missing)}")

        extra = set(scheduled_resources) - set(shifts_coverage)
        if extra:
            raise ValueError(f"scheduled_resources contains unknown shifts: {sorted(extra)}")

        for s, counts in scheduled_resources.items():
            if len(counts) != num_days:
                raise ValueError(
                    f"scheduled_resources['{s}'] has length {len(counts)}, expected {num_days}"
                )

        validate_shift_coverage(dict(shifts_coverage), num_periods=periods)

        if len(min_coverage) != num_days:
            raise ValueError(f"min_coverage has {len(min_coverage)} rows, expected {num_days}")
        for d, row in enumerate(min_coverage):
            if len(row) != periods:
                raise ValueError(f"min_coverage[{d}] has length {len(row)}, expected {periods}")

        if not breaks:
            raise ValueError("breaks must not be empty")

        break_names = [b.get("name") for b in breaks]
        if any(n is None for n in break_names):
            raise ValueError("every break must have a 'name' key")
        if len(break_names) != len(set(break_names)):
            raise ValueError("break names must be unique")

        for b in breaks:
            if "duration_periods" not in b:
                raise ValueError(f"break '{b['name']}' is missing 'duration_periods'")
            check_positive_integer(f"break '{b['name']}' duration_periods", b["duration_periods"])
            for field in ("min_start_after", "max_end_before"):
                val = b.get(field, 0)
                if val < 0:
                    raise ValueError(f"break '{b['name']}' {field} must be >= 0, got {val}")

        for s, cov in shifts_coverage.items():
            covered = [p for p, v in enumerate(cov) if v == 1]
            if not covered:
                raise ValueError(f"shift '{s}' has no active periods in shifts_coverage")
            s_len = covered[-1] - covered[0] + 1
            for b in breaks:
                min_after = b.get("min_start_after", 0)
                max_before = b.get("max_end_before", 0)
                dur = b["duration_periods"]
                if min_after + max_before + dur > s_len:
                    raise ValueError(
                        f"break '{b['name']}' (duration={dur}, min_start_after={min_after}, "
                        f"max_end_before={max_before}) cannot fit in shift '{s}' "
                        f"whose first and last active periods span {s_len} periods"
                    )

        self.num_days = num_days
        self.periods = periods
        self.shifts_coverage = shifts_coverage
        self.scheduled_resources = scheduled_resources
        self.breaks = breaks
        self.min_coverage = min_coverage
        self.max_search_time = max_search_time
        self.num_search_workers = num_search_workers
        self.solution_ = None
        self._coverage_snapshot = None

    def solve(self) -> dict:
        """
        Run the CP-SAT solver to assign break start periods.

        Returns
        -------
        dict
            A dictionary with the following keys:

            ``status`` : str
                Solver status (``"OPTIMAL"``, ``"FEASIBLE"``, or
                ``"INFEASIBLE"``).
            ``cost`` : float
                Objective value (0.0 for feasible solutions; −1 when
                infeasible, since no objective is defined).
            ``break_schedule`` : list[dict]
                One entry per (shift, day, slot, break).  Each entry has
                ``shift``, ``day``, ``slot``, ``break_name``,
                ``start_period`` (inclusive), and ``end_period``
                (exclusive: ``start_period + duration_periods``).

        Raises
        ------
        ValueError
            If minimum coverage exceeds scheduled staffing at any period.
        """
        self._coverage_snapshot = None
        self.solution_ = None

        # Use Python integers for exact arithmetic across signed and unsigned inputs.
        scheduled_resources = {
            s: [index(count) for count in counts]
            for s, counts in self.scheduled_resources.items()
        }
        min_coverage = [
            [int(count) if isinstance(count, Integral) else count for count in row]
            for row in self.min_coverage
        ]

        total_scheduled = [[0] * self.periods for _ in range(self.num_days)]
        for s, cov in self.shifts_coverage.items():
            for d, count in enumerate(scheduled_resources[s]):
                for p, active in enumerate(cov):
                    if active == 1:
                        total_scheduled[d][p] += count

        for d in range(self.num_days):
            for p in range(self.periods):
                min_cov = min_coverage[d][p]
                sched_at_p = total_scheduled[d][p]
                if min_cov > sched_at_p:
                    raise ValueError(
                        f"min_coverage[{d}][{p}]={min_cov} exceeds "
                        f"total scheduled={sched_at_p} at day={d}, period={p}"
                    )

        break_by_name = {b["name"]: b for b in self.breaks}
        start_domains = {}
        for s, cov in self.shifts_coverage.items():
            if not any(count > 0 for count in scheduled_resources[s]):
                continue
            active = [p for p, value in enumerate(cov) if value == 1]
            inactive_counts = list(accumulate((value != 1 for value in cov), initial=0))
            for b_name, b in break_by_name.items():
                dur = b["duration_periods"]
                earliest = active[0] + b.get("min_start_after", 0)
                latest = active[-1] - b.get("max_end_before", 0) - dur + 1
                # Equal prefix counts mean the entire break is active.
                starts = [p for p in range(earliest, latest + 1) if inactive_counts[p] == inactive_counts[p + dur]]
                if not starts:
                    return self._store_no_plan("INFEASIBLE")
                domain = method(cp_model.Domain, "from_values")(starts)
                start_domains[s, b_name] = domain, starts[0], starts[-1]

        sch_model = cp_model.CpModel()
        start_vars = {}
        for s in self.shifts_coverage:
            for d in range(self.num_days):
                n_slots = scheduled_resources[s][d]

                for i in range(n_slots):
                    slot_ivars = []

                    for b in self.breaks:
                        b_name = b["name"]
                        dur = b["duration_periods"]
                        domain, valid_lo, valid_hi = start_domains[s, b_name]

                        key = (s, d, i, b_name)
                        start_var = method(sch_model, "new_int_var_from_domain")(domain, f"start_{s}_{d}_{i}_{b_name}")
                        end_var = method(sch_model, "new_int_var")(valid_lo + dur, valid_hi + dur, f"end_{s}_{d}_{i}_{b_name}")
                        ivar = method(sch_model, "new_interval_var")(start_var, dur, end_var, f"ivar_{s}_{d}_{i}_{b_name}")

                        start_vars[key] = start_var
                        slot_ivars.append(ivar)

                    if len(slot_ivars) > 1:
                        method(sch_model, "add_no_overlap")(slot_ivars)

        # Coverage constraints
        for d in range(self.num_days):
            for p in range(self.periods):
                sched_at_p = total_scheduled[d][p]
                if sched_at_p == 0:
                    continue

                slack = sched_at_p - min_coverage[d][p]
                covers_vars = []

                for s, cov in self.shifts_coverage.items():
                    if cov[p] != 1:
                        continue
                    for i in range(scheduled_resources[s][d]):
                        for b in self.breaks:
                            b_name = b["name"]
                            dur = b["duration_periods"]
                            key = (s, d, i, b_name)
                            start_var = start_vars[key]
                            _, valid_lo, valid_hi = start_domains[s, b_name]

                            # break covers period p iff start ∈ [p - dur + 1, p]
                            window_lo = max(valid_lo, p - dur + 1)
                            window_hi = min(valid_hi, p)

                            if window_lo > window_hi:
                                continue  # break can never cover this period

                            covers = method(sch_model, "new_bool_var")(f"cov_{s}_{d}_{i}_{b_name}_{p}")

                            can_be_before = window_lo > valid_lo
                            can_be_after = window_hi < valid_hi

                            if not can_be_before and not can_be_after:
                                # window == full domain: break always covers this period
                                method(sch_model, "add")(covers == 1)
                            elif not can_be_before:
                                # start is always >= window_lo; covers ↔ start ≤ window_hi
                                add_enforced(sch_model, start_var <= window_hi, covers)
                                add_enforced(sch_model, start_var > window_hi, method(covers, "negated")())
                            elif not can_be_after:
                                # start is always ≤ window_hi; covers ↔ start >= window_lo
                                add_enforced(sch_model, start_var >= window_lo, covers)
                                add_enforced(sch_model, start_var < window_lo, method(covers, "negated")())
                            else:
                                # Two-sided: covers ↔ start ∈ [window_lo, window_hi]
                                add_enforced(sch_model, start_var >= window_lo, covers)
                                add_enforced(sch_model, start_var <= window_hi, covers)

                                out_lo = method(sch_model, "new_bool_var")(f"ol_{s}_{d}_{i}_{b_name}_{p}")
                                add_enforced(sch_model, start_var < window_lo, out_lo)
                                add_enforced(sch_model, start_var >= window_lo, method(out_lo, "negated")())

                                out_hi = method(sch_model, "new_bool_var")(f"oh_{s}_{d}_{i}_{b_name}_{p}")
                                add_enforced(sch_model, start_var > window_hi, out_hi)
                                add_enforced(sch_model, start_var <= window_hi, method(out_hi, "negated")())

                                # NOT covers → out_lo OR out_hi
                                method(sch_model, "add_bool_or")([covers, out_lo, out_hi])
                                method(sch_model, "add_implication")(covers, method(out_lo, "negated")())
                                method(sch_model, "add_implication")(covers, method(out_hi, "negated")())

                            covers_vars.append(covers)

                if covers_vars:
                    method(sch_model, "add")(sum(covers_vars) <= slack)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = self.max_search_time
        solver.parameters.num_search_workers = self.num_search_workers

        status = method(solver, "solve")(sch_model)

        if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            break_schedule = []
            on_break = np.zeros((self.num_days, self.periods), dtype=np.int64)
            for (s, d, i, b_name), start_var in start_vars.items():
                dur = break_by_name[b_name]["duration_periods"]
                start_val = method(solver, "value")(start_var)
                on_break[d, start_val:start_val + dur] += 1
                break_schedule.append({
                    "shift": s,
                    "day": d,
                    "slot": i,
                    "break_name": b_name,
                    "start_period": start_val,
                    "end_period": start_val + dur,
                })

            required = np.array(min_coverage)
            if np.issubdtype(required.dtype, np.signedinteger):
                required = required.astype(np.int64, copy=False)
            self._coverage_snapshot = (
                required,
                np.asarray(total_scheduled, dtype=np.int64),
                on_break,
            )
            self.solution_ = {
                "status": method(solver, "status_name")(status),
                "cost": objective_value(solver),
                "break_schedule": break_schedule,
            }
            return self.solution_

        return self._store_no_plan(method(solver, "status_name")(status))

    def _store_no_plan(self, status):
        self.solution_ = {
            "status": status,
            "cost": -1,
            "break_schedule": [
                {
                    "shift": "Unknown",
                    "day": -1,
                    "slot": -1,
                    "break_name": "Unknown",
                    "start_period": -1,
                    "end_period": -1,
                }
            ],
        }
        return self.solution_

    def coverage(self, required_resources=None) -> pd.DataFrame:
        """Return staffing after breaks for every day and period of the last solve.

        Columns are day, period, required, scheduled, on_break, available, and
        shortfall. Day and period are zero-based and ordered chronologically.
        Available is scheduled minus on_break. Shortfall is the positive part
        of required minus available.

        By default, use the minimum coverage from the solved plan. To compare
        against other demand without re-solving, pass a (num_days, periods)
        array of non-negative 64-bit integers. Raises RuntimeError before a
        successful solve or when the last solve did not produce a plan.
        """
        if self._coverage_snapshot is None:
            raise RuntimeError("coverage requires a successful break schedule")

        required, scheduled, on_break = self._coverage_snapshot
        num_days, periods = required.shape
        if required_resources is not None:
            demand = np.asarray(required_resources, dtype=object)
            max_count = np.iinfo(np.int64).max
            if demand.shape != required.shape or any(
                isinstance(n, bool) or not isinstance(n, Integral) or not 0 <= n <= max_count for n in demand.flat
            ):
                raise ValueError(
                    "required_resources must match the solved shape and contain non-negative 64-bit integers"
                )
            required = demand.astype(np.int64)

        available = scheduled - on_break
        return pd.DataFrame({
            "day": np.repeat(np.arange(num_days, dtype=np.int64), periods),
            "period": np.tile(np.arange(periods, dtype=np.int64), num_days),
            "required": required.ravel(),
            "scheduled": scheduled.ravel(),
            "on_break": on_break.ravel(),
            "available": available.ravel(),
            "shortfall": (np.maximum(required, available) - available).ravel(),
        }, copy=True)
