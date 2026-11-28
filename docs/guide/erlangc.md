---
description: Use Erlang C in Python to size a call center. Work through an 80/20 service target, an occupancy limit, and shrinkage to get 20 scheduled agents.
---

# Erlang C in Python for Call Center Staffing {#erlang-c}

Erlang C estimates how many agents a call center needs to meet a target wait
time when callers stay in the queue. In the [Python example](#basic-usage), 100
calls in 30 minutes with a three-minute average handle time need 14 productive
agents to meet an 80% in 20 seconds target and an 85% occupancy limit. At 30%
shrinkage, schedule 20 agents so enough are available to take calls.

## The queue system

Erlang C represents the system as a queue with these assumptions:

- arrivals follow a **Poisson process** with a constant rate;
- each resource handles **one transaction at a time**;
- there is a fixed number of positions available in the interval;
- when all positions are busy, transactions **wait in an infinite queue**;
- handling times follow an **exponential distribution**;
- callers stay in the queue until service begins.

![Erlang C callers wait for the next available agent. Each caller leaves after service is complete.](../images/erlangc_queue_system.svg)

## Key terms

| Term | Meaning |
| --- | --- |
| **Transactions** | Number of incoming requests in the interval |
| **Arrival rate** | Transactions per unit of time |
| **AHT** | Average handle time, or the time a resource spends on one transaction |
| **ASA** | Average speed of answer, used here as the target wait before handling starts |
| **Shrinkage** | Fraction of time a resource is unavailable (breaks, training, …) |
| **Occupancy** | Fraction of time a resource is actually handling transactions |
| **Service level** | Fraction of transactions answered within the ASA target |

Calculate the **traffic intensity** (offered load, in Erlangs) as follows.

$$
A = \frac{\text{transactions}}{\text{interval}} \times \text{AHT}
$$

Multiply arrivals per unit of time by the average time spent on each call.
The result is available as the `intensity` attribute.

## Basic usage

```python
from pyworkforce.queuing import ErlangC

erlang = ErlangC(transactions=100, asa=20 / 60, aht=3, interval=30, shrinkage=0.3)

requirements = erlang.required_positions(service_level=0.8, max_occupancy=0.85)
print(requirements)
```

```text
{'raw_positions': 14,
 'positions': 20,
 'service_level': 0.8883500191794669,
 'occupancy': 0.7142857142857143,
 'waiting_probability': 0.1741319335950498}
```

::: tip Units
`asa`, `aht` and `interval` must all use the **same time unit**. In the example
above everything is in minutes, so a 20-second ASA target is `20 / 60`.
:::

### What the result means

- **`raw_positions`**. Productive positions required before shrinkage.
- **`positions`**. Positions to staff after accounting for shrinkage,
  `ceil(raw_positions / (1 - shrinkage))`.
- **`service_level`**. The achieved service level at `raw_positions`.
- **`occupancy`**. Achieved occupancy, capped by `max_occupancy`.
- **`waiting_probability`**. Probability an arriving transaction waits.

## Evaluating a fixed number of positions

Use the [staffing curve tutorial](/guide/staffing-curve) to compare candidate
headcounts against service and occupancy targets in one table and figure.

Besides sizing the team, you can evaluate metrics for a given number of
positions:

```python
erlang.waiting_probability(positions=20)   # P(wait)
erlang.service_level(positions=20)         # achieved service level
erlang.achieved_occupancy(positions=20)    # occupancy
```

If your `positions` figure already includes shrinkage, pass
`scale_positions=True` so the productive positions are derived from it:

```python
erlang.service_level(positions=20, scale_positions=True)
```

## Inspecting the estimator

Like a scikit-learn estimator, `ErlangC` has a readable `repr` and
`get_params()`:

```python
>>> erlang
ErlangC(transactions=100, aht=3, asa=0.333..., interval=30, shrinkage=0.3)
>>> erlang.get_params()
{'transactions': 100, 'aht': 3, 'asa': 0.333..., 'interval': 30, 'shrinkage': 0.3}
```

## When Erlang C is not enough

See the [queueing API reference](/api/queuing#erlangc) for all Erlang C methods.

Erlang C assumes callers stay until served. If callers regularly hang up before
an agent answers, the [Erlang A model](/guide/erlanga) lets you model their patience
and estimate abandonment alongside staffing.

## Common pitfalls

- Keep `asa`, `aht` and `interval` in the same unit.
- Do not treat `positions` and `raw_positions` as interchangeable:
  `positions` includes shrinkage.
- Erlang C requires enough productive positions for system stability. If demand
  is too high for a proposed position count, increase positions or use
  `required_positions`.
- Use Erlang A when customer abandonment is a major part of the operation.
