"""The pyrefman command line."""

from __future__ import annotations

import argparse
import json
import os
import sys
import warnings
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NoReturn

from pyrefman import Query, QuerySyntaxError, ReferenceManager

from .config import CliConfig, load_config, resolve_path
from .diagnostics import Diagnostics
from .errors import CliError
from .render import (
    format_attachment,
    format_check_report,
    format_find,
    format_import_report,
    format_merge_report,
    format_organize_report,
    format_plugins,
    format_reconcile_report,
    format_reference,
    format_update_report,
)
from .serialize import attachment_document, jsonable, reference_document
from .version import __version__

#: The seven plugin kinds, in the order the CLI lists them. Kept on the CLI side because
#: the CLI may import only public ``pyrefman`` names and never ``pyrefman.plugins``.
PLUGIN_GROUPS: tuple[str, ...] = (
    "importers",
    "sources",
    "exporters",
    "resolvers",
    "layouts",
    "repositories",
    "identifiers",
)


class _Parser(argparse.ArgumentParser):
    """An argument parser whose usage errors become :class:`CliError`."""

    def error(self, message: str) -> NoReturn:
        raise CliError("usage", message)


def _global_options(*, suppressed: bool) -> _Parser:
    """A parent parser carrying the global options, accepted before or after a verb."""
    parent = _Parser(add_help=False)
    parent.add_argument(
        "--library",
        metavar="PATH",
        default=argparse.SUPPRESS if suppressed else None,
        help="the library root",
    )
    parent.add_argument(
        "--config",
        metavar="PATH",
        default=argparse.SUPPRESS if suppressed else None,
        help="the configuration file to read",
    )
    parent.add_argument(
        "--no-config",
        action="store_true",
        default=argparse.SUPPRESS if suppressed else False,
        help="ignore the configuration file",
    )
    parent.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS if suppressed else False,
        help="write the result as JSON and diagnostics as JSON Lines",
    )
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
    add = subparsers.add_parser(
        "add",
        parents=[_global_options(suppressed=True)],
        help="add a reference",
        allow_abbrev=False,
    )
    add.add_argument("--title", default=None, help="the title")
    add.add_argument(
        "--author",
        action="append",
        default=None,
        metavar='"Family, Given"',
        help="an author name; repeatable",
    )
    add.add_argument("--year", type=int, default=None, metavar="YYYY", help="the issued year")
    add.add_argument(
        "--type",
        default="article",
        metavar="TYPE",
        help="the CSL item type",
    )
    add.add_argument("--key", default=None, metavar="KEY", help="the citation key")
    add.add_argument(
        "--field",
        action="append",
        default=None,
        metavar="NAME=VALUE",
        help="a CSL field; a value starting with { or [ is JSON; repeatable",
    )
    add.add_argument(
        "--collection",
        action="append",
        default=None,
        metavar="PATH",
        help="a collection to file the reference in; repeatable",
    )
    add.add_argument("--origin", default="manual", help="the provenance origin")
    add.add_argument("--identifier", default=None, help="a DOI, ISBN or arXiv id to resolve")
    import_verb = subparsers.add_parser(
        "import",
        parents=[_global_options(suppressed=True)],
        help="import references from a file or a Source",
        allow_abbrev=False,
    )
    import_verb.add_argument("path", nargs="?", metavar="PATH", help="the file to import")
    import_verb.add_argument("--fmt", default=None, metavar="FORMAT", help="the importer name")
    import_verb.add_argument(
        "--enrich",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="resolve identifiers the importer supplied",
    )
    import_verb.add_argument(
        "--source",
        default=None,
        metavar="NAME",
        help="import from a registered Source instead of a file",
    )
    import_verb.add_argument(
        "--collections",
        choices=("store", "ignore"),
        default="store",
        help="keep or drop the Source's collections",
    )
    export_verb = subparsers.add_parser(
        "export",
        parents=[_global_options(suppressed=True)],
        help="export the library in a plugin format",
        allow_abbrev=False,
    )
    export_verb.add_argument("path", metavar="PATH", help="the file to write")
    export_verb.add_argument("--fmt", default="bibtex", metavar="FORMAT", help="the exporter name")
    cite_verb = subparsers.add_parser(
        "cite",
        parents=[_global_options(suppressed=True)],
        help="render one reference as a citation",
        allow_abbrev=False,
    )
    cite_verb.add_argument("key", metavar="KEY", help="citation key or alias")
    cite_verb.add_argument(
        "--style", default="author-year", metavar="STYLE", help="the citation style"
    )
    rename = subparsers.add_parser(
        "rename",
        parents=[_global_options(suppressed=True)],
        help="give a reference a new citation key",
        allow_abbrev=False,
    )
    rename.add_argument("old", metavar="OLD", help="the current key or alias")
    rename.add_argument("new", metavar="NEW", help="the new citation key")
    merge = subparsers.add_parser(
        "merge",
        parents=[_global_options(suppressed=True)],
        help="fold one reference into another",
        allow_abbrev=False,
    )
    merge.add_argument("keep", metavar="KEEP", help="the key that survives")
    merge.add_argument("other", metavar="OTHER", help="the key that is folded in")
    merge.add_argument(
        "--yes",
        action="store_true",
        help="confirm folding the two references",
    )
    attach = subparsers.add_parser(
        "attach",
        parents=[_global_options(suppressed=True)],
        help="attach a file to a reference",
        allow_abbrev=False,
    )
    attach.add_argument("key", metavar="KEY", help="citation key or alias")
    attach.add_argument("file", metavar="FILE", help="the file to copy in")
    attach.add_argument("--origin", default="manual", help="how the file arrived")
    organize = subparsers.add_parser(
        "organize",
        parents=[_global_options(suppressed=True)],
        help="move records and attachments onto the layout",
        allow_abbrev=False,
    )
    organize.add_argument(
        "key",
        nargs="?",
        metavar="KEY",
        default=None,
        help="citation key or alias of the one reference to organize",
    )
    organize.add_argument(
        "--apply",
        action="store_true",
        help="perform the planned moves instead of only printing them",
    )
    update = subparsers.add_parser(
        "update",
        parents=[_global_options(suppressed=True)],
        help="change fields or type of a reference",
        allow_abbrev=False,
    )
    update.add_argument("key", metavar="KEY", help="citation key or alias")
    update.add_argument("--title", default=None, help="the title")
    update.add_argument(
        "--author",
        action="append",
        default=None,
        metavar='"Family, Given"',
        help="an author name; repeatable",
    )
    update.add_argument("--year", type=int, default=None, metavar="YYYY", help="the issued year")
    update.add_argument("--type", default=None, metavar="TYPE", help="the CSL item type")
    update.add_argument(
        "--field",
        action="append",
        default=None,
        metavar="NAME=VALUE",
        help="a CSL field; a value starting with { or [ is JSON; repeatable",
    )
    update.add_argument(
        "--clear-field",
        action="append",
        default=None,
        metavar="NAME",
        help="a CSL field to remove; repeatable",
    )
    update.add_argument("--origin", default="manual", help="the provenance origin")
    update.add_argument(
        "--new-key",
        default=None,
        metavar="NEW",
        help="the new citation key; the old key stays an alias",
    )
    update.add_argument(
        "--refresh-key",
        action="store_true",
        help="derive a new key through the active key pattern",
    )
    subparsers.add_parser(
        "reconcile",
        parents=[_global_options(suppressed=True)],
        help="report drift between records and the index",
        allow_abbrev=False,
    )
    subparsers.add_parser(
        "check",
        parents=[_global_options(suppressed=True)],
        help="report layout conformance and search status",
        allow_abbrev=False,
    )
    subparsers.add_parser(
        "plugins",
        parents=[_global_options(suppressed=True)],
        help="list installed plugins and load warnings",
        allow_abbrev=False,
    )
    return parser


def _wants_json(argv: list[str]) -> bool:
    """Whether ``--json`` appears as an option, for formatting a parse error."""
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == "--":
            break
        if token in ("--library", "--config"):
            index += 2
            continue
        if token.startswith(("--library=", "--config=")):
            index += 1
            continue
        if token == "--json":
            return True
        index += 1
    return False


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


def _resolve_library(args: argparse.Namespace, config: CliConfig) -> Path:
    """Choose the library from the flag, the environment, configuration and validate it."""
    chosen = config.library
    option = getattr(args, "library", None)
    if option is not None:
        chosen = option
    else:
        environment = os.environ.get("PYREFMAN_LIBRARY")
        if environment:
            chosen = environment
    if chosen == "":
        raise CliError("library", "--library requires a non-empty PATH")
    path = resolve_path(str(chosen))
    if not path.exists():
        raise CliError("library", f"library does not exist: {chosen}")
    if not path.is_dir():
        raise CliError("library", f"library is not a directory: {chosen}")
    return path


def _open_manager(
    library: Path, diagnostics: Diagnostics, *, unique_keys: bool = True
) -> ReferenceManager:
    """Open a manager, routing construction warnings to the chosen diagnostic format."""
    caught: list[warnings.WarningMessage]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            manager = ReferenceManager(library, unique_keys=unique_keys)
        except OSError as error:
            raise CliError("library", f"cannot open library {library}: {error}") from error
    for warning in caught:
        diagnostics.warning(str(warning.message))
    return manager


def _key_error(error: KeyError, fallback: object) -> CliError:
    """Turn a facade key-lookup failure into a ``not_found`` CLI error.

    Parameters
    ----------
    error : KeyError
        The failure raised by the facade.
    fallback : object
        The key to name when the exception carries no argument.

    Returns
    -------
    CliError
        With code ``not_found`` and the missing key in the message.
    """
    key = error.args[0] if error.args else fallback
    return CliError("not_found", f"no reference with key {key!r}")


def _emit(args: argparse.Namespace, *, document: Any, text: str) -> int:
    """Write one command result as JSON under ``--json`` or plain text otherwise.

    Parameters
    ----------
    args : argparse.Namespace
        The parsed arguments; a true ``json`` attribute selects JSON.
    document : Any
        The result value to serialise under ``--json``.
    text : str
        The plain-text block to write otherwise.

    Returns
    -------
    int
        Always ``0`` so a handler can return this call directly.
    """
    if bool(getattr(args, "json", False)):
        _write_json(document)
    else:
        _write_text(text)
    return 0


def _run_find(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    query = args.query if isinstance(args.query, str) else ""
    references = manager.find(query)
    return _emit(
        args,
        document=[reference_document(reference) for reference in references],
        text=format_find(references),
    )


def _run_show(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    key = str(args.key)
    matches = manager.find(Query.field("key", "==", key))
    if not matches:
        raise CliError("not_found", f"no reference with key {key!r}")
    if len(matches) > 1:
        keys = ", ".join(sorted(reference.citation_key for reference in matches))
        raise CliError("failed", f"key {key!r} matches several references: {keys}")
    return _emit(
        args,
        document=reference_document(matches[0]),
        text=format_reference(matches[0]),
    )


def _parse_author(text: str) -> dict[str, str]:
    """Read one ``Family, Given`` name; a value without a comma is the family name.

    Parameters
    ----------
    text : str
        The author as the caller wrote it.

    Returns
    -------
    dict
        A CSL name object with ``family`` and, when supplied, ``given``.
    """
    family, comma, given = text.partition(",")
    family = family.strip()
    given = given.strip()
    name: dict[str, str] = {"family": family}
    if comma and given:
        name["given"] = given
    return name


def _parse_field(spec: str) -> tuple[str, Any]:
    """Read one ``NAME=VALUE`` field, parsing a JSON object or array value.

    Parameters
    ----------
    spec : str
        The field as the caller wrote it.

    Returns
    -------
    tuple of (str, Any)
        The CSL field name and its value: a string unless the value starts with
        ``{`` or ``[``, in which case it is parsed as JSON.

    Raises
    ------
    CliError
        With code ``usage`` when there is no ``=`` or the JSON is malformed.
    """
    name, separator, raw = spec.partition("=")
    if not separator or not name:
        raise CliError("usage", f"invalid --field {spec!r}: expected NAME=VALUE")
    if raw.startswith(("{", "[")):
        try:
            value: Any = json.loads(raw)
        except json.JSONDecodeError as error:
            raise CliError("usage", f"invalid JSON in --field {name}: {error.msg}") from error
    else:
        value = raw
    return name, value


def _run_add(args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics) -> int:
    fields: dict[str, Any] = {}
    for spec in args.field or []:
        name, value = _parse_field(spec)
        fields[name] = value
    if args.title is not None:
        fields["title"] = args.title
    if args.author:
        fields["author"] = [_parse_author(author) for author in args.author]
    if args.year is not None:
        fields["issued"] = {"date-parts": [[args.year]]}
    reference = manager.add(
        fields or None,
        type=args.type,
        key=args.key,
        origin=args.origin,
        identifier=args.identifier,
        collections=args.collection or None,
    )
    if reference is None:
        resolution = manager.last_resolution
        reason = (
            resolution.error
            if resolution is not None and resolution.error
            else "identifier could not be resolved"
        )
        detail = f"cannot resolve {args.identifier}: {reason}" if args.identifier else reason
        raise CliError("not_found", detail)
    return _emit(
        args,
        document=reference_document(reference),
        text=format_reference(reference),
    )


def _run_import(
    args: argparse.Namespace, manager: ReferenceManager, diagnostics: Diagnostics
) -> int:
    if args.path is not None and args.source is not None:
        raise CliError("usage", "import takes a PATH or --source NAME, not both")
    if args.path is None and args.source is None:
        raise CliError("usage", "import needs a PATH or --source NAME")
    if args.source is not None:
        report = manager.import_source(args.source, collections=args.collections)
    else:
        report = manager.import_from(args.path, fmt=args.fmt, enrich=args.enrich)
    for warning in report.warnings:
        diagnostics.warning(warning)
    return _emit(args, document=report, text=format_import_report(report))


def _run_export(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    try:
        written = manager.export_to(args.path, fmt=args.fmt)
    except ValueError as error:
        raise CliError("usage", str(error)) from error
    return _emit(args, document=str(written), text=f"{written}\n")


def _run_cite(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    style = str(args.style)
    if style not in manager.available_styles:
        available = ", ".join(manager.available_styles)
        raise CliError("usage", f"unknown citation style {style!r}: try one of {available}")
    try:
        citation = manager.cite(str(args.key), style)
    except KeyError as error:
        raise _key_error(error, args.key) from error
    return _emit(args, document=citation, text=f"{citation}\n")


def _run_rename(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    try:
        reference = manager.rename(str(args.old), str(args.new))
    except KeyError as error:
        raise _key_error(error, args.old) from error
    return _emit(
        args,
        document=reference_document(reference),
        text=format_reference(reference),
    )


def _run_merge(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    if not bool(args.yes):
        raise CliError("usage", "merge needs --yes to fold the two references")
    try:
        report = manager.merge(str(args.keep), str(args.other))
    except KeyError as error:
        raise _key_error(error, args.keep) from error
    return _emit(args, document=report, text=format_merge_report(report))


def _run_attach(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    try:
        attachment = manager.attach(str(args.key), args.file, origin=str(args.origin))
    except KeyError as error:
        raise _key_error(error, args.key) from error
    except (ValueError, NotImplementedError, OSError) as error:
        raise CliError("failed", str(error)) from error
    return _emit(
        args,
        document=attachment_document(attachment),
        text=format_attachment(attachment),
    )


def _run_organize(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    key = str(args.key) if args.key is not None else None
    try:
        report = manager.organize(dry_run=not bool(args.apply), key=key)
    except KeyError as error:
        raise _key_error(error, args.key) from error
    return _emit(
        args,
        document={"moved": report.moved, "moves": report.moves, "renames": report.renames},
        text=format_organize_report(report),
    )


def _update_patch(args: argparse.Namespace) -> dict[str, Any]:
    """Build the field patch for ``update`` from the supplied flags.

    Parameters
    ----------
    args : argparse.Namespace
        The parsed ``update`` arguments.

    Returns
    -------
    dict
        Only the supplied fields, with ``None`` for each cleared field.

    Raises
    ------
    CliError
        With code ``usage`` when a field is both set and cleared.
    """
    fields: dict[str, Any] = {}
    for spec in args.field or []:
        name, value = _parse_field(spec)
        fields[name] = value
    if args.title is not None:
        fields["title"] = args.title
    if args.author:
        fields["author"] = [_parse_author(author) for author in args.author]
    if args.year is not None:
        fields["issued"] = {"date-parts": [[args.year]]}
    cleared = list(args.clear_field or [])
    conflicts = sorted(set(fields) & set(cleared))
    if conflicts:
        raise CliError("usage", f"cannot both set and clear field {conflicts[0]!r}")
    patch = dict(fields)
    for name in cleared:
        patch[name] = None
    return patch


def _run_update(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    patch = _update_patch(args)
    if args.new_key is not None and args.refresh_key:
        raise CliError("usage", "update cannot combine --new-key and --refresh-key")
    if not patch and args.type is None and args.new_key is None and not args.refresh_key:
        raise CliError(
            "usage",
            "update needs a change: give --field, --clear-field, --title, --author, --year, "
            "--type, --new-key or --refresh-key",
        )
    try:
        report = manager.update(
            str(args.key),
            patch or None,
            type=args.type,
            new_key=args.new_key,
            refresh_key=bool(args.refresh_key),
            origin=str(args.origin),
        )
    except KeyError as error:
        raise _key_error(error, args.key) from error
    except (ValueError, NotImplementedError, OSError) as error:
        raise CliError("failed", str(error)) from error
    return _emit(
        args,
        document={
            "reference": reference_document(report.reference),
            "moves": report.moves,
            "renames": report.renames,
        },
        text=format_update_report(report),
    )


def _run_reconcile(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    report = manager.reconcile()
    return _emit(args, document=report, text=format_reconcile_report(report))


def _run_check(
    args: argparse.Namespace, manager: ReferenceManager, _diagnostics: Diagnostics
) -> int:
    report = manager.check()
    _emit(args, document=report, text=format_check_report(report))
    return 0 if report.clean else 1


def _run_plugins(
    args: argparse.Namespace, manager: ReferenceManager, diagnostics: Diagnostics
) -> int:
    plugins = {group: sorted(manager.registry.of(group)) for group in PLUGIN_GROUPS}
    warnings = list(manager.plugin_warnings)
    for warning in warnings:
        diagnostics.warning(warning)
    return _emit(
        args,
        document={"plugins": plugins, "warnings": warnings},
        text=format_plugins(plugins, warnings),
    )


def _write_text(text: str) -> None:
    """Write a result block, writing nothing at all when it is empty."""
    if text:
        sys.stdout.write(text)


def _write_json(value: Any) -> None:
    """Write one JSON value alone on stdout."""
    sys.stdout.write(json.dumps(jsonable(value), ensure_ascii=False, indent=2) + "\n")


_HANDLERS: dict[str, Callable[[argparse.Namespace, ReferenceManager, Diagnostics], int]] = {
    "find": _run_find,
    "show": _run_show,
    "add": _run_add,
    "import": _run_import,
    "export": _run_export,
    "cite": _run_cite,
    "rename": _run_rename,
    "merge": _run_merge,
    "attach": _run_attach,
    "organize": _run_organize,
    "update": _run_update,
    "reconcile": _run_reconcile,
    "check": _run_check,
    "plugins": _run_plugins,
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
    json_mode = _wants_json(raw)
    try:
        parser = _build_parser()
        args, extras = parser.parse_known_args(raw)
        json_mode = bool(getattr(args, "json", False))
        _accept_extras(args, extras)
        if args.version:
            print(f"pyrefman {__version__}")
            return 0
        if args.command is None:
            raise CliError("usage", "a command is required")
        config = load_config(
            path_option=getattr(args, "config", None),
            no_config=bool(getattr(args, "no_config", False)),
        )
        library = _resolve_library(args, config)
        diagnostics = Diagnostics(json_mode=json_mode)
        manager = _open_manager(library, diagnostics, unique_keys=config.unique_keys)
        return _HANDLERS[args.command](args, manager, diagnostics)
    except CliError as error:
        Diagnostics(json_mode=json_mode).error(error)
        return error.exit_status
    except QuerySyntaxError as error:
        failure = CliError("usage", str(error))
        Diagnostics(json_mode=json_mode).error(failure)
        return failure.exit_status
    except ValueError as error:
        failure = CliError("failed", str(error))
        Diagnostics(json_mode=json_mode).error(failure)
        return failure.exit_status
    except KeyError as error:
        failure = CliError("not_found", str(error))
        Diagnostics(json_mode=json_mode).error(failure)
        return failure.exit_status
    except OSError as error:
        failure = CliError("failed", str(error))
        Diagnostics(json_mode=json_mode).error(failure)
        return failure.exit_status
    except NotImplementedError as error:
        failure = CliError("failed", str(error))
        Diagnostics(json_mode=json_mode).error(failure)
        return failure.exit_status
    except SystemExit as exit_request:
        code = exit_request.code
        return code if isinstance(code, int) else 1
