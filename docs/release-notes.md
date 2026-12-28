---
title: PyWorkforce Release Notes
description: Track PyWorkforce releases and changes to queueing, shift coverage, scheduling, rostering, and solver compatibility.
---

# Release Notes

## Unreleased

- `plot_staffing_curve()` can mark a minimum service level and a maximum
  occupancy with `service_level_target` and `max_occupancy`.
  See the [staffing curve guide](/guide/staffing-curve).

## 0.7.0

### Planning

- `MinRequiredResources(allow_shortfall=True)` finds the smallest total
  staffing shortfall and then minimizes shift cost at that coverage level.
  Use `coverage()` to see the number of people missing in each period.
- `BreakScheduler.coverage()` reports scheduled and available headcounts,
  people on break, and shortfalls by period. An alternate demand can be
  evaluated against the same break plan.
- `MinHoursRoster` accepts optional `shift_block_starts` to keep each person's
  shift consistent across worked days within planner-defined blocks. See the
  [worked roster](/guide/rostering#keep-the-same-shift-through-a-day-off).
- Rank intervals by the largest staffing shortfall across demand scenarios with
  `compare_coverage(scenarios, by_period=True)`. Use `plot_period_shortfalls()`
  to inspect the leading rows on a Matplotlib Axes.
  See the [worked example](/guide/coverage-scenarios#which-interval-needs-extra-people-first).

### Corrections

- Breaks stay within active periods of a shift, including shifts with gaps.
  A positive coverage minimum is checked even at periods with zero scheduled staff.
- Break durations and offsets supplied as NumPy unsigned integers no longer
  overflow while checking shift boundaries or minimum coverage.
- The shift and break schedulers validate that shift coverage masks are binary.
- Corrected `non_sequential_shifts` to block each specified next-day pair.
  Previously a ban on Night followed by Early could also reject two consecutive
  Nights, and multiple bans with the same origin could rule out that shift.
- Apply the requested CP-SAT worker count to roster, staffing, and break
  solves in addition to shift scheduling.
- Use current OR-Tools CP-SAT methods when available while retaining
  compatibility with older OR-Tools installs.

### Documentation

- Render equations at build time and improve diagrams, tutorial navigation,
  and page descriptions. The stable site also provides a concise `/llms.txt`
  index for agents.

## 0.6.0

### Planning and analysis

- Both shift schedulers accept `shift_limits` per day and shift. Use equal
  bounds to lock a headcount or `(0, 0)` to close a shift on a given day.
- `scheduled_resources()` returns a mapping ready for `BreakScheduler`.
  `coverage()` reports staffing, demand, deficits and surpluses per period.
  `compare_coverage()` measures one plan across named demand scenarios.
  See the [schedule stress-test tutorial](/guide/coverage-scenarios).
- `ErlangC.staffing_curve()` compares service level, occupancy and waiting
  probability across candidate headcounts, with optional shrinkage.
  See the [Erlang C staffing curve tutorial](/guide/staffing-curve).
- `pyworkforce[plot]` adds Matplotlib for `plot_coverage()` and
  `plot_staffing_curve()`. Both return an Axes and support composing figures.

### Solver corrections

- `MinAbsDifference` can report coverage shortfalls larger than the period
  staffing cap. Plans previously reported as infeasible for that reason can
  now return `OPTIMAL` or `FEASIBLE` with a positive shortfall.
- Both shift schedulers apply `num_search_workers` to CP-SAT.
- `ErlangC` applies exact shrinkage rounding at whole-headcount boundaries.

## 0.5.4

### Documentation and project polish

- Clearer README positioning for practical workforce planning across contact
  centers, healthcare, retail, logistics, support teams and service operations.
- Improved documentation navigation so users can move quickly from getting
  started to queue staffing, multi-skill staffing, scheduling, rostering, break
  scheduling, recipes and API details.
- Added contributor guidance and roadmap ideas to make first issues and pull
  requests easier to start.

### Maintenance

- CI pipeline and deployment workflow improvements.

## 0.5.3

### New features

- **`pyworkforce.staffing.MultiSkillStaffing`**. Minimum-cost agent-mix
  optimiser for multi-skill contact-centre staffing. Given per-skill requirements
  (from `ErlangC` / `ErlangA`) and a catalogue of agent skill profiles, solves
  the integer programme that minimises total weighted headcount. Flexible
  (multi-skilled) agents count towards every skill they hold, so the solver
  automatically balances dedicated vs. flexible hiring. Supports an optional
  `max_agents` budget cap and is now exported from the `pyworkforce` root namespace.
- **`pyworkforce.queuing.ErlangB`** / **`MultiErlangB`**. Erlang B (M/M/c/c)
  pure-loss queue for trunk and channel sizing. Models systems with no waiting
  room where blocked calls are shed. Provides `blocking_probability`,
  `achieved_occupancy` and `required_positions` (with `max_blocking` and
  `max_occupancy` targets). `MultiErlangB` sweeps a parameter grid in parallel,
  mirroring `MultiErlangC`.
- **`pyworkforce.breaks.BreakScheduler`**. CP-SAT solver that assigns break
  start times to agent slots within each shift while enforcing break windows
  (earliest start, latest end), preventing overlapping breaks on the same slot,
  and guaranteeing that simultaneous breaks never exceed the coverage slack.
  Accepts multiple break types per shift.
- `ErlangB`, `MultiErlangB`, `BreakScheduler`, and `MultiSkillStaffing` are all
  exported from the `pyworkforce` root namespace.

### Dependency changes

- Lowered `numpy` floor to `>=1.23` (code uses only stable basic operations;
  aligns with the `pandas>=2.2` minimum and unblocks the conda-forge package).
- Lowered `ortools` floor to `>=9.6` (all CP-SAT APIs in use are stable at
  this version; matches the conda-forge `ortools-python` feedstock).

## 0.5.2 (previous release)

### New features

- **`pyworkforce.queuing.ErlangA`**. M/M/c+M queue with customer abandonment.
  All metrics computed exactly from the birth-death stationary distribution.
- **`pyworkforce.queuing.MultiErlangA`**. Parameter-grid variant of `ErlangA`.
- **`pyworkforce.shifts`**. Shift coverage builders (`shift_coverage_from_hours`,
  `shift_coverage_from_spans`, `shift_coverage_from_periods`,
  `validate_shift_coverage`, `coverage_to_dataframe`).
- **`pyworkforce.utils.results_to_dataframe`**. Tidy DataFrames from `Multi*`
  results.
- All estimators expose `get_params()`, a readable `repr()` and store their
  last result as `solution_`.

### Bug fixes

- `MultiErlangC` now correctly populates `achieved_occupancy_params` and
  `required_positions_params`.
- Validation helpers accept integers where floats are expected and reject
  booleans, `NaN` and infinities.
- `MinHoursRoster` rejects duplicate resource names.

### Packaging & tooling

- Migrated to PEP 621 `pyproject.toml`; upgraded dependency floors.
- Added ruff linting, Dependabot config, and a PyPI trusted-publishing workflow.
- Documentation moved to VitePress on GitHub Pages.

For older releases, see the
[GitHub releases page](https://github.com/rodrigo-arenas/pyworkforce/releases).
