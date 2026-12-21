# pyrefman-cli

Command-line frontend for [pyrefman](https://github.com/Icntaann/pyrefman). It is a
frontend distribution, not a plugin: it depends only on the public `pyrefman` package and
discovers installed plugins at runtime.

```sh
pip install pyrefman pyrefman-cli
```

Installing it puts the `pyrefman` command on your path; `python -m pyrefman_cli` is the
same entry point.

## Choosing the library

Every command except `--version` needs a library directory. Name it with `--library PATH`
or `PYREFMAN_LIBRARY`; there is no default and no configuration file. The directory must
already exist; a missing path, a file or an unset variable exits 3 with `library`, and the
command never creates a directory. An empty directory is a valid empty library.

The global options `--library` and `--json` are accepted before or after the subcommand:

```sh
pyrefman --library ~/library find author:smith
pyrefman find author:smith --library ~/library --json
PYREFMAN_LIBRARY=~/library pyrefman show smith2020
```

## Commands

### `find [QUERY]`

List every reference in the library, or the ones matching `QUERY`. The query language is
the facade's: `author:smith`, `year:>=2020`, bare terms, `and`, `or`, `not` and
parentheses. The order is the facade's order. Without a query every reference is listed;
no matches exits 0.

Plain output is one line per reference: citation key, type, short title and year:

```text
smith2020  article-journal  On Widgets  2020
```

### `show KEY`

Show the one reference whose citation key (or alias) is `KEY` exactly. Fields, collections
and attachments are printed. A missing key exits 1 with `not_found`; a key matching several
references exits 1 with `failed` and names the keys on stderr.

## Output

Without `--json`, output is deterministic plain text: no color, pager or table chrome.
With `--json`, the result alone is written to stdout:

- a reference has exactly `id`, `citation_key`, `type`, `fields`, `aliases`, `collections`
  and `attachments`;
- an attachment has exactly `path`, `sha256`, `added`, `origin` and `managed`;
- `find` writes an array of references; `show` writes one reference object.

Later commands write report objects as their public fields, with nested values intact and
paths as strings.

Warnings and errors always go to stderr. Without `--json` they are plain lines; with
`--json` they are JSON Lines:

```text
{"warning": "..."}
{"error": {"code": "library", "message": "..."}}
```

Warnings never change the exit code. Plugin problems raised when the library is opened are
routed to stderr in that format rather than left as Python warning noise.

## Exit codes and error codes

- `0` — success, including `find` with no matches.
- `1` — `not_found` (a requested key does not exist) or `failed` (a refusal, including an
  ambiguous `show` key).
- `2` — `usage`, including an unknown option or command and a query syntax error.
- `3` — `library`, when the library is missing, unset, not a directory or unusable.

`--version` needs no library and prints the version.

**Status: alpha.**
