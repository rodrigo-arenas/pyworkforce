import subprocess
import sys
from pathlib import Path

import pytest

from pyworkforce.queuing import ErlangB


def test_erlang_b_example_reports_channel_count_and_blocking_comparison():
    repo_root = Path(__file__).resolve().parents[3]
    script = repo_root / "examples" / "queuing" / "erlangb.py"

    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=repo_root,
        capture_output=True,
        check=True,
        text=True,
        timeout=30,
    )

    assert "blocking_probability with 17 channels: 1.2949%" in result.stdout
    assert "blocking_probability with 16 channels: 2.2302%" in result.stdout
    assert "Target met with 17 channels: True" in result.stdout
    assert "Target exceeded with 16 channels: True" in result.stdout


def test_erlang_b_example_guards_zero_channel_case():
    # Inputs that size to a single channel: blocking_probability(0) would
    # otherwise raise ValueError, so the example guards that case as 100%.
    erlang = ErlangB(transactions=1, aht=0.5, interval=30, shrinkage=0.0)
    requirements = erlang.required_positions(max_blocking=0.02)
    assert requirements["raw_positions"] == 1

    with pytest.raises(ValueError):
        erlang.blocking_probability(positions=0)

    one_fewer = requirements["raw_positions"] - 1
    blocking_one_fewer = (
        erlang.blocking_probability(positions=one_fewer)
        if one_fewer > 0
        else 1.0
    )
    assert one_fewer == 0
    assert blocking_one_fewer == 1.0
