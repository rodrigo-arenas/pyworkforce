from math import nextafter

import pytest
from ortools.sat.python import cp_model

from pyworkforce.scheduling import MinAbsDifference, MinRequiredResources, shifts_selection
from pyworkforce.utils._cp_sat import method


def test_shortfall_covers_reachable_demand_even_with_surplus_and_high_cost():
    args = (1, 4, {"long": [1, 1, 1, 0]}, [[1, 0, 0, 1]], 1, 1)
    strict = MinRequiredResources(*args, cost_dict={"long": 100_000})
    assert strict.solve() == {
        "status": "INFEASIBLE",
        "cost": -1,
        "resources_shifts": [{"day": -1, "shift": "Unknown", "resources": -1}],
    }

    absolute = MinAbsDifference(*args)
    assert absolute.solve()["status"] == "OPTIMAL"
    assert absolute.scheduled_resources() == {"long": [0]}

    partial = MinRequiredResources(*args, cost_dict={"long": 100_000}, allow_shortfall=True)
    assert partial.solve() == {
        "status": "OPTIMAL",
        "cost": 100_000,
        "resources_shifts": [{"day": 0, "shift": "long", "resources": 1}],
    }
    assert partial.coverage()["shortfall"].tolist() == [0, 0, 0, 1]


@pytest.mark.parametrize("expensive", [1.75, 1.2500001, nextafter(1.25, 2.0)])
def test_shortfall_breaks_coverage_ties_by_weighted_assignment_cost(expensive):
    args = (1, 2, {"cheaper": [1, 0], "expensive": [1, 0]}, [[1, 1]], 1, 1)
    scheduler = MinRequiredResources(
        *args,
        cost_dict={"expensive": expensive, "cheaper": 1.25},
        allow_shortfall=True,
        num_search_workers=1,
    )
    result = scheduler.solve()
    assert result["status"] == "OPTIMAL"
    assert result["cost"] == 1.25
    assert scheduler.scheduled_resources() == {"expensive": [0], "cheaper": [1]}
    assert scheduler.coverage()["shortfall"].tolist() == [0, 1]


def test_explicit_strict_mode_matches_the_default():
    args = (1, 2, {"early": [1, 1]}, [[1, 0]], 3, 3)
    default = MinRequiredResources(*args).solve()
    assert MinRequiredResources(*args, allow_shortfall=False).solve() == default
    assert default == {
        "status": "OPTIMAL",
        "cost": 1,
        "resources_shifts": [{"day": 0, "shift": "early", "resources": 1}],
    }


def test_shortfall_respects_capacity_and_shift_limits():
    scheduler = MinRequiredResources(
        1,
        3,
        {"early": [1, 1, 0], "late": [0, 1, 1]},
        [[3, 0, 3]],
        2,
        3,
        shift_limits={(0, "early"): (1, 1)},
        allow_shortfall=True,
    )
    assert scheduler.solve()["status"] == "OPTIMAL"
    assert scheduler.scheduled_resources() == {"early": [1], "late": [1]}
    assert scheduler.coverage()["shortfall"].tolist() == [2, 0, 2]


def test_shortfall_does_not_relax_conflicting_hard_limits():
    scheduler = MinRequiredResources(
        1,
        1,
        {"early": [1], "late": [1]},
        [[1]],
        1,
        2,
        shift_limits={(0, "early"): (1, 2), (0, "late"): (1, 2)},
        allow_shortfall=True,
    )
    assert scheduler.solve()["status"] == "INFEASIBLE"
    with pytest.raises(RuntimeError, match="INFEASIBLE"):
        scheduler.coverage()


@pytest.mark.parametrize("allow_shortfall", [None, 0, "false"])
def test_allow_shortfall_requires_a_boolean(allow_shortfall):
    with pytest.raises(ValueError, match="allow_shortfall"):
        MinRequiredResources(1, 1, {"early": [1]}, [[1]], 1, 1, allow_shortfall=allow_shortfall)


@pytest.mark.parametrize(
    ("first", "elapsed", "second", "expected", "budgets"),
    [
        (cp_model.UNKNOWN, 2.0, None, "UNKNOWN", [10.0]),
        (cp_model.FEASIBLE, 2.0, None, "FEASIBLE", [10.0]),
        (cp_model.OPTIMAL, 10.0, None, "FEASIBLE", [10.0]),
        (cp_model.OPTIMAL, 2.0, cp_model.UNKNOWN, "FEASIBLE", [10.0, 8.0]),
        (cp_model.OPTIMAL, 2.0, cp_model.FEASIBLE, "FEASIBLE", [10.0, 8.0]),
        (cp_model.OPTIMAL, 2.0, cp_model.OPTIMAL, "OPTIMAL", [10.0, 8.0]),
    ],
)
def test_shortfall_solve_uses_one_budget_and_preserves_incumbents(
    monkeypatch, first, elapsed, second, expected, budgets
):
    scheduler = MinRequiredResources(
        1,
        2,
        {"early": [1, 0]},
        [[1, 1]],
        1,
        1,
        cost_dict={"early": 2.5},
        allow_shortfall=True,
        max_search_time=10.0,
        num_search_workers=1,
    )
    now = [100.0]
    monkeypatch.setattr(shifts_selection, "monotonic", lambda: now[0], raising=False)
    original_solve = method(scheduler.solver, "solve")
    used_budgets = []

    def controlled_solve(model):
        used_budgets.append(scheduler.solver.parameters.max_time_in_seconds)
        if len(used_budgets) == 1:
            status = first
            now[0] += elapsed
        else:
            assert len(used_budgets) == 2
            assert second is not None
            status = second
        if status == cp_model.UNKNOWN:
            # Reset CP-SAT's response so a stale first-pass solution cannot pass the check.
            scheduler.solver.parameters.max_time_in_seconds = 0.0
            assert original_solve(model) == cp_model.UNKNOWN
        else:
            assert original_solve(model) == cp_model.OPTIMAL
        return status

    monkeypatch.setattr(scheduler.solver, "solve", controlled_solve, raising=False)
    result = scheduler.solve()
    assert used_budgets == budgets
    assert result["status"] == expected
    assert method(scheduler.solver, "status_name")(scheduler.status) == expected
    if expected == "UNKNOWN":
        assert result["cost"] == -1
        with pytest.raises(RuntimeError, match="UNKNOWN"):
            scheduler.coverage()
    else:
        assert result["cost"] == 2.5
        assert scheduler.scheduled_resources() == {"early": [1]}
        assert scheduler.coverage()["shortfall"].tolist() == [0, 1]


@pytest.mark.parametrize(("cheap", "expensive", "fixed"), [(1, 5, 0), (1.25, nextafter(1.25, 2.0), 5)])
def test_second_stage_timeout_keeps_cheapest_known_plan(monkeypatch, cheap, expensive, fixed):
    scheduler = MinRequiredResources(
        1,
        2,
        {"cheap": [1, 0], "expensive": [1, 0], "fixed": [0, 0]},
        [[1, 1]],
        1,
        1,
        cost_dict={"cheap": cheap, "expensive": expensive, "fixed": fixed},
        shift_limits={(0, "fixed"): (1, 1)},
        allow_shortfall=True,
        num_search_workers=1,
    )
    original_solve = method(scheduler.solver, "solve")
    stage = 0

    def controlled_solve(model):
        nonlocal stage
        try:
            restricted = method(model, "clone")()
        except AttributeError:
            restricted = cp_model.CpModel()
            method(restricted, "copy_from")(model)
        select_shift = method(restricted, "get_int_var_from_proto_index")(stage)
        method(restricted, "add")(select_shift == 1)
        assert original_solve(restricted) == cp_model.OPTIMAL
        stage += 1
        return cp_model.OPTIMAL if stage == 1 else cp_model.FEASIBLE

    monkeypatch.setattr(scheduler.solver, "solve", controlled_solve, raising=False)
    result = scheduler.solve()
    assert stage == 2
    assert result["status"] == "FEASIBLE"
    assert result["cost"] == cheap + fixed
    assert scheduler.scheduled_resources() == {"cheap": [1], "expensive": [0], "fixed": [1]}


def test_exact_cost_scaling_uses_each_shifts_available_range():
    scheduler = MinRequiredResources(
        1,
        2,
        {"cheap": [1, 0], "expensive": [1, 0]},
        [[1, 1]],
        1,
        10_000,
        cost_dict={"cheap": 1.25, "expensive": nextafter(1.25, 2.0)},
        shift_limits={(0, "cheap"): (0, 1), (0, "expensive"): (0, 1)},
        allow_shortfall=True,
        num_search_workers=1,
    )
    assert scheduler.solve()["status"] == "OPTIMAL"
    assert scheduler.scheduled_resources() == {"cheap": [1], "expensive": [0]}


@pytest.mark.parametrize("expensive", [1.5, 1e100])
def test_extreme_cost_ratios_keep_a_feasible_fallback_in_original_units(expensive):
    scheduler = MinRequiredResources(
        1,
        3,
        {"cheap": [1, 0, 0], "expensive": [0, 1, 0]},
        [[1, 1, 1]],
        1,
        1,
        cost_dict={"cheap": 2.0**-80, "expensive": expensive},
        allow_shortfall=True,
        num_search_workers=1,
    )
    result = scheduler.solve()
    assert result["status"] == "FEASIBLE"
    assert result["cost"] == expensive
    assert scheduler.coverage()["shortfall"].tolist() == [0, 0, 1]


def test_zero_demand_reports_original_cost_when_using_exact_weights():
    scheduler = MinRequiredResources(
        1,
        1,
        {"early": [1]},
        [[0]],
        2,
        2,
        cost_dict={"early": -1.25},
        allow_shortfall=True,
        num_search_workers=1,
    )
    result = scheduler.solve()
    assert result["status"] == "OPTIMAL"
    assert result["cost"] == -2.5
    assert scheduler.scheduled_resources() == {"early": [2]}


def test_decimal_costs_allow_exact_optimization_at_practical_headcounts():
    scheduler = MinRequiredResources(
        2,
        2,
        {"cheap": [1, 0], "expensive": [1, 0]},
        [[200, 1], [200, 1]],
        200,
        200,
        cost_dict={"cheap": 0.10, "expensive": 0.30},
        allow_shortfall=True,
        num_search_workers=1,
    )
    result = scheduler.solve()
    assert result["status"] == "OPTIMAL"
    assert result["cost"] == 40
    assert scheduler.scheduled_resources() == {"cheap": [200, 200], "expensive": [0, 0]}


@pytest.mark.parametrize("weight", [1e308, -1e308])
def test_cost_overflow_preserves_the_usable_schedule(weight):
    scheduler = MinRequiredResources(
        1,
        2,
        {"active": [1, 0], "closed": [0, 0]},
        [[2, 1]],
        2,
        2,
        cost_dict={"active": weight, "closed": 1e-308},
        shift_limits={(0, "closed"): (0, 0)},
        allow_shortfall=True,
        num_search_workers=1,
    )
    result = scheduler.solve()
    assert result["status"] == "FEASIBLE"
    assert result["cost"] == float("-inf" if weight < 0 else "inf")
    assert scheduler.coverage()["shortfall"].tolist() == [0, 1]


def test_shortfall_does_not_coerce_text_to_a_numeric_cost():
    scheduler = MinRequiredResources(
        1, 2, {"early": [1, 0]}, [[1, 1]], 1, 1,
        cost_dict={"early": "1.25"}, allow_shortfall=True, num_search_workers=1,
    )

    with pytest.raises(TypeError):
        scheduler.solve()


@pytest.mark.parametrize("cost", [float("nan"), float("inf"), float("-inf")])
def test_shortfall_does_not_return_a_plan_with_nonfinite_assignment_weights(cost):
    scheduler = MinRequiredResources(
        1, 2, {"early": [1, 0]}, [[1, 1]], 1, 1,
        cost_dict={"early": cost}, allow_shortfall=True, num_search_workers=1,
    )

    assert scheduler.solve()["status"] == "MODEL_INVALID"
    with pytest.raises(RuntimeError):
        scheduler.coverage()
