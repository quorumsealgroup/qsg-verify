"""qsg-verify: offline SHA-256 release and checksum verifier.

Python 3 standard library only. No network access.
"""

from qsg_verify.cli import VERSION, main

__version__ = VERSION
__all__ = ["VERSION", "__version__", "main"]
