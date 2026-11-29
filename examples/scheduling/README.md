# Shift scheduling examples

Turn demand by period into headcounts for each shift. The examples define
forecasts, shift patterns, and staffing limits in the scripts. Use Python
3.12 to 3.14 and run the commands from the repository root. The examples
number days and periods starting at zero.

## Build a schedule

```sh
python -m pip install pyworkforce==0.7.0
python examples/scheduling/build_shifts_coverage.py
python examples/scheduling/min_required_resources.py
python examples/scheduling/min_abs_difference.py
python examples/scheduling/partial_coverage_and_breaks.py
```

1. [Build shift coverage from clock hours](build_shifts_coverage.py). Start
   here to see how three shifts, including one that crosses midnight, turn
   into a table of 24 hourly coverage flags. The solver prints an `OPTIMAL`
   plan with 37 total shift assignments across two days.
2. [Cover every period with the fewest assignments](min_required_resources.py).
   The production plant has two days of hourly demand and four shift
   patterns, including an overlapping mixed shift. The solver prints
   `OPTIMAL` and a cost of 113, with one unit of cost per worker assigned to a
   shift. To use the example's custom weights, pass `cost_dict=cost_dict` to
   `MinRequiredResources`. The weighted plan has a cost of 163.1.
3. [Minimize the gap to the forecast](min_abs_difference.py). Use the same
   plant demand and shift patterns to compare a different objective. Its
   `OPTIMAL` plan has a cost of 157, the sum of absolute differences between
   scheduled and required headcount across all periods. Both overstaffing
   and understaffing add to this total.
4. [Plan breaks when the shift plan leaves a gap](partial_coverage_and_breaks.py).
   Schedule two people over four periods with one rest break each. Both
   planners return `OPTIMAL`. The final table shows how many people are
   scheduled, on break, and available. Period 3 has a
   shortfall of one because the shift never covers it.

## Compare and plot demand scenarios

[Prioritize shortfalls](prioritize_shortfalls.py) needs the optional
`plot` extra. It compares the same shift plan with a base forecast, a
campaign forecast, and a late rush. The largest gap is two people on day 1,
period 2, during the late rush.

```sh
python -m pip install "pyworkforce[plot]==0.7.0"
python examples/scheduling/prioritize_shortfalls.py
```

The script prints the comparison and saves the chart as
`period-shortfalls.png` in the directory where you ran it. In a headless
environment, set `MPLBACKEND=Agg` before running it.
