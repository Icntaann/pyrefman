"""Where the command line writes its warnings and errors."""

from __future__ import annotations

import sys
from typing import TextIO

from .errors import CliError


class Diagnostics:
    """Write diagnostic lines to stderr.

    Parameters
    ----------
    stream : io.TextIOBase, optional
        Where to write. Defaults to ``sys.stderr`` when the object is made.
    """

    def __init__(self, stream: TextIO | None = None) -> None:
        self._stream = stream if stream is not None else sys.stderr

    def error(self, error: CliError) -> None:
        """Write one failure line.

        Parameters
        ----------
        error : CliError
            The failure to report.
        """
        self._stream.write(f"error: {error.message}\n")
