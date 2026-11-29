import json
import subprocess
import sys
from collections import Counter
from itertools import pairwise
from pathlib import Path
from shutil import copyfile

import pytest

from examples.rostering.min_hours_roster import DATA_PATH, build_roster

SCRIPT = Path(__file__).with_name("min_hours_roster.py")


def run_with_data(data, tmp_path):
    (tmp_path / DATA_PATH.name).write_text(json.dumps(data), encoding="utf-8")
    script = tmp_path / SCRIPT.name
    copyfile(SCRIPT, script)
    return subprocess.run([sys.executable, str(script)], cwd=tmp_path, capture_output=True, text=True, timeout=30)


def test_example_cli_loads_its_data_from_the_script_directory(tmp_path):
    run = subprocess.run(
        [sys.executable, str(SCRIPT)], cwd=tmp_path, capture_output=True, check=True, text=True, timeout=30,
    )

    assert "OPTIMAL: 16 assignments, 116 scheduled hours" in run.stdout
    assert "Objective: 83 = 116 scheduled hours - 33 preference points" in run.stdout
    assert "Coverage (assigned/required)" in run.stdout
    assert "Service 07:00-23:00" in run.stdout
    assert "Peak 10:00-15:00" in run.stdout


def test_roster_audits_coverage_people_and_weighted_objective():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    roster, _ = build_roster(data)
    solution = roster.solve()
    assert solution["status"] == "OPTIMAL"

    rows = solution["resource_shifts"]
    assignments = {(row["resource"], row["day"]): row["shift"] for row in rows}
    assert len(assignments) == len(rows) == 16
    assert all(assignments.get((ban["resource"], ban["day"])) != ban["shift"] for ban in data["banned_shifts"])
    assert assignments["Ben", 2] == "Early"

    counts = Counter((row["day"], row["shift"]) for row in rows)
    for shift, requirements in data["required_resources"].items():
        assert [counts[day, shift] for day in range(roster.num_days)] == requirements

    clock = data["shift_hours"]
    for day in range(roster.num_days):
        for hour in range(*data["service_hours"]):
            on_duty = sum(counts[day, shift] for shift, (start, end) in clock.items() if start <= hour < end)
            peak_start, peak_end = data["peak_hours"]
            target = data["peak_headcount"][day] if peak_start <= hour < peak_end else 1
            assert on_duty >= target

    hours = {shift: end - start for shift, (start, end) in clock.items()}
    block_bounds = [*data["shift_block_starts"], roster.num_days]
    for employee in data["resources"]:
        week = [assignments.get((employee, day)) for day in range(roster.num_days)]
        assert sum(hours.get(shift, 0) for shift in week) >= data["min_working_hours"]
        assert week.count(None) <= data["max_resting"]
        for start, stop in pairwise(block_bounds):
            assert len({shift for shift in week[start:stop] if shift is not None}) <= 1
        for previous, following in pairwise(week):
            if previous and following:
                recovery = 24 + clock[following][0] - clock[previous][1]
                assert recovery >= data["min_rest_hours"]

    preferred = {(row["resource"], row["shift"]) for row in data["resources_preferences"]}
    weights = {row["resource"]: row["weight"] for row in data["resources_prioritization"]}
    reward = sum(weights.get(person, 1) for (person, _), shift in assignments.items() if (person, shift) in preferred)
    assigned_hours = sum(hours[shift] for shift in assignments.values())
    assert solution["shifted_hours"] == assigned_hours == 116
    assert reward == 33
    assert solution["cost"] == pytest.approx(assigned_hours - reward)


def test_preference_priorities_change_who_covers_early_without_adding_hours():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    roster, _ = build_roster(data)
    base = roster.solve()
    assert base["status"] == "OPTIMAL"

    data["resources_prioritization"] = [
        {"resource": "Ben", "weight": 4}, {"resource": "Noah", "weight": 2},
    ]
    roster, _ = build_roster(data)
    swapped = roster.solve()
    assert swapped["status"] == "OPTIMAL"
    assert swapped["shifted_hours"] == base["shifted_hours"] == 116

    base_early = Counter(row["resource"] for row in base["resource_shifts"] if row["shift"] == "Early")
    swapped_early = Counter(row["resource"] for row in swapped["resource_shifts"] if row["shift"] == "Early")
    assert base_early == {"Ava": 5, "Ben": 1}
    assert swapped_early == {"Ben": 6}


def test_cli_explains_infeasible_recovery_policy(tmp_path):
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    data["min_rest_hours"] = 24
    run = run_with_data(data, tmp_path)

    assert run.returncode == 1
    assert "No roster found (INFEASIBLE)" in run.stderr
    assert "Coverage (assigned/required)" not in run.stdout


def test_cli_rewards_each_distinct_preferred_shift(tmp_path):
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    addition = {"resource": "Ben", "shift": "Late"}
    data["resources_preferences"].extend([addition, addition])
    run = run_with_data(data, tmp_path)

    assert run.returncode == 0, run.stderr
    assert "Early, Late (1)" in run.stdout
    assert "Objective: 81 = 116 scheduled hours - 35 preference points" in run.stdout
