"""The command line's error codes and exit statuses."""

from __future__ import annotations

from typing import Literal

#: Every failure code the command line emits.
ErrorCode = Literal["usage", "not_found", "failed", "library"]

#: Every failure code the command line emits, mapped to its process exit status.
EXIT_STATUS: dict[ErrorCode, int] = {
    "usage": 2,
    "not_found": 1,
    "failed": 1,
    "library": 3,
}


class CliError(Exception):
    """A failure that ends a command with a code and a message.

    Parameters
    ----------
    code : ErrorCode
        One of the keys in :data:`EXIT_STATUS`.
    message : str
        What went wrong, written to stderr.

    Attributes
    ----------
    code : ErrorCode
        The machine-readable failure code.
    message : str
        The human-readable explanation.
    exit_status : int
        The process exit status this failure returns.
    """

    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_status = EXIT_STATUS[code]
