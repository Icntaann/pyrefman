"""Where the command line writes its warnings and errors."""

from __future__ import annotations

import json
import sys
from typing import TextIO

from .errors import CliError


class Diagnostics:
    """Write diagnostic lines to stderr, plainly or as JSON Lines.

    Parameters
    ----------
    json_mode : bool, optional
        Whether to write one JSON object per line. Default ``False``, plain text.
    stream : io.TextIOBase, optional
        Where to write. Defaults to ``sys.stderr`` when the object is made.
    """

    def __init__(self, *, json_mode: bool = False, stream: TextIO | None = None) -> None:
        self.json_mode = json_mode
        self._stream = stream if stream is not None else sys.stderr

    def warning(self, message: str) -> None:
        """Write one warning line.

        Parameters
        ----------
        message : str
            The warning sentence.
        """
        if self.json_mode:
            self._stream.write(json.dumps({"warning": message}, ensure_ascii=False) + "\n")
        else:
            self._stream.write(f"warning: {message}\n")

    def error(self, error: CliError) -> None:
        """Write one failure line.

        Parameters
        ----------
        error : CliError
            The failure to report.
        """
        if self.json_mode:
            payload = {"error": {"code": error.code, "message": error.message}}
            self._stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
        else:
            self._stream.write(f"error: {error.message}\n")
