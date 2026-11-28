---
title: Shift Scheduling API Reference
description: Look up MinAbsDifference and MinRequiredResources parameters, daily shift limits, coverage analysis, and schedule results.
---

# Shift Scheduling API Reference {#api-scheduling}

`pyworkforce.scheduling`

Both solvers accept binary shift masks. They check that each coverage and
demand row has `periods` entries.

## MinAbsDifference

```python
MinAbsDifference(num_days, periods, shifts_coverage, required_resources,
                 max_period_concurrency, max_shift_concurrency,
                 max_search_time=120.0, num_search_workers=2, *, shift_limits=None)
```

Minimizes the total absolute difference between required and scheduled
resources per period.

## MinRequiredResources

```python
MinRequiredResources(num_days, periods, shifts_coverage, required_resources,
                     max_period_concurrency, max_shift_concurrency,
                     cost_dict=None, max_search_time=240.0, num_search_workers=2,
                     *, shift_limits=None, allow_shortfall=False)
```

Minimizes the (optionally weighted) number of scheduled resources while
covering every period by default.

- **cost_dict** (`dict`, optional). `{shift_name: cost}`; must contain exactly
  the same shift names as `shifts_coverage`. Defaults to a cost of `1` per
  shift.
- **allow_shortfall** (`bool`, default `False`). Permits unmet demand while
  keeping period capacities and shift limits mandatory. The solver minimizes
  total shortfall first, then shift cost at the resulting coverage level. The
  two stages share `max_search_time`. The `cost` field still reports shift cost.
  A time-limited plan may be returned as `FEASIBLE`. The same status applies
  when the range or precision of floating-point costs prevents proving the
  exact cost optimum. Inspect the plan's per-period deficits with `coverage()`.

See [Plan with uncovered periods](/guide/scheduling#plan-with-uncovered-periods).

## Daily shift limits

Both schedulers accept `shift_limits={(day, shift_name): (minimum, maximum)}`.
Days are zero-based and bounds are inclusive non-negative integers. The maximum
cannot exceed `max_shift_concurrency`. Unspecified pairs use the global bounds.
Fixed limits may still make the model infeasible, for example if their sum
exceeds `max_period_concurrency` during an overlap.

## Inspecting a solved schedule

These methods require the last `solve()` to have returned `OPTIMAL` or
`FEASIBLE`. Otherwise they raise `RuntimeError`.

- `scheduled_resources()` returns `{shift_name: [count_day_0, …]}` for
  `BreakScheduler` or other consumers.
- `coverage(required_resources=None)` returns a pandas DataFrame with `day`,
  `period`, `required`, `scheduled`, `shortfall`, and `surplus`. Each row
  represents one zero-based period on one zero-based day. Alternate demand must
  have shape `(num_days, periods)` and consist of non-negative 64-bit integers.
- `compare_coverage(scenarios)` takes a non-empty mapping of scenario names to
  demand arrays. Use `None` for the original forecast. Each scenario yields
  `required`, `scheduled`, `shortfall`, and `surplus` totals in person-periods,
  plus `understaffed_periods`. The assignments stay fixed throughout.
- `compare_coverage(scenarios, by_period=True)` returns a shortfall table in
  people. The row index is `(day, period)` and the columns follow scenario input
  order. Rows are ranked by the largest shortfall across forecasts, with ties
  in chronological order. Zero means the scheduled headcount meets or exceeds
  demand. Every scenario must cover the entire solved horizon.

See the [schedule stress-test tutorial](/guide/coverage-scenarios).

## Common parameters

- **num_days** (`int`). Days to schedule.
- **periods** (`int`). Periods per day.
- **shifts_coverage** (`dict`). `{shift_name: [0/1, …]}`, length `periods`.
- **required_resources** (`list`). Shape `[num_days, periods]`.
- **max_period_concurrency** (`int`). Max resources per period.
- **max_shift_concurrency** (`int`). Max resources per shift.
- **max_search_time** (`float`). Solver time limit, seconds.
- **num_search_workers** (`int`). Solver worker threads.

## `solve()`

Returns a `dict` (also stored as `solution_`):

- **status**. The CP-SAT status, for example `"OPTIMAL"`, `"FEASIBLE"`,
  `"INFEASIBLE"` or `"UNKNOWN"`.
- **cost**. The solver cost, or `-1` when no plan is available. In partial mode,
  a cost outside the floating-point range is reported as signed infinity.
- **resources_shifts**. List of `{"day", "shift", "resources"}`.

See the [scheduling guide](/guide/scheduling).
