---
description: Compare minimum staffing and minimum coverage gap with two Python shift schedulers built on OR-Tools. Try both with demand and shift coverage arrays.
---

# Shift Scheduling in Python with OR-Tools {#scheduling}

Given the headcount needed in each period, PyWorkforce calculates how many
people to assign to each predefined shift. The [worked Python example](#example)
runs both solvers on the same two-day demand and shift coverage arrays.

pyworkforce provides two constraint-programming solvers, both built on
[OR-Tools](https://developers.google.com/optimization):

- `MinAbsDifference` minimizes the total coverage gap, counting both overstaffing
  and understaffing. Use it to balance shortages and surplus staffing.
- `MinRequiredResources` minimizes shift cost with full coverage by default.
  Use its [partial coverage mode](#plan-with-uncovered-periods) to meet as much
  demand as possible when full coverage is infeasible.

For demand estimates, start with [Erlang C](/guide/erlangc). To assign named
employees after deciding how many are needed per shift, use [rostering](/guide/rostering).

## Inputs

Both solvers share the same core inputs:

| Argument | Description |
| --- | --- |
| `num_days` | Number of days to schedule |
| `periods` | Number of periods per day |
| `shifts_coverage` | `{shift_name: [0/1, …]}`, each array of length `periods` |
| `required_resources` | Array of shape `[num_days, periods]` |
| `max_period_concurrency` | Max resources allowed in any period |
| `max_shift_concurrency` | Max resources allowed on any single shift |
| `shift_limits` | Optional `(day, shift_name)` keys with inclusive `(minimum, maximum)` staffing bounds |

::: tip
Use the [shift coverage builders](/guide/shifts) to create `shifts_coverage`
instead of writing 0/1 arrays by hand. pyworkforce validates that every
shift mask is binary and every coverage and demand row has exactly `periods`
entries.
:::

## Example

```python
from pyworkforce.scheduling import MinAbsDifference, MinRequiredResources

required_resources = [
    [9, 11, 17, 9, 7, 12, 5, 11, 8, 9, 18, 17, 8, 12, 16, 8, 7, 12, 11, 10, 13, 19, 16, 7],
    [13, 13, 12, 15, 18, 20, 13, 16, 17, 8, 13, 11, 6, 19, 11, 20, 19, 17, 10, 13, 14, 23, 16, 8],
]

shifts_coverage = {
    "Morning":   [0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    "Afternoon": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0],
    "Night":     [1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1],
    "Mixed":     [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0],
}

difference = MinAbsDifference(
    num_days=2, periods=24,
    shifts_coverage=shifts_coverage,
    required_resources=required_resources,
    max_period_concurrency=27, max_shift_concurrency=25,
)
print(difference.solve()["status"])

requirements = MinRequiredResources(
    num_days=2, periods=24,
    shifts_coverage=shifts_coverage,
    required_resources=required_resources,
    max_period_concurrency=27, max_shift_concurrency=25,
)
print(requirements.solve()["status"])
```

## The solution

`solve()` returns a dictionary and also stores it on the estimator as
`solution_`:

```python
{
  "status": "OPTIMAL",
  "cost": 157.0,
  "resources_shifts": [
    {"day": 0, "shift": "Morning",   "resources": 8},
    {"day": 0, "shift": "Afternoon", "resources": 11},
    ...
  ],
}
```

- `status`. A CP-SAT status such as `OPTIMAL`, `FEASIBLE`, `INFEASIBLE` or `UNKNOWN`.
- `cost`. The absolute coverage gap for `MinAbsDifference` or the weighted shift
  cost for `MinRequiredResources`. Uses `-1` when no plan is available.
- `resources_shifts`. Resources to assign per day and shift.

## Weighting shifts (MinRequiredResources)

By default every shift costs `1`. Pass a `cost_dict` to make some shifts more
expensive than others (for example, night shifts):

```python
cost_dict = {"Morning": 8, "Afternoon": 8, "Night": 10, "Mixed": 7}

scheduler = MinRequiredResources(
    num_days=2, periods=24,
    shifts_coverage=shifts_coverage,
    required_resources=required_resources,
    cost_dict=cost_dict,
    max_period_concurrency=27, max_shift_concurrency=25,
)
```

`cost_dict` must contain exactly the same shift names as `shifts_coverage`.

## Plan with uncovered periods

Set `allow_shortfall=True` on `MinRequiredResources` when you need a usable
schedule even if some demand cannot be met. The solver first minimizes total
shortfall in person-periods, then minimizes shift cost at that shortfall.
The period cap and all shift bounds still apply.

One shift can cover the first three periods below. The fourth period has
demand but sits outside that shift. Partial coverage preserves the coverage
that is possible and reports the remaining gap.

```python
from pyworkforce.scheduling import MinRequiredResources

partial_plan = MinRequiredResources(
    num_days=1,
    periods=4,
    shifts_coverage={"Open": [1, 1, 1, 0]},
    required_resources=[[1, 0, 0, 1]],
    max_period_concurrency=1,
    max_shift_concurrency=1,
    allow_shortfall=True,
)
result = partial_plan.solve()
print(result["status"], result["cost"])
print(partial_plan.coverage()["shortfall"].tolist())
```

```text
OPTIMAL 1.0
[0, 0, 0, 1]
```

`max_search_time` covers both optimization stages. `FEASIBLE` means a plan is
available and at least one objective remains unproven. Use `coverage()` to
inspect the plan that was found. `UNKNOWN` means the search ended without a
plan in hand.

## Search control

Both solvers accept `max_search_time` (seconds, default `120`/`240`) and
`num_search_workers` (default `2`) to bound the optimization.

## Common pitfalls

- `required_resources` must have one row per day and exactly `periods` values
  per row.
- `max_period_concurrency` and `max_shift_concurrency` are upper bounds.
  In strict mode, `MinRequiredResources` returns `INFEASIBLE` if the bounds
  prevent full coverage. Both solvers enforce the bounds in all modes, so
  conflicting staffing limits can make either one infeasible.
- Use `MinRequiredResources` in strict mode for mandatory coverage, in partial
  mode to prioritize shortages, or `MinAbsDifference` to balance shortages and
  surplus staffing.
- Shift definitions drive feasibility. Validate `shifts_coverage` before
  assuming the demand pattern is impossible.

Use [`coverage()` and `compare_coverage()`](/guide/coverage-scenarios) to inspect
the periods that the solved plan covers and compare it with alternate demand.
