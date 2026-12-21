"""The pyrefman command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from .version import __version__


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return its exit status.

    Parameters
    ----------
    argv : sequence of str, optional
        The arguments to parse, without the program name. Defaults to
        ``sys.argv[1:]``.

    Returns
    -------
    int
        The process exit status: 0 on success.
    """
    parser = argparse.ArgumentParser(prog="pyrefman")
    parser.add_argument("--version", action="store_true")
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
    if args.version:
        print(f"pyrefman {__version__}")
    return 0
