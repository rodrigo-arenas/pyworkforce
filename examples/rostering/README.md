# Employee rostering

Assign named employees to shifts after deciding how many people each shift
needs. Start with the six-day support desk example for a complete roster.
Then run the shorter example to focus on shift blocks.

| Script | What it shows |
| --- | --- |
| [min_hours_roster.py](min_hours_roster.py) | Cover a support desk and its demand peaks while honoring availability, recovery time, and shift blocks. See how weighted preferences affect a feasible roster. |
| [shift_blocks.py](shift_blocks.py) | Keep two operators on the same shift through a day off, then let them swap at the next block. The inputs are in the script. |

## Run

Use the [virtual environment setup](../README.md#set-up) with PyWorkforce 0.7.0.
Both scripts use the base installation. Run these commands from the repository
root.

```bash
python examples/rostering/min_hours_roster.py
python examples/rostering/shift_blocks.py
```

The second script prints two operator timelines. Each operator keeps the same
shift on the days they work in the first block, then switches shifts at the
block boundary.

## Six-day support desk

The desk opens from 07:00 to 23:00. Early covers 07:00 to 15:00, Late covers
15:00 to 23:00, and a shorter Peak shift provides extra coverage from 10:00
to 15:00 on four days. Four fictional employees share the work.

The script loads [rostering_data.json](rostering_data.json) next to itself.
Keep both files together when copying the example. Edit the JSON to try
different staffing policies.

| JSON field | How to read it |
| --- | --- |
| `days`, `resources` | Day labels in order and the employee names used in the rules. Day numbers start at zero, so `2` means Wednesday. |
| `shift_hours` | Each shift's start and end on a 24-hour clock. The end hour is exclusive. This example uses same-day shifts and one-hour periods. |
| `required_resources` | Minimum headcount per shift. Each list has one value per day, in `days` order. |
| `service_hours`, `peak_hours`, `peak_headcount` | Independent checks of the hourly coverage in the result. Every service hour needs at least one employee. Each peak hour needs the headcount for that day. |
| `banned_shifts` | Individual employee, day and shift combinations that the solver must avoid. |
| `min_rest_hours`, `min_working_hours`, `max_resting` | Minimum recovery between shifts on adjacent days, minimum total working hours, and maximum total days off per employee. |
| `shift_block_starts` | Zero-based starts of the planning blocks. `[0, 3]` means Monday to Wednesday and Thursday to Saturday. Each employee keeps one shift type on the days they work in a block. |
| `resources_preferences`, `resources_prioritization` | Preferred shifts and the reward per preference match. Employees without an explicit weight receive one point per match. |

[`shift_coverage_from_hours()`](../../pyworkforce/shifts/coverage.py) turns
clock times into hourly masks. The script uses them to calculate shift lengths
and verify clock-hour coverage. [`MinHoursRoster`](../../pyworkforce/rostering/binary_programming.py)
uses OR-Tools CP-SAT to select the employees for each shift. It must respect
coverage by shift, availability, recovery, working hours and shift blocks.
The script expresses the 12-hour recovery rule by blocking Late followed by
Early or Peak on the next day, including at a block boundary.

Preferences are soft. You can list several preferred shifts for an employee.
Each match subtracts the employee's weight from the objective. The solver
minimizes scheduled hours minus those rewards, so a weight of four contributes
four points for each match.

## Read the output

- The first table shows the assignment for each employee and day. `Off` means
  the employee has no shift that day. `Hits` counts preferred assignments
  and `Reward` multiplies those matches by their weight.
- The coverage table shows assigned and required headcount as `assigned/required`.
  The Service and Peak columns show the lowest hourly headcount within each
  window. A Peak shift of `0/0` can still give hourly peak coverage of `1/1`
  because Early already covers those hours.
- In the default run, Ava gets five Early shifts. Ben covers Wednesday Early
  because Ava is unavailable for it. The solver may choose different employees
  for equivalent assignments with the same objective.

```text
OPTIMAL: 16 assignments, 116 scheduled hours
Objective: 83 = 116 scheduled hours - 33 preference points
```

### Try changing one rule

In the JSON, raise `min_rest_hours` from `12` to `24` and rerun the first
command. Expect `No roster found (INFEASIBLE)`. Monday and Tuesday each need
three people. With a 24-hour recovery rule and fixed shift types within a
block, the same employee cannot work both days, so the four-person team
cannot cover both. Restore `12` to recover the original plan.

To see a preference trade-off, move Ava's weight of `4` to Ben and leave
Noah's weight unchanged. Ava then receives the default weight of `1`. Ben
gets all six Early shifts while total scheduled hours stay at `116`.
