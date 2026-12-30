# Queue staffing examples

Use the Erlang models to estimate how many agents a contact center needs.
The examples use data defined in each script. They require Python 3.12 to
3.14 and PyWorkforce 0.7.0, with no optional dependencies.

From the repository root, run the examples in this order.

```sh
python -m pip install pyworkforce==0.7.0
python examples/queuing/erlangc.py
python examples/queuing/erlangb.py
python examples/queuing/erlanga.py
python examples/queuing/multierlang.py
python examples/queuing/multierlanga.py
```

1. [Size a queue with Erlang C](erlangc.py). Start here to estimate staffing
   for 100 calls per 30 minutes, assuming callers stay in the queue. The
   example needs 14 agents available to answer calls (`raw_positions`) and
   20 scheduled agents (`positions`) once it accounts for 30% shrinkage.
   About 88.8% of calls are answered within the 20-second target.
2. [Size phone channels with Erlang B](erlangb.py). Use this when callers who
   find every channel busy get a busy signal instead of waiting. For 100 calls
   per 30 minutes, a 3-minute handling time, no shrinkage and a 2% blocking
   target, the script prints 17 channels. It also shows that 16 channels
   exceed the target. There is no waiting-time target because Erlang B has no
   queue.
3. [Account for callers leaving with Erlang A](erlanga.py). Run the same call
   volume with an average patience of five minutes. The script prints 13
   available agents, 19 scheduled agents, and about 2.5% abandonment.
4. [Compare multiple Erlang C scenarios](multierlang.py). Vary call
   volumes, service targets, and agent counts. The first result contains
   four staffing estimates, followed by service levels for 12 combinations
   and the input parameters in matching order. A final run compares three
   service targets at 100 calls.
5. [Compare multiple Erlang A scenarios](multierlanga.py). Vary average
   patience and inspect the resulting table. All three scenarios need 13
   available agents, while abandonment falls from about 3.2% at three
   minutes of patience to about 1.7% at ten.
