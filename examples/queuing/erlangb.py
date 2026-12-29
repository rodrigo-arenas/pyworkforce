"""
Requirement: Find the number of phone channels (trunks) a team needs when a caller
gets a busy signal whenever every channel is in use.

Number of calls: 100
In a period of minutes: 30
Average Handling Time (minutes): 3
Shrinkage: 0%
Maximum blocking probability (busy signal): 2%

Erlang B is a loss model: there is no waiting room, so a call that finds every
channel busy is blocked and lost. For that reason this example has no waiting-time
(service level or answer time) target, unlike the Erlang C and Erlang A examples.
The only target is the share of calls that may be blocked.
"""

from pyworkforce.queuing import ErlangB

MAX_BLOCKING = 0.02

erlang = ErlangB(transactions=100, aht=3, interval=30, shrinkage=0.0)

channels_requirements = erlang.required_positions(max_blocking=MAX_BLOCKING)
required_channels = channels_requirements["raw_positions"]
print("channels_requirements: ", channels_requirements)

blocking_at_required = erlang.blocking_probability(positions=required_channels)
print(f"blocking_probability with {required_channels} channels: {blocking_at_required:.4%}")

one_fewer = required_channels - 1
if one_fewer > 0:
    blocking_one_fewer = erlang.blocking_probability(positions=one_fewer)
else:
    blocking_one_fewer = 1.0
print(f"blocking_probability with {one_fewer} channels: {blocking_one_fewer:.4%}")

print(f"Target met with {required_channels} channels: {blocking_at_required <= MAX_BLOCKING}")
print(f"Target exceeded with {one_fewer} channels: {blocking_one_fewer > MAX_BLOCKING}")
