from fractions import Fraction
from math import gcd, lcm
from numbers import Integral, Real
from time import monotonic

import pandas as pd
from ortools.sat.python import cp_model

from pyworkforce.scheduling.base import BaseShiftScheduler
from pyworkforce.utils._cp_sat import method, objective_value


class MinAbsDifference(BaseShiftScheduler):
    def __init__(self, num_days: int,
                 periods: int,
                 shifts_coverage: dict,
                 required_resources: list,
                 max_period_concurrency: int,
                 max_shift_concurrency: int,
                 max_search_time: float = 120.0,
                 num_search_workers=2,
                 *, shift_limits=None):
        """
        Minimizes the total absolute difference between required resources per
        period and resources scheduled by the solver.

        Parameters
        ----------

        num_days: int,
            Number of days to schedule.
        periods: int,
            Number of working periods in a day.
        shifts_coverage: dict,
            Dictionary of the form ``{"shift_name": shift_array}``, where each
            ``shift_array`` has length ``periods`` and uses 1 when the shift
            covers a period, otherwise 0.
        required_resources: list,
            Array of size ``[days, periods]``.
        max_period_concurrency: int,
            Maximum resources allowed in any period and day.
        max_shift_concurrency: int,
            Maximum resources allowed in the same shift.
        max_search_time: float, default = 120
            Maximum time, in seconds, to search for a solution.
        num_search_workers: int, default = 2
            Number of workers used to search for a solution.
        shift_limits: dict, optional
            Inclusive staffing bounds by ``(day, shift_name)``.
        """

        super().__init__(num_days,
                         periods,
                         shifts_coverage,
                         required_resources,
                         max_period_concurrency,
                         max_shift_concurrency,
                         max_search_time,
                         num_search_workers,
                         shift_limits=shift_limits)

    def solve(self):
        """
        Runs the optimization solver

        Returns
        -------
        solution: dict,
            Dictionary with optimization status, scheduled resources by day and
            shift, and final objective value.
        """
        sch_model = cp_model.CpModel()

        resources = self._shift_variables(sch_model)
        gaps = []
        capacity = self.max_period_concurrency
        for day in range(self.num_days):
            for period in range(self.num_periods):
                scheduled = sum(resources[day, s] * self.shifts_coverage_matrix[s][period] for s in range(self.num_shifts))
                method(sch_model, "add")(scheduled <= capacity)
                required = self.required_resources[day][period]
                # The largest gap occurs at one end of the feasible staffing interval.
                max_gap = max(abs(required), abs(capacity - required))
                gap = method(sch_model, "new_int_var")(0, max_gap, f'gap_d{day}p{period}')
                method(sch_model, "add_abs_equality")(gap, scheduled - required)
                gaps.append(gap)

        method(sch_model, "minimize")(sum(gaps))

        self.solver.parameters.max_time_in_seconds = self.max_search_time
        self.solver.parameters.num_search_workers = self.num_search_workers

        self.status = method(self.solver, "solve")(sch_model)

        if self.status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            resources_shifts = []
            for d in range(self.num_days):
                for s in range(self.num_shifts):
                    resources_shifts.append({
                        "day": d,
                        "shift": self.shifts[s],
                        "resources": method(self.solver, "value")(resources[d][s])})

            solution = {"status": method(self.solver, "status_name")(self.status),
                        "cost": objective_value(self.solver),
                        "resources_shifts": resources_shifts}
        else:
            solution = {"status": method(self.solver, "status_name")(self.status),
                        "cost": -1,
                        "resources_shifts": [{'day': -1, 'shift': 'Unknown', 'resources': -1}]}

        return self._record_solution(solution)


class MinRequiredResources(BaseShiftScheduler):
    def __init__(self, num_days: int,
                 periods: int,
                 shifts_coverage: dict,
                 required_resources: list,
                 max_period_concurrency: int,
                 max_shift_concurrency: int,
                 cost_dict: dict = None,
                 max_search_time: float = 240.0,
                 num_search_workers: int = 2,
                 *, shift_limits=None, allow_shortfall: bool = False):
        """
        Minimizes the weighted number of scheduled resources while ensuring that
        every period has at least the required number of resources by default.

        With ``allow_shortfall=True``, first minimize total unmet demand and then
        minimize assignment cost among schedules with that minimum shortfall.

        Parameters
        ----------

        num_days: int,
            Number of days to schedule.
        periods: int,
            Number of working periods in a day.
        shifts_coverage: dict,
            Dictionary of the form ``{"shift_name": shift_array}``, where each
            ``shift_array`` has length ``periods`` and uses 1 when the shift
            covers a period, otherwise 0.
        required_resources: list,
            Array of size ``[days, periods]``.
        max_period_concurrency: int,
            Maximum resources allowed in any period and day.
        max_shift_concurrency: int,
            Maximum resources allowed in the same shift.
        cost_dict: dict, default = None
            Dictionary of the form ``{shift: cost_value}``. It must contain the
            same shifts as ``shifts_coverage``.
        max_search_time: float, default = 240
            Maximum time, in seconds, to search for a solution.
        num_search_workers: int, default = 2
            Number of workers used to search for a solution.
        shift_limits: dict, optional
            Inclusive staffing bounds by ``(day, shift_name)``.
        allow_shortfall: bool, default = False
            Allow unmet demand while keeping period capacity and shift limits
            mandatory. Both optimization stages share the search time limit.
            Use :meth:`coverage` to inspect unmet demand by period.
        """

        super().__init__(num_days,
                         periods,
                         shifts_coverage,
                         required_resources,
                         max_period_concurrency,
                         max_shift_concurrency,
                         max_search_time,
                         num_search_workers,
                         shift_limits=shift_limits)

        if not isinstance(allow_shortfall, bool):
            raise ValueError("allow_shortfall must be a boolean")
        self.allow_shortfall = allow_shortfall
        if allow_shortfall:
            # Close floating-point costs may differ by less than CP-SAT's default tolerances.
            self.solver.parameters.absolute_gap_limit = 0.0
            self.solver.parameters.mip_wanted_precision = 0.0

        if cost_dict is None:
            self.cost_dict = dict.fromkeys(self.shifts, 1)
        else:
            self.cost_dict = cost_dict

        if set(sorted(self.shifts)) == set(sorted(list(self.cost_dict.keys()))):
            self.df_cost_matrix = pd.DataFrame.from_records([self.cost_dict])
        else:
            raise KeyError('cost_dict must have the same keys as shifts_coverage')

    def solve(self):
        """
        Runs the optimization solver

        Returns
        -------
        solution: dict,
            Dictionary with the status on the optimization, the resources to schedule per day and the
            final value of the cost function
        """
        sch_model = cp_model.CpModel()

        resources = self._shift_variables(sch_model)

        add = method(sch_model, "add")
        shortfalls = []
        for day in range(self.num_days):
            for period in range(self.num_periods):
                scheduled = sum(
                    resources[day, s] * self.shifts_coverage_matrix[s][period]
                    for s in range(self.num_shifts)
                )
                add(scheduled <= self.max_period_concurrency)
                required = self.required_resources[day][period]
                if self.allow_shortfall:
                    # Demand above capacity is an unavoidable constant in the objective.
                    target = min(required, self.max_period_concurrency)
                    if target > 0:
                        shortfall = method(sch_model, "new_int_var")(0, target, f"shortfall_d{day}p{period}")
                        add(scheduled + shortfall >= target)
                        shortfalls.append(shortfall)
                else:
                    add(scheduled >= required)

        weights = {shift: self.df_cost_matrix[shift].item() for shift in self.shifts}
        objective_weights, report_weights, exact_cost = (
            self._objective_weights(weights) if self.allow_shortfall else (weights, None, True)
        )
        assignment_cost = sum(
            resources[day, s] * objective_weights[shift]
            for day in range(self.num_days)
            for s, shift in enumerate(self.shifts)
        )
        self.solver.parameters.max_time_in_seconds = self.max_search_time
        self.solver.parameters.num_search_workers = self.num_search_workers

        if shortfalls:
            solution = self._solve_with_shortfall(
                sch_model, resources, sum(shortfalls), assignment_cost, report_weights, exact_cost,
            )
        else:
            method(sch_model, "minimize")(assignment_cost)
            self.status = method(self.solver, "solve")(sch_model)
            solution = self._cost_solution(resources, report_weights, exact_cost)
        if self.allow_shortfall and self.status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            cost = solution["cost"]
            try:
                solution["cost"] = float(cost)
            except OverflowError:
                solution["cost"] = float("-inf" if cost < 0 else "inf")
        return self._record_solution(solution)

    def _objective_weights(self, weights):
        if not all(isinstance(weight, Real) for weight in weights.values()):
            return weights, weights, False
        try:
            # Interpret floating-point input using its shortest decimal spelling.
            rational = {
                shift: Fraction(int(weight)) if isinstance(weight, Integral) else Fraction(str(weight))
                for shift, weight in weights.items()
            }
        except ValueError:
            return weights, weights, False

        denominator = lcm(*(weight.denominator for weight in rational.values()))
        integers = {
            shift: weight.numerator * (denominator // weight.denominator)
            for shift, weight in rational.items()
        }
        factor = gcd(*integers.values()) or 1
        scaled = {shift: weight // factor for shift, weight in integers.items()}

        limits = self.shift_limits if self.shift_limits is not None else {}
        max_activity = sum(
            abs(scaled[shift]) * max(1, int(limits.get((day, shift), (0, self.max_shift_concurrency))[1]))
            for day in range(self.num_days)
            for shift in self.shifts
        )
        # CP-SAT reserves half of int64 for comparing objective and constraint bounds.
        if max_activity <= (2**63 - 1) // 2:
            return scaled, rational, True
        magnitude = max(map(abs, rational.values()))
        approximate = {shift: float(weight / magnitude) for shift, weight in rational.items()}
        return approximate, rational, False

    def _solve_with_shortfall(self, model, resources, shortfall, assignment_cost, weights, exact_cost):
        solve = method(self.solver, "solve")
        minimize = method(model, "minimize")
        minimize(shortfall)
        deadline = monotonic() + self.max_search_time
        first_status = solve(model)
        self.status = first_status
        if first_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return self._solution(resources)

        # Save the plan before another solve can overwrite the solver's response.
        self.status = cp_model.FEASIBLE
        incumbent = self._solution(resources, weights)
        if first_status == cp_model.FEASIBLE:
            return incumbent

        optimal_shortfall = method(self.solver, "value")(shortfall)
        method(model, "add")(shortfall == optimal_shortfall)
        add_hint = method(model, "add_hint")
        for var, row in zip(resources.flat, incumbent["resources_shifts"], strict=True):
            add_hint(var, row["resources"])
        minimize(assignment_cost)
        remaining = deadline - monotonic()
        if remaining <= 0:
            return incumbent

        self.solver.parameters.max_time_in_seconds = remaining
        self.status = solve(model)
        if self.status == cp_model.UNKNOWN:
            self.status = cp_model.FEASIBLE
            return incumbent
        solution = self._cost_solution(resources, weights, exact_cost)
        if self.status == cp_model.FEASIBLE and incumbent["cost"] < solution["cost"]:
            return incumbent
        return solution

    def _cost_solution(self, resources, weights, exact_cost):
        # The fallback solver optimizes a rounded representation of assignment cost.
        if self.status == cp_model.OPTIMAL and not exact_cost:
            self.status = cp_model.FEASIBLE
        return self._solution(resources, weights)

    def _solution(self, resources, weights=None):
        status = method(self.solver, "status_name")(self.status)
        if self.status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return {
                "status": status,
                "cost": -1,
                "resources_shifts": [{"day": -1, "shift": "Unknown", "resources": -1}],
            }

        value = method(self.solver, "value")
        rows = [
            {"day": day, "shift": shift, "resources": value(resources[day, s])}
            for day in range(self.num_days)
            for s, shift in enumerate(self.shifts)
        ]
        if weights is None:
            cost = objective_value(self.solver)
        else:
            cost = sum(row["resources"] * weights[row["shift"]] for row in rows)
        return {"status": status, "cost": cost, "resources_shifts": rows}
