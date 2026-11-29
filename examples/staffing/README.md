# Multi-skill staffing example

Find a low-cost mix of dedicated and cross-trained agents for a contact
center. [The multi-skill example](multi_skill.py) starts by sizing the
Billing queue with Erlang C and the Technical queue with Erlang A. It
passes the required number of agents available to serve each queue
(`raw_positions`) to `MultiSkillStaffing` and compares a flexible team
with a dedicated-only team.

The call volumes, handling times, skills, and profile costs are in the
script. Use Python 3.12 to 3.14. There are no input files or optional
dependencies.

Run from the repository root.

```sh
python -m pip install pyworkforce==0.7.0
python examples/staffing/multi_skill.py
```

Both queues need 10 agents available for calls. The solver prints an
`OPTIMAL` mix of 10 flexible agents at a cost of 14, compared with a cost
of 20 for the dedicated-only team. Each flexible agent counts toward
both skill requirements, so the coverage table lists 10 for Billing and
10 for Technical with a total headcount of 10.

For an introduction to the first step, see the
[queue staffing examples](../queuing/README.md).
