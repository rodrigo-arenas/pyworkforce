"""Compare planned and available staffing after breaks on a partial shift plan."""

from pyworkforce.breaks import BreakScheduler
from pyworkforce.scheduling import MinRequiredResources


def main():
    shifts = {"Day": [1, 1, 1, 0]}
    forecast = [[2, 1, 1, 1]]
    planner = MinRequiredResources(
        num_days=1,
        periods=4,
        shifts_coverage=shifts,
        required_resources=forecast,
        max_period_concurrency=2,
        max_shift_concurrency=2,
        allow_shortfall=True,
    )
    print("Shift plan", planner.solve()["status"])

    # The last period has no shift. Set an achievable floor for the break plan
    # and compare the result with the original demand below.
    breaks = BreakScheduler(
        num_days=1,
        periods=4,
        shifts_coverage=shifts,
        scheduled_resources=planner.scheduled_resources(),
        breaks=[{"name": "Rest", "duration_periods": 1, "min_start_after": 1}],
        min_coverage=[[2, 1, 1, 0]],
    )
    print("Break plan", breaks.solve()["status"])
    print(breaks.coverage(required_resources=forecast).to_string(index=False))


if __name__ == "__main__":
    main()
