# Contributing

The planner and its test suite use the Python standard library. Run commands from the repository root and use fictional IPv4 data in tests and examples.

## Run the tests

Use Python 3.9 or later.

```sh
python3 -m unittest discover -s tests -v
```

## Measure coverage locally

Use Python 3.14 and coverage.py 7.15.4 to match CI.

```sh
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install 'coverage==7.15.4'
python -m coverage erase
python -m coverage run -m unittest discover -s tests -v
python -m coverage combine
python -m coverage report -m
python -m coverage json -o coverage.json
python -c 'import json, sys; sys.exit(0 if json.load(open("coverage.json"))["totals"]["percent_covered"] >= 95 else 1)'
```

The coverage configuration measures lines and branches in `planner.py`, including code exercised by CLI subprocesses. The final command uses the unrounded percentage and exits with a nonzero status if combined coverage is below 95%.

## Before merging into main

Open a pull request targeting `main`. Both jobs in the [Tests workflow](https://github.com/iamsamrz/network-renumbering-planner/actions/workflows/tests.yml) must pass.

- **`tests (3.9)`** runs the unit tests on the minimum supported Python version.
- **`tests (3.14)`** runs the unit tests with coverage, uploads the `coverage` artifact, and enforces the 95% minimum.

Both jobs also run the fictional two-site example and expect exit code `1` because the sample deliberately contains blocked rows. The unit tests verify the full address map, including the collision, reserved destinations, and the address that does not fit.
