# PyWorkforce examples

Use these scripts to learn one planning step at a time, from sizing a queue to
assigning named employees to shifts.

## Set up

Keep a checkout of this repository so each script has its data files. Create a
virtual environment with Python 3.12, 3.13, or 3.14.

**macOS or Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the published library and run the commands from the repository root.

```bash
python -m pip install "pyworkforce==0.7.0"
```

The period shortfall chart uses Matplotlib. Install the plotting extra to run
that example.

```bash
python -m pip install "pyworkforce[plot]==0.7.0"
```

## Choose a starting point

| Directory | Question it answers | Start with |
| --- | --- | --- |
| [Queuing](queuing/README.md) | How many people do we need for an interval of demand? | [Erlang C staffing](queuing/erlangc.py) |
| [Staffing](staffing/README.md) | Which mix of skills covers several queues? | [Multi-skill staffing](staffing/multi_skill.py) |
| [Scheduling](scheduling/README.md) | How many people should work each shift, and where can breaks go? | [Build coverage from shift hours](scheduling/build_shifts_coverage.py) |
| [Rostering](rostering/README.md) | Which employees should work the required shifts? | [Six-day support desk roster](rostering/min_hours_roster.py) |

## Walk through the planning steps

[End-to-end planning](end_to_end_planning.py) turns a synthetic call forecast
into hourly staffing targets with Erlang C and Erlang A, then uses clock-hour
coverage to choose shift headcounts. The final step uses a separate two-day
dataset to illustrate named employee assignments.

```bash
python examples/end_to_end_planning.py
```

Expect hourly staffing series totaling 193 agent-hours with Erlang C and 184
with Erlang A, followed by a 24-hour coverage table. The shift schedule uses
30 assignments, and the separate named roster schedules 82 employee-hours.
All inputs are in the script.
