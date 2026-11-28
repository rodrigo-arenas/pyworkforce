---
title: Workforce Planning with PyWorkforce
description: See how queue sizing, multi-skill staffing, shift scheduling, employee rostering, and break scheduling fit together in PyWorkforce.
---

# Introduction

**pyworkforce** is a Python package with tools for workforce management
problems such as queue staffing, shift scheduling, rostering and
operations-research optimization. It is especially well suited to contact /
call centers, but the same techniques apply to hospitals, retail, logistics,
network capacity planning and any operation that has to match a variable
demand with a finite number of resources.

The package is organized around planning steps that usually happen in
sequence:

## 1. Queuing. *How many resources do I need?*

Given an incoming demand (for example, calls arriving at a call center), how
many agents or channels are required to hit a service target?

- [`ErlangC`](/guide/erlangc). The classic M/M/c queue: Poisson arrivals,
  exponential handling times, an infinite queue and no abandonment.
- [`ErlangA`](/guide/erlanga). The M/M/c+M queue, which additionally models
  customers who **abandon** the queue if they wait too long. This is closer to
  reality for most contact centers.
- [`ErlangB`](/guide/erlangb). The M/M/c/c **loss queue**: no waiting room,
  blocked calls are shed. Use this for trunk / SIP channel sizing.
- [`MultiErlangC`](/guide/multierlang) / `MultiErlangA` / `MultiErlangB`.
  Evaluate many scenarios at once from a parameter grid, with a scikit-learn-like
  interface.

## 2. Staffing. *What is the optimal skill mix?*

When your team handles multiple contact types (languages, queues, skill groups),
you need to decide how many agents of each skill profile to hire so that every
skill's coverage requirement is met at the lowest possible cost.

- [`MultiSkillStaffing`](/guide/staffing). Solves the integer programme that
  minimises total weighted headcount given per-skill requirements. Flexible
  (multi-skilled) agents count towards every skill they hold, so the solver
  automatically trades off dedicated vs. flexible hiring.

## 3. Scheduling. *How many people per shift?*

Once you know the resources required per period of the day, decide how many
people to place on each predefined shift.

- [`MinAbsDifference`](/guide/scheduling). Minimize the absolute difference
  between required and scheduled resources.
- [`MinRequiredResources`](/guide/scheduling). Minimize the (optionally
  weighted) number of scheduled resources while covering every period.

The [shift coverage builders](/guide/shifts) help you create the
`shifts_coverage` definitions these solvers expect without writing 0/1 arrays
by hand.

## 4. Rostering. *Who works when?*

Assign **named** resources to days and shifts while respecting rules such as
banned shifts, rest days, minimum working hours, non-sequential shifts and
personal preferences.

- [`MinHoursRoster`](/guide/rostering). Build a resource-level roster that
  covers the shift requirements with the minimum scheduled hours.

## 5. Break scheduling. *When do breaks happen?*

Use the counts by shift and day to assign breaks to agent slots while
preserving minimum coverage. This step can run independently of named rostering.

- [`BreakScheduler`](/guide/breaks). CP-SAT solver that places breaks inside
  shift windows, prevents overlaps, and respects per-period coverage constraints.

## Design principles

pyworkforce aims for a **scikit-learn level of friendliness**:

- consistent constructors and clear, actionable error messages;
- `get_params()` and readable `repr()` on every estimator;
- the last result is stored on the estimator (`solution_`) after solving;
- deterministic, well-tested numerical methods.

Ready? Head to [Installation](/guide/installation) and the
[Quick Start](/guide/quickstart), or jump straight into the
[end-to-end tutorial](/guide/end-to-end).
