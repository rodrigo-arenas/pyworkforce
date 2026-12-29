import subprocess
import sys
import tempfile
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
    repo_root = Path(__file__).resolve().parents[3]
    script = repo_root / "examples" / "queuing" / "erlangb.py"
    source = script.read_text()
    patched_source = source.replace(
        "erlang = ErlangB(transactions=100, aht=3, interval=30, shrinkage=0.0)",
        "erlang = ErlangB(transactions=1, aht=0.5, interval=30, shrinkage=0.0)",
    )
    assert patched_source != source

    with tempfile.TemporaryDirectory() as tmpdir:
        patched_script = Path(tmpdir) / "erlangb_one_channel.py"
        patched_script.write_text(patched_source)
        result = subprocess.run(
            [sys.executable, str(patched_script)],
            cwd=repo_root,
            capture_output=True,
            check=True,
            text=True,
            timeout=30,
        )

    assert "blocking_probability with 1 channels: 1.6393%" in result.stdout
    assert "blocking_probability with 0 channels: 100.0000%" in result.stdout
    assert "Target met with 1 channels: True" in result.stdout
    assert "Target exceeded with 0 channels: True" in result.stdout

    # The library API is unchanged: zero positions still raise ValueError.
    erlang = ErlangB(transactions=1, aht=0.5, interval=30, shrinkage=0.0)
    requirements = erlang.required_positions(max_blocking=0.02)
    assert requirements["raw_positions"] == 1

    with pytest.raises(ValueError):
        erlang.blocking_probability(positions=0)

    one_fewer = requirements["raw_positions"] - 1
    blocking_one_fewer = 1.0 if one_fewer <= 0 else erlang.blocking_probability(positions=one_fewer)
    assert one_fewer == 0
    assert blocking_one_fewer == 1.0
