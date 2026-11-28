---
title: Erlang B in Python for SIP Trunk and Channel Sizing
description: Size SIP trunks and other systems without a waiting queue. Use Erlang B to calculate blocking probability and choose capacity in Python.
---

# Erlang B in Python for SIP Trunk and Channel Sizing {#erlang-b-loss-systems}

In Erlang C and Erlang A, customers who arrive when all agents are busy
**wait in a queue**. In some systems there is **no waiting room at all**: if
every channel or trunk is occupied the call is rejected immediately and the
customer must try again later. The **Erlang B** model (the M/M/c/c queue)
describes these *pure-loss* systems. The [Python example](#basic-usage) finds
17 productive channels for a 2% blocking target at 10 Erlangs of offered traffic.

## When to use Erlang B

| Use case | Why Erlang B fits |
| --- | --- |
| PSTN / SIP trunk sizing | Calls are blocked at the network, not queued |
| IVR / auto-attendant channel capacity | Channels are finite; no hold queue |
| Overflow link sizing in skill-based routing | Overflow is discarded, not retried internally |
| Any *blocked-calls-cleared* operation | Excess demand is shed, not absorbed |

If your system does queue callers, use [Erlang C](/guide/erlangc) (infinite
patience) or [Erlang A](/guide/erlanga) (finite patience) instead.

## The model

![Erlang B sends an arrival straight to a free channel. If every channel is busy, the call is blocked because there is no queue.](../images/erlangb_loss_system.svg)

Erlang B (M/M/c/c) makes three assumptions:

- arrivals follow a **Poisson process**;
- each call occupies exactly one trunk / channel for an exponentially distributed
  holding time;
- there are exactly **c** channels and **no waiting room**, so a call that finds
  all c channels busy is **blocked and lost**.

The blocking probability is computed via the numerically stable recursion:

$$
\begin{aligned}
B(0, A) &= 1 \\
B(n, A) &= \frac{A \cdot B(n-1, A)}{n + A \cdot B(n-1, A)}
\end{aligned}
$$

where $A = \text{transactions} / \text{interval} \times \text{AHT}$ is the
offered traffic in Erlangs. With zero channels, every call is blocked. Each
recursion step calculates the blocking probability with one more channel.

The system is **stable at any finite load** because excess calls are blocked
immediately.

## Basic usage

```python
from pyworkforce.queuing import ErlangB

erlang = ErlangB(transactions=100, aht=3, interval=30, shrinkage=0.3)

result = erlang.required_positions(max_blocking=0.02)
print(result)
```

```text
{'raw_positions': 17,
 'positions': 25,
 'blocking_probability': 0.012948875224726571,
 'occupancy': 0.5806183086913373}
```

::: tip Units
`aht` and `interval` must use the **same time unit** (both minutes in the
example above).
:::

### What the result means

- **`raw_positions`**. The minimum number of productive channels needed to stay
  within the `max_blocking` target.
- **`positions`**. Channels after accounting for shrinkage:
  `ceil(raw_positions / (1 − shrinkage))`.
- **`blocking_probability`**. The achieved blocking probability at `raw_positions`.
- **`occupancy`**. Expected fraction of busy channels (carried traffic / channels).

### Adding an occupancy cap

Pass `max_occupancy` to reject solutions where servers are overloaded even
if the blocking target is met:

```python
result = erlang.required_positions(max_blocking=0.02, max_occupancy=0.85)
```

## Evaluating a fixed number of channels

You can also assess performance for a known number of channels rather than
sizing from scratch:

```python
erlang.blocking_probability(positions=20)   # probability a call is blocked
erlang.achieved_occupancy(positions=20)     # server utilisation
```

If your `positions` figure already includes shrinkage, pass
`scale_positions=True`:

```python
erlang.blocking_probability(positions=25, scale_positions=True)
```

## Parameters

| Parameter | Meaning |
| --- | --- |
| `transactions` | Calls (or tasks) arriving in the interval |
| `aht` | Average holding time per call |
| `interval` | Interval length (same unit as `aht`) |
| `shrinkage` | Fraction of unavailable time, in `[0, 1)` |

`ErlangB` does **not** take an `asa` parameter because there is no waiting in
this model.

## Running many scenarios with MultiErlangB

`MultiErlangB` sweeps a parameter grid in parallel, exactly like
[`MultiErlangC`](/guide/multierlang):

```python
from pyworkforce.queuing import MultiErlangB
from pyworkforce.utils import results_to_dataframe

param_grid = {
    "transactions": [80, 100, 120],
    "aht": [3],
    "interval": [30],
    "shrinkage": [0.0],
}
multi = MultiErlangB(param_grid=param_grid, n_jobs=-1)

scenarios = {"max_blocking": [0.01, 0.02]}
results = multi.required_positions(scenarios)

df = results_to_dataframe(results, multi.required_positions_params)
print(df[["transactions", "max_blocking", "raw_positions", "blocking_probability"]].to_string(index=False))
```

```text
 transactions  max_blocking  raw_positions  blocking_probability
           80          0.01             15              0.009101
           80          0.02             14              0.017221
          100          0.01             18              0.007142
          100          0.02             17              0.012949
          120          0.01             20              0.009796
          120          0.02             19              0.016488
```

## Erlang B vs Erlang C vs Erlang A

| | Erlang B | Erlang C | Erlang A |
| --- | --- | --- | --- |
| Waiting room? | No, calls are blocked | Yes, unlimited patience | Yes, finite patience |
| Stable at any load? | Yes | No (`c > A` required) | Yes |
| Key metric | blocking probability | service level | service level + abandonment |
| Typical use | trunks, channels | call center headcount | call center headcount |

## Common pitfalls

- Erlang B is for blocked-calls-cleared systems. If callers can wait, use
  Erlang C or Erlang A instead.
- `aht` and `interval` must use the same unit.
- `max_blocking` is usually a small probability such as `0.01` or `0.02`, not a
  percentage integer.
- Check occupancy as well as blocking when high utilization creates operational
  risk.

See the [Erlang B API reference](/api/queuing#erlangb) for all methods and return values.
