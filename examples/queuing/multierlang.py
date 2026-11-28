from pprint import PrettyPrinter

from pyworkforce.queuing import MultiErlangC

pp = PrettyPrinter(indent=2)

param_grid = {"transactions": [100, 200], "aht": [3], "interval": [30], "asa": [20 / 60], "shrinkage": [0.3]}
required_positions_scenarios = {"service_level": [0.85, 0.9], "max_occupancy": [0.8]}
# Test scheduled and productive headcounts above the maximum offered load of 20 Erlangs.
service_level_scenarios = {"positions": [31, 35, 40], "scale_positions": [True, False]}

multi_erlang = MultiErlangC(param_grid=param_grid, n_jobs=-1)

required_positions_grid = multi_erlang.required_positions(arguments_grid=required_positions_scenarios)
print(required_positions_grid)

service_level_grid = multi_erlang.service_level(arguments_grid=service_level_scenarios)
print(service_level_grid)
pp.pprint(multi_erlang.service_level_params)

param_grid = {"transactions": [100], "aht": [3], "interval": [30], "asa": [20 / 60], "shrinkage": [0.3]}
multi_erlang = MultiErlangC(param_grid=param_grid, n_jobs=-1)

required_positions_scenarios = {"service_level": [0.7, 0.85, 0.9], "max_occupancy": [0.8]}

positions_requirements = multi_erlang.required_positions(required_positions_scenarios)
print("positions_requirements: ", positions_requirements)
