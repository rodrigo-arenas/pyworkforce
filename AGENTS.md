# pyworkforce

Python workforce planning library. Check CONTRIBUTING.md for contributor setup and CI.
Preserve public imports, parameter meanings, return shapes and units. Verify numerical changes against reference cases, boundary inputs and realistic tolerances. Review critical numerical changes independently.

Use the affected module's tests, e.g. `python -m pytest pyworkforce/queuing/tests/test_abandonment.py`, plus `ruff check` on changed paths. Keep examples and docstrings consistent. Use doctests for affected examples. Reserve the full coverage matrix for release or requested parity. Never publish or tag without authorization.
