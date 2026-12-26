"""Allow `python -m qsg_verify`."""

import sys

from qsg_verify.cli import main

if __name__ == "__main__":
    sys.exit(main())
