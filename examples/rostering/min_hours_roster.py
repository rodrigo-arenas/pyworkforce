"""Build and audit a six-day employee roster for a support desk."""

import json
from collections import Counter, defaultdict
from math import isclose
from pathlib import Path

from pyworkforce.rostering import MinHoursRoster
from pyworkforce.shifts import shift_coverage_from_hours

DATA_PATH = Path(__file__).with_name("rostering_data.json")


def build_roster(data):
    """Translate clock hours and planning rules into a MinHoursRoster model."""
    clock = data["shift_hours"]
    masks = shift_coverage_from_hours(clock, wrap_around=False)
    shifts = list(masks)

    # With one-hour periods, the masks give both the paid shift lengths and
    # the hours when each shift provides coverage. These shifts stay within one day.
    shifts_hours = [sum(masks[shift]) for shift in shifts]

    # Translate a minimum recovery time into pairs of next-day shifts the
    # solver can block. From the end of Late at 23:00 to Early at 07:00,
    # for example, there are only 8 of the required 12 hours.
    blocked_pairs = [
        {"origin": origin, "destination": destination}
        for origin, (_, end) in clock.items()
        for destination, (start, _) in clock.items()
        if 24 + start - end < data["min_rest_hours"]
    ]

    roster = MinHoursRoster(
        num_days=len(data["days"]),
        resources=data["resources"],
        shifts=shifts,
        shifts_hours=shifts_hours,
        required_resources=data["required_resources"],
        banned_shifts=data["banned_shifts"],
        non_sequential_shifts=blocked_pairs,
        min_working_hours=data["min_working_hours"],
        max_resting=data["max_resting"],
        # Keep start times predictable even when a day off splits a block.
        shift_block_starts=data["shift_block_starts"],
        # Preferences change the objective. The rules above remain mandatory.
        resources_preferences=data["resources_preferences"],
        resources_prioritization=data["resources_prioritization"],
        num_search_workers=1,
    )
    return roster, masks


def print_report(data, roster, masks, solution):
    """Check the solution and print the roster, coverage and preference score."""
    assignments = solution["resource_shifts"]
    by_employee_day = {(row["resource"], row["day"]): row["shift"] for row in assignments}
    by_day_shift = Counter((row["day"], row["shift"]) for row in assignments)
    # A person can prefer several shifts. A set counts each choice only once,
    # matching the solver's employee-by-shift preference matrix.
    preferred = defaultdict(set)
    for row in data["resources_preferences"]:
        preferred[row["resource"]].add(row["shift"])
    weights = {row["resource"]: row["weight"] for row in data["resources_prioritization"]}
    hours_by_shift = dict(zip(roster.shifts, roster.shifts_hours, strict=True))
    days = data["days"]

    # Show the actual hours separately from the preference discount.
    day_columns = " ".join(f"{day:>5}" for day in days)
    print(f"{'Employee':8}  {day_columns}  Hours  Off  Hits  Reward  Preferred shifts (weight)")
    total_reward = 0
    for employee in roster.resources:
        week = [by_employee_day.get((employee, day), "Off") for day in range(roster.num_days)]
        hours = sum(hours_by_shift.get(shift, 0) for shift in week)
        off = week.count("Off")
        choices = preferred[employee]
        weight = weights.get(employee, 1)
        hits = sum(shift in choices for shift in week)
        reward = hits * weight
        total_reward += reward
        shift_columns = " ".join(f"{shift:>5}" for shift in week)
        preference_label = f"{', '.join(sorted(choices))} ({weight})" if choices else "-"
        print(f"{employee:8}  {shift_columns}  {hours:5}  {off:3}  {hits:4}  {reward:6}  {preference_label}")

    # Headcount by shift alone would miss a gap between shifts. Check every
    # operating hour against the separately specified service and peak targets.
    service_start, service_end = data["service_hours"]
    peak_start, peak_end = data["peak_hours"]
    shift_columns = " ".join(f"{shift:>5}" for shift in roster.shifts)
    service_label = f"Service {service_start:02}:00-{service_end:02}:00"
    peak_label = f"Peak {peak_start:02}:00-{peak_end:02}:00"
    print("\nCoverage (assigned/required)")
    print(f"{'Day':3}  {shift_columns}  {service_label:>19}  {peak_label:>16}")
    for day, label in enumerate(days):
        scheduled = [by_day_shift[day, shift] for shift in roster.shifts]
        required = [roster.required_resources[shift][day] for shift in roster.shifts]
        staff_pairs = list(zip(scheduled, required, strict=True))
        if any(actual < target for actual, target in staff_pairs):
            raise RuntimeError(f"{label} does not meet minimum staffing by shift")

        hourly = {
            hour: sum(count * masks[shift][hour] for shift, count in zip(roster.shifts, scheduled, strict=True))
            for hour in range(service_start, service_end)
        }
        service_floor = min(hourly.values())
        peak_floor = min(hourly[hour] for hour in range(peak_start, peak_end))
        peak_target = data["peak_headcount"][day]
        if service_floor < 1 or peak_floor < peak_target:
            raise RuntimeError(f"{label} does not meet the hourly service target")

        counts = [f"{actual}/{target}" for actual, target in staff_pairs]
        coverage = " ".join(f"{count:>5}" for count in counts)
        service_coverage = f"{service_floor}/1"
        peak_coverage = f"{peak_floor}/{peak_target}"
        print(f"{label:3}  {coverage}  {service_coverage:>19}  {peak_coverage:>16}")

    hours = solution["shifted_hours"]
    cost = solution["cost"]
    if not isclose(cost, hours - total_reward):
        raise RuntimeError("The reported preference reward does not match the solver objective")
    print(f"\n{solution['status']}: {solution['total_shifts']} assignments, {hours} scheduled hours")
    print(f"Objective: {cost:g} = {hours} scheduled hours - {total_reward} preference points")


def main():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    roster, masks = build_roster(data)
    solution = roster.solve()
    if solution["status"] not in {"OPTIMAL", "FEASIBLE"}:
        raise SystemExit(f"No roster found ({solution['status']}). Check coverage, availability, and recovery rules.")
    print_report(data, roster, masks, solution)


if __name__ == "__main__":
    main()
