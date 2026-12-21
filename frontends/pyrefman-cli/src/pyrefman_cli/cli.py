"""The pyrefman command line."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NoReturn

from pyrefman import Query, QuerySyntaxError, ReferenceManager

from .diagnostics import Diagnostics
from .errors import CliError
from .render import format_find, format_reference
from .version import __version__

#: The seven plugin entry-point groups, kept on the CLI side because the CLI may import
#: only public ``pyrefman`` names and never ``pyrefman.plugins``.
PLUGIN_GROUPS: tuple[str, ...] = (
    "pyrefman.importers",
    "pyrefman.sources",
    "pyrefman.exporters",
    "pyrefman.resolvers",
    "pyrefman.layouts",
    "pyrefman.repositories",
    "pyrefman.identifiers",
)


class _Parser(argparse.ArgumentParser):
    """An argument parser whose usage errors become :class:`CliError`."""

    def error(self, message: str) -> NoReturn:
        raise CliError("usage", message)


def _global_options(*, suppressed: bool) -> argparse.ArgumentParser:
    """A parent parser carrying the global options, accepted before or after a verb."""
    parent = argparse.ArgumentParser(add_help=False)
    default = argparse.SUPPRESS if suppressed else None
    parent.add_argument("--library", metavar="PATH", default=default, help="the library root")
    parent.add_argument(
        "--version",
        action="store_true",
        default=argparse.SUPPRESS if suppressed else False,
        help="print the version and exit",
    )
    return parent


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="pyrefman",
        description="Query a pyrefman library from the command line.",
        parents=[_global_options(suppressed=False)],
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND", parser_class=_Parser)
    find = subparsers.add_parser(
        "find",
        parents=[_global_options(suppressed=True)],
        help="list or search references",
        allow_abbrev=False,
    )
    find.add_argument("query", nargs="?", metavar="QUERY", help="optional query text")
    show = subparsers.add_parser(
        "show",
        parents=[_global_options(suppressed=True)],
        help="show one reference",
        allow_abbrev=False,
    )
    show.add_argument("key", metavar="KEY", help="citation key or alias")
    return parser


def _accept_extras(args: argparse.Namespace, extras: list[str]) -> None:
    """Accept a query that starts with ``-`` as find's positional, reject other extras."""
    if not extras:
        return
    if args.command == "find" and args.query is None and len(extras) == 1:
        token = extras[0]
        if token.startswith("-") and not token.startswith("--"):
            args.query = token
            return
    raise CliError("usage", f"unrecognized arguments: {' '.join(extras)}")


def _resolve_library(args: argparse.Namespace) -> Path:
    """Choose the library from ``--library`` or ``PYREFMAN_LIBRARY`` and validate it."""
    chosen = getattr(args, "library", None)
    if chosen is None:
        chosen = os.environ.get("PYREFMAN_LIBRARY")
    if not chosen:
        raise CliError("library", "no library: pass --library PATH or set PYREFMAN_LIBRARY")
    path = Path(str(chosen))
    if not path.exists():
        raise CliError("library", f"library does not exist: {chosen}")
    if not path.is_dir():
        raise CliError("library", f"library is not a directory: {chosen}")
    return path


def _run_find(args: argparse.Namespace, manager: ReferenceManager) -> int:
    query = args.query if isinstance(args.query, str) else ""
    references = manager.find(query)
    _write_text(format_find(references))
    return 0


def _run_show(args: argparse.Namespace, manager: ReferenceManager) -> int:
    key = str(args.key)
    matches = manager.find(Query.field("key", "==", key))
    if not matches:
        raise CliError("not_found", f"no reference with key {key!r}")
    if len(matches) > 1:
        keys = ", ".join(sorted(reference.citation_key for reference in matches))
        raise CliError("failed", f"key {key!r} matches several references: {keys}")
    _write_text(format_reference(matches[0]))
    return 0


def _write_text(text: str) -> None:
    """Write a result block, writing nothing at all when it is empty."""
    if text:
        sys.stdout.write(text)


_HANDLERS: dict[str, Callable[[argparse.Namespace, ReferenceManager], int]] = {
    "find": _run_find,
    "show": _run_show,
}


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
        The process exit status: 0 success, 1 refusal or finding, 2 usage, 3 library.
    """
    raw = list(sys.argv[1:] if argv is None else argv)
    try:
        parser = _build_parser()
        args, extras = parser.parse_known_args(raw)
        _accept_extras(args, extras)
        if args.version:
            print(f"pyrefman {__version__}")
            return 0
        if args.command is None:
            raise CliError("usage", "a command is required")
        library = _resolve_library(args)
        manager = ReferenceManager(library)
        return _HANDLERS[args.command](args, manager)
    except CliError as error:
        Diagnostics().error(error)
        return error.exit_status
    except QuerySyntaxError as error:
        failure = CliError("usage", str(error))
        Diagnostics().error(failure)
        return failure.exit_status
    except SystemExit as exit_request:
        code = exit_request.code
        return code if isinstance(code, int) else 1
