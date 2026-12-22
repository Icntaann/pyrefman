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

### `add [OPTIONS]`

Create a manual reference. The options map onto the facade's `add()`:

- `--title TEXT` sets the title.
- `--author "Family, Given"` adds one author; repeat it to build the list in order. A value
  without a comma is a family name only.
- `--year YYYY` sets `issued` to `{"date-parts": [[YYYY]]}` with an integer year.
- `--type TYPE` sets the CSL item type (default `article`).
- `--key KEY` sets the citation key; `--collection PATH` files the reference in one
  collection and is repeatable.
- `--origin NAME` sets the provenance origin (default `manual`).
- `--field NAME=VALUE` sets an arbitrary CSL field and is repeatable. The value is a string
  unless it begins with `{` or `[`, in which case it is parsed as JSON, so structured CSL
  values such as names and dates are reachable. Malformed JSON or a missing `=` exits 2
  with `usage`.
- `--identifier ID` resolves a DOI, ISBN or arXiv id through the facade's resolver stage
  and records the result. An unresolvable identifier exits 1 with `not_found` and the
  resolution reason on stderr. `--field DOI=…` only stores the field and never performs a
  lookup.

The resulting reference is printed in the same text block as `show`, or as one reference
object under `--json`.

```sh
pyrefman --library ~/library add --title "On Widgets" \
  --author "Smith, Jane" --year 2020 --type article-journal --key smith2020
pyrefman --library ~/library add --title "A Dataset" \
  --field 'author=[{"literal": "World Health Organization"}]' --field volume=12
```

### `import PATH` / `import --source NAME`

Import records either from a file (`import PATH`) or from a registered Source
(`import --source NAME`); a path and `--source` are mutually exclusive, and supplying
neither or both exits 2 with `usage`.

For a file import, `--fmt FORMAT` selects the importer by name instead of suffix and
signature detection, and `--enrich` / `--no-enrich` resolve or skip identifiers the
importer supplied. For a Source import, `--collections store|ignore` keeps or drops the
Source's collections (default `store`).

The result is an `ImportReport`. Plain text prints a concise summary naming the source
and counting `added`, `merged`, `skipped`, `files`, `file_records`, `warnings` and
`record_warnings` by key. Every report warning is written to stderr in the normal
diagnostic format and does not change the exit code on success. Unknown Source names and
other facade refusals exit 1 with `failed`.

### `export PATH --fmt FORMAT`

Export the library through the exporter registered under `FORMAT` (default `bibtex`).
Plain text prints the path written; `--json` writes that path as a JSON string. An unknown
format exits 2 with `usage` without writing a file.

### `cite KEY [--style STYLE]`

Render one reference as an inline citation. The default style is `author-year`; `numeric`
is also available. An unknown style exits 2 with `usage`, and a missing key exits 1 with
`not_found`. Plain text prints the citation; `--json` writes the citation string as JSON.

### `rename OLD NEW`

Give the reference known by `OLD` (a key or alias) the new key `NEW`; the old key stays an
alias, so `find` and `show` still resolve it. The renamed reference is reported in the same
text block as `show`, or as one reference object under `--json`. A missing key exits 1 with
`not_found`; a taken or malformed key exits 1 with `failed` and the reason on stderr.

### `merge KEEP OTHER --yes`

Fold the reference `OTHER` into `KEEP`. Without `--yes` nothing changes and the command
exits 2 with `usage`; with `--yes` the facade merges the records, moving the folded
record's attachments and aliases into the survivor, and prints the `MergeReport`.

Plain text prints `kept_id`, `folded_id`, every field decision with its `outcome`, `origin`,
`value` and `rejected` value, then `attachments_added`, `aliases_added` and
`aliases_dropped`; `--json` writes the same public fields with nested values intact. A
missing key exits 1 with `not_found`; merging a reference into itself exits 1 with `failed`
and the reason on stderr.

### `attach KEY FILE [--origin NAME]`

Copy `FILE` into the library and attach it to the reference `KEY`. `--origin` records how
the file arrived and defaults to `manual`. Plain text prints the attachment's `path`,
`sha256`, `added`, `origin` and `managed`; `--json` writes exactly those keys. A missing key
exits 1 with `not_found`; other facade or filesystem refusals, such as a missing source file
or a reserved destination name, exit 1 with `failed` and the reason on stderr.

### `organize [--apply]`

Move records and managed attachments onto the layout in force. Without `--apply` it is a
dry run: the plan is printed, no file moves, and the exit code is 0. With `--apply` the
planned moves and renames are carried out.

Plain text prints the `moved` count followed by the `moves` and `renames` lines (each
`old -> new`); `--json` writes the `OrganizeReport`'s public fields `moves` and `renames`,
with each entry's `old` and `new` paths as strings.

### `reconcile`

Compare records on disk with what the index last saw and report the findings without
repairing them: `missing`, `changed`, `adopted` and `orphaned`. Plain text prints a count
and one line per finding with its path and `reference_id`; `--json` writes those four
lists with each finding's `path` as a string and `reference_id` (or `null`). The exit code
is 0 even when there are findings.

### `check`

Report layout conformance and what answers a query. The report lists `misplaced` files
(with `reference_id`, `expected`, `actual` and `reason`), `unknown` files in a record's
directory, and the `search` status (`mode`, `current`, `problem`, or `null` when the store
cannot answer). Plain text prints the counts, paths and search status; `--json` writes the
public fields with paths as strings.

`check` exits 0 when the library is clean and 1 when there are layout findings
(`misplaced` or `unknown`), still writing the report to stdout. A stale search status alone
does not make the library unclean or change the exit code.

## Output

Without `--json`, output is deterministic plain text: no color, pager or table chrome.
With `--json`, the result alone is written to stdout:

- a reference has exactly `id`, `citation_key`, `type`, `fields`, `aliases`, `collections`
  and `attachments`;
- an attachment has exactly `path`, `sha256`, `added`, `origin` and `managed`;
- `find` writes an array of references; `show`, `add` and `rename` write one reference
  object; `attach` writes one attachment object;
- `import` writes the report's public fields as one object: `source`, `source_name`,
  `added`, `merged`, `skipped`, `files`, `warnings`, `file_records` and
  `record_warnings`, with nested values intact and paths as strings;
- `merge` writes the `MergeReport` fields `kept_id`, `folded_id`, `fields` (each with
  `name`, `outcome`, `origin`, `value` and `rejected`), `attachments_added`, `aliases_added`
  and `aliases_dropped`;
- `organize` writes `moves` and `renames`, each a list of `old` and `new` paths as strings;
- `reconcile` writes `missing`, `changed`, `adopted` and `orphaned`, each a list of
  findings with `path` and `reference_id`;
- `check` writes `misplaced` (each with `reference_id`, `expected`, `actual`, `reason`),
  `unknown` (paths as strings) and `search` (`mode`, `current`, `problem`) or `null`;
- `export` writes the written path as a JSON string; `cite` writes the citation string.

Warnings and errors always go to stderr. Without `--json` they are plain lines; with
`--json` they are JSON Lines:

```text
{"warning": "..."}
{"error": {"code": "library", "message": "..."}}
```

Warnings never change the exit code. Plugin problems raised when the library is opened are
routed to stderr in that format rather than left as Python warning noise.

## Exit codes and error codes

- `0` — success, including `find` with no matches and `reconcile` or dry-run `organize`
  with findings.
- `1` — a check finding or refusal: `not_found` (a requested key does not exist or an
  identifier did not resolve) or `failed` (a facade refusal, including an ambiguous `show`
  key, an invalid citation key, a missing attachment source or an unknown Source name), or
  `check` with layout findings.
- `2` — `usage`, including an unknown option or command, a query syntax error, an unknown
  citation style or export format, malformed `--field` JSON, missing or conflicting
  `import` arguments, and `merge` without `--yes`.
- `3` — `library`, when the library is missing, unset, not a directory or unusable.

`--version` needs no library and prints the version.

**Status: alpha.**
