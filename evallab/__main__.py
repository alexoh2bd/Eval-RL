"""Context: `python -m evallab` entry point.

Dispatches to `evallab.cli.main`, the same function as the console script.
"""

from evallab.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
