import pytest

from pyworkforce.queuing import ErlangC


def test_staffing_curve_reports_metrics_at_each_scheduled_headcount():
    erlang = ErlangC(transactions=100, asa=20 / 60, aht=3, interval=30, shrinkage=0.3)
    curve = erlang.staffing_curve([19, 20], scale_positions=True)
    assert list(curve.columns) == ['positions', 'raw_positions', 'service_level', 'occupancy', 'waiting_probability']
    assert curve['positions'].tolist() == [19, 20]
    assert curve['raw_positions'].tolist() == [13, 14]
    assert curve['service_level'].tolist() == pytest.approx([0.7956, 0.8884], abs=0.0001)
    assert curve['occupancy'].tolist() == pytest.approx([10 / 13, 10 / 14])
    assert curve['waiting_probability'].tolist() == pytest.approx([0.28526988, 0.17413193], abs=0.0001)
    assert erlang.staffing_curve([14]).iloc[0]['raw_positions'] == 14


@pytest.mark.parametrize(('positions', 'message'), [([], 'at least one'), ([True], 'positive integer'), ([10], 'traffic intensity')])
def test_staffing_curve_rejects_missing_invalid_or_unstable_headcount(positions, message):
    erlang = ErlangC(transactions=100, asa=20 / 60, aht=3, interval=30)
    with pytest.raises(ValueError, match=message):
        erlang.staffing_curve(positions)


def test_shrinkage_preserves_exact_headcount_boundaries():
    erlang = ErlangC(transactions=25, aht=1, asa=0.5, interval=20, shrinkage=0.8)
    target = erlang.service_level(2)
    row = erlang.staffing_curve([10], scale_positions=True).iloc[0]
    assert row['raw_positions'] == 2
    assert row['service_level'] == pytest.approx(target)
    assert erlang.required_positions(service_level=target)['positions'] == 10


def test_max_occupancy_preserves_exact_headcount_boundaries():
    # 21 Erlangs at 70% occupancy need exactly 30 positions, but 21 / 0.7
    # evaluates to 30.000000000000004.
    erlang = ErlangC(transactions=70, aht=3, asa=20 / 60, interval=10)
    results = erlang.required_positions(service_level=0.8, max_occupancy=0.7)
    assert results['raw_positions'] == 30
    assert results['occupancy'] == pytest.approx(0.7)
    assert results['service_level'] == pytest.approx(erlang.service_level(30))


def test_expected_erlangc_results():
    erlang = ErlangC(transactions=100, asa=0.33, aht=3, interval=30, shrinkage=0.3)
    results = erlang.required_positions(service_level=0.8, max_occupancy=0.85)
    raw_positions = results['raw_positions']
    positions = results['positions']
    service_level = results['service_level']
    occupancy = results['occupancy']
    waiting_probability = results['waiting_probability']

    assert raw_positions == 14
    assert positions == 20
    assert round(service_level, 3) == 0.888
    assert round(occupancy, 3) == 0.714
    assert round(waiting_probability, 3) == 0.174


def test_n_transactions_alias():
    erlang = ErlangC(transactions=100, asa=0.33, aht=3, interval=30, shrinkage=0.3)
    assert erlang.n_transactions == 100
    assert erlang.n_transactions == erlang.transactions


def test_scale_positions_erlangc():
    erlang = ErlangC(transactions=100, asa=0.33, aht=3, interval=30, shrinkage=0.3)
    results = erlang.required_positions(service_level=0.8, max_occupancy=0.85)
    positions = results['positions']
    service_level = erlang.service_level(positions=positions, scale_positions=True)
    occupancy = erlang.achieved_occupancy(positions=positions, scale_positions=True)
    waiting_probability = erlang.waiting_probability(positions=positions, scale_positions=True)

    assert positions == 20
    assert round(service_level, 3) == 0.888
    assert round(occupancy, 3) == 0.714
    assert round(waiting_probability, 3) == 0.174


def test_over_occupancy_erlangc():
    erlang = ErlangC(transactions=100, asa=0.33, aht=3, interval=30, shrinkage=0.3)
    results = erlang.required_positions(service_level=0.8, max_occupancy=0.7)
    raw_positions = results['raw_positions']
    positions = results['positions']
    service_level = erlang.service_level(positions=positions, scale_positions=True)
    occupancy = erlang.achieved_occupancy(positions=positions, scale_positions=True)
    waiting_probability = erlang.waiting_probability(positions=positions, scale_positions=True)

    assert raw_positions == 15
    assert positions == 22
    assert round(service_level, 3) == 0.941
    assert round(occupancy, 3) == 0.667
    assert round(waiting_probability, 3) == 0.102


def test_wrong_transactions_erlangc():
    with pytest.raises(ValueError) as excinfo:
        erlang = ErlangC(transactions=-20, asa=0.33, aht=3, interval=30, shrinkage=0.3)
    assert "transactions must be a positive number" in str(excinfo.value)


def test_wrong_aht_erlangc():
    with pytest.raises(ValueError) as excinfo:
        erlang = ErlangC(transactions=100, asa=0.33, aht=-5, interval=30, shrinkage=0.3)
    assert "aht must be a positive number" in str(excinfo.value)


def test_wrong_asa_erlangc():
    with pytest.raises(ValueError) as excinfo:
        erlang = ErlangC(transactions=100, asa=0, aht=5, interval=30, shrinkage=0.3)
    assert "asa must be a positive number" in str(excinfo.value)


def test_wrong_interval_erlangc():
    with pytest.raises(ValueError) as excinfo:
        erlang = ErlangC(transactions=100, asa=10, aht=5, interval=-30, shrinkage=0.3)
    assert "interval must be a positive number" in str(excinfo.value)


def test_wrong_shrinkage_erlangc():
    with pytest.raises(ValueError) as excinfo:
        erlang = ErlangC(transactions=100, asa=10, aht=5, interval=30, shrinkage=1)
    assert "shrinkage must be in the interval [0, 1)" in str(excinfo.value)


def test_wrong_service_level_erlangc():
    erlang = ErlangC(transactions=100, asa=0.33, aht=3, interval=30, shrinkage=0.3)
    with pytest.raises(ValueError) as excinfo:
        results = erlang.required_positions(service_level=1.8, max_occupancy=0.85)
    assert "service_level must be in the interval [0, 1]" in str(excinfo.value)


def test_wrong_max_occupancy_erlangc():
    erlang = ErlangC(transactions=100, asa=0.33, aht=3, interval=30, shrinkage=0.3)
    with pytest.raises(ValueError) as excinfo:
        results = erlang.required_positions(service_level=0.8, max_occupancy=1.2)
    assert "max_occupancy must be in the interval (0, 1]" in str(excinfo.value)


def test_zero_max_occupancy_erlangc():
    erlang = ErlangC(transactions=100, asa=0.33, aht=3, interval=30, shrinkage=0.3)
    with pytest.raises(ValueError) as excinfo:
        erlang.required_positions(service_level=0.8, max_occupancy=0)
    assert "max_occupancy must be in the interval (0, 1]" in str(excinfo.value)


def test_waiting_probability_requires_productive_positions():
    erlang = ErlangC(transactions=1, asa=0.33, aht=1, interval=30, shrinkage=0.9)
    with pytest.raises(Exception) as excinfo:
        erlang.waiting_probability(positions=1, scale_positions=True)
    assert str(excinfo.value) == "productive positions must be greater than 0"


def test_erlang_methods_require_stable_system():
    erlang = ErlangC(transactions=100, asa=0.33, aht=3, interval=30, shrinkage=0.0)

    with pytest.raises(Exception) as excinfo:
        erlang.waiting_probability(positions=10)
    assert str(excinfo.value) == "positions must be greater than traffic intensity"

    with pytest.raises(Exception) as excinfo:
        erlang.service_level(positions=10)
    assert str(excinfo.value) == "positions must be greater than traffic intensity"

    with pytest.raises(Exception) as excinfo:
        erlang.achieved_occupancy(positions=10)
    assert str(excinfo.value) == "positions must be greater than traffic intensity"


@pytest.mark.parametrize(
    ("transactions", "asa", "max_occupancy", "expected_positions"),
    [
        (6, 10, 0.85, 1),     # intensity = 0.6, round(1.6) = 2
        (25, 20, 0.9, 3),     # intensity = 2.5, round(3.5) = 4
        (106, 30, 1.0, 11),   # intensity = 10.6, round(11.6) = 12
    ],
)
def test_required_positions_checks_minimum_stable_headcount(
    transactions, asa, max_occupancy, expected_positions
):
    erlang = ErlangC(transactions=transactions, aht=3, asa=asa, interval=30, shrinkage=0.0)
    assert erlang.service_level(expected_positions) >= 0.8
    assert erlang.achieved_occupancy(expected_positions) <= max_occupancy

    result = erlang.required_positions(service_level=0.8, max_occupancy=max_occupancy)
    assert result["raw_positions"] == expected_positions
    assert result["positions"] == expected_positions
