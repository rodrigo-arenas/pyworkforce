# PyWorkforce: workforce planning and shift scheduling in Python

**PyWorkforce is an open-source Python library for call center staffing, shift scheduling, employee rostering, and break scheduling.** Use Erlang models to estimate how many agents or channels you need, then use OR-Tools to plan shifts and assignments under coverage, availability, and working-time constraints. Bring your own demand forecast and inspect what the plan covers, period by period.

[![PyPI version](https://img.shields.io/pypi/v/pyworkforce)](https://pypi.org/project/pyworkforce/)
[![Supported Python versions](https://img.shields.io/pypi/pyversions/pyworkforce)](https://pypi.org/project/pyworkforce/)
[![Tests](https://github.com/rodrigo-arenas/pyworkforce/actions/workflows/ci-tests.yml/badge.svg?branch=main)](https://github.com/rodrigo-arenas/pyworkforce/actions/workflows/ci-tests.yml)
[![Coverage](https://codecov.io/gh/rodrigo-arenas/pyworkforce/branch/main/graphs/badge.svg?branch=main&service=github)](https://codecov.io/github/rodrigo-arenas/pyworkforce?branch=main)

[Quick start](https://pyworkforce.rodrigo-arenas.com/stable/guide/quickstart) ·
[End-to-end tutorial](https://pyworkforce.rodrigo-arenas.com/stable/guide/end-to-end) ·
[Runnable examples](https://github.com/rodrigo-arenas/pyworkforce/tree/main/examples) ·
[Stable docs](https://pyworkforce.rodrigo-arenas.com/stable/)

![Workforce planning flow: start with period staffing targets or calculate them from forecast volume with Erlang A or C. Schedule headcount by shift and check coverage before using the assignments independently for named rosters or break placement. Erlang B channel sizing and skill mix are separate decisions.](https://raw.githubusercontent.com/rodrigo-arenas/pyworkforce/main/docs/images/workforce-planning-map.svg)

## What can PyWorkforce solve?

| Planning question | Use | Worked guide |
| --- | --- | --- |
| How many agents do I need to meet a service-level target? | `ErlangC` for callers who wait; `ErlangA` if they may abandon. | [Erlang C staffing](https://pyworkforce.rodrigo-arenas.com/stable/guide/erlangc) · [Erlang A abandonment](https://pyworkforce.rodrigo-arenas.com/stable/guide/erlanga) |
| How many lines or channels keep blocking below a target? | `ErlangB` when arrivals are blocked if every channel is busy. | [Erlang B channel sizing](https://pyworkforce.rodrigo-arenas.com/stable/guide/erlangb) |
| Which mix of skills covers several staffing targets at minimum cost? | `MultiSkillStaffing` with skill profiles and their costs. | [Multi-skill staffing](https://pyworkforce.rodrigo-arenas.com/stable/guide/staffing) |
| How many people should start each shift? | `MinRequiredResources` for full coverage, or `MinAbsDifference` to minimize coverage error. | [Shift scheduling](https://pyworkforce.rodrigo-arenas.com/stable/guide/scheduling) |
| Where does the same schedule fall short under a different forecast? | `coverage()` for one demand matrix; `compare_coverage(..., by_period=True)` for gaps by day and period across scenarios. | [Coverage and demand scenarios](https://pyworkforce.rodrigo-arenas.com/stable/guide/coverage-scenarios) · [Runnable shortfall example](https://github.com/rodrigo-arenas/pyworkforce/blob/main/examples/scheduling/prioritize_shortfalls.py) |
| Who should work each day and shift? | `MinHoursRoster` handles availability and preferences. Use `shift_block_starts` to keep a person's working shift consistent inside each block. | [Employee rostering](https://pyworkforce.rodrigo-arenas.com/stable/guide/rostering) · [Shift-block example](https://github.com/rodrigo-arenas/pyworkforce/blob/main/examples/rostering/shift_blocks.py) |
| When can people take breaks without leaving a coverage gap? | `BreakScheduler` places breaks for anonymous staffed slots, subject to break windows and coverage constraints. | [Break placement](https://pyworkforce.rodrigo-arenas.com/stable/guide/breaks) |

The models can be used independently. If you already know how many people you need per period, start with shift scheduling. A solved shift plan's `scheduled_resources()` can feed either the named roster as `required_resources` or the break scheduler as `scheduled_resources`. Break placement does not assign those breaks to named employees.

## Install PyWorkforce

Python **3.12 to 3.14** is supported. Install from [PyPI](https://pypi.org/project/pyworkforce/):

```bash
python -m pip install pyworkforce
```

For Matplotlib charts, install the `plot` extra:

```bash
python -m pip install "pyworkforce[plot]"
```

## Build a shift schedule and stress-test it

A service desk needs **2 people in the morning, 3 at midday, and 1 in the afternoon**.
Early and Late overlap at midday. Solve for the headcount on each shift:

```python
from pyworkforce.scheduling import MinRequiredResources

plan = MinRequiredResources(
    num_days=1,
    periods=3,
    required_resources=[[2, 3, 1]],
    shifts_coverage={"Early": [1, 1, 0], "Late": [0, 1, 1]},
    max_shift_concurrency=3,
    max_period_concurrency=3,
)
solution = plan.solve()
print(solution["status"], plan.scheduled_resources())
```

```text
OPTIMAL {'Early': [2], 'Late': [1]}
```

Two people start Early and one starts Late. Together they cover all three midday positions.
Now raise afternoon demand from one to two and evaluate the **existing** schedule without re-solving:

```python
coverage = plan.coverage([[2, 3, 2]])
print(coverage[["period", "required", "scheduled", "shortfall"]].to_string(index=False))
```

```text
 period  required  scheduled  shortfall
      0         2          2          0
      1         3          3          0
      2         2          1          1
```

The afternoon is one person short. For several forecasts at once,
`compare_coverage(..., by_period=True)` gives you the interval-level gaps, and
`plot_period_shortfalls()` charts them. Both APIs are available in **0.7.0**;
the chart uses the `plot` extra. For realistic shifts that start and end at clock times,
see the [shift coverage guide](https://pyworkforce.rodrigo-arenas.com/stable/guide/shifts).

## Estimate call center staffing with Erlang C

For **100 calls in 30 minutes**, a three-minute average handle time, and an 80% target
within 20 seconds, estimate how many agents must be available and how many to schedule:

```python
from pyworkforce.queuing import ErlangC

queue = ErlangC(
    transactions=100, aht=3, asa=20 / 60, interval=30, shrinkage=0.30
)
staff = queue.required_positions(service_level=0.80, max_occupancy=0.85)
print(f"{staff['raw_positions']} productive agents, {staff['positions']} to schedule")
```

```text
14 productive agents, 20 to schedule
```

The difference accounts for 30% shrinkage. Here `aht`, `asa`, and `interval` are all
in minutes. Use the [staffing curve guide](https://pyworkforce.rodrigo-arenas.com/stable/guide/staffing-curve)
to compare service level and occupancy at nearby headcounts, or
[run several Erlang scenarios](https://pyworkforce.rodrigo-arenas.com/stable/guide/multierlang) in one batch.

## Where to go next

- **Start with a complete planning example:** [from demand to shifts, rosters, and breaks](https://pyworkforce.rodrigo-arenas.com/stable/guide/end-to-end).
- **Find a recipe for your model:** [runnable examples organized by planning task](https://github.com/rodrigo-arenas/pyworkforce/tree/main/examples).
- **Check a version or suggest a use case:** [release notes](https://pyworkforce.rodrigo-arenas.com/stable/release-notes) · [issues](https://github.com/rodrigo-arenas/pyworkforce/issues).

PyWorkforce is in beta and released under the [MIT license](https://github.com/rodrigo-arenas/pyworkforce/blob/main/LICENSE).
See the [contributing guide](https://github.com/rodrigo-arenas/pyworkforce/blob/main/CONTRIBUTING.md) to help improve it.

## Related projects

Other open-source projects by the same author:

- [scikit-link](https://github.com/rodrigo-arenas/scikit-link): machine learning on
  multiple related tables with the scikit-learn API.
- [Sklearn-genetic-opt](https://github.com/rodrigo-arenas/Sklearn-genetic-opt):
  hyperparameter tuning and feature selection for scikit-learn.
- [Ciaren](https://github.com/ciaren-labs/Ciaren): a local-first visual ETL and data
  preparation tool that exports pandas or Polars code.
