# pyrefman-cli

Command-line frontend for [pyrefman](https://github.com/Icntaann/pyrefman). It is a
frontend distribution, not a plugin: it depends only on the public `pyrefman` package and
discovers installed plugins at runtime.

## Install and entry points

```sh
pip install pyrefman pyrefman-cli
```

Installing the package puts the `pyrefman` console script on your path, and
`python -m pyrefman_cli` is the same entry point:

```sh
pyrefman --version
python -m pyrefman_cli --version
```

`--version` needs no library; it prints `pyrefman <version>` and exits 0.

## Choosing the library

Every command except `--help` and `--version` needs a library directory. Name it with
`--library PATH`, the `PYREFMAN_LIBRARY` environment variable, or the `library` key in the
configuration file; when none of them names one, `~/Library` is used. The path must already
be a directory: an explicitly empty `--library` value, a missing path or a file exits 3
with the `library` error code, and the command never creates a directory. A missing or
empty `PYREFMAN_LIBRARY` is treated as unset and falls through to the configured
`library` (and then to `~/Library`). An empty directory is a valid empty library and stays
empty after a read.

`--library` wins over `PYREFMAN_LIBRARY`, which wins over the configured `library` and the
default `~/Library`. The global options `--config`, `--no-config`, `--library`, `--json` and
`--version` are accepted before or after the subcommand:

```sh
pyrefman --library ~/Library find author:smith
pyrefman find author:smith --library ~/Library --json
PYREFMAN_LIBRARY=~/Library pyrefman show smith2020
pyrefman --config ~/work/refman.toml find author:smith
```

## Configuration

The CLI reads one optional, read-only TOML configuration file. The default path is
`$XDG_CONFIG_HOME/pyrefman/config.toml` when `XDG_CONFIG_HOME` is set and non-empty,
otherwise `~/.config/pyrefman/config.toml`; a missing default file is not an error.
`--config PATH` overrides the default, `PYREFMAN_CONFIG` names a file when the flag is
absent, and `--no-config` ignores the default file and `PYREFMAN_CONFIG`. `--config` wins
over `PYREFMAN_CONFIG`, which wins over the default. An empty `PYREFMAN_CONFIG` is treated
as unset; an empty `--config ""` and combining `--no-config` with `--config` are usage
errors.

The file has two flat top-level keys, both optional:

```toml
library = "~/Library"
unique_keys = false
```

`library` is a non-empty string supplying the library directory; it defaults to `~/Library`
when the key is absent and is overridden by `--library` and `PYREFMAN_LIBRARY`. It follows
the same rules as the flag (`~` is expanded, a relative path is resolved against the
current directory, the path must already be a directory, and nothing is created).
`unique_keys` is a boolean passed to the façade and defaults to `true`; it decides whether
`add` and `update --refresh-key` suffix a colliding key. An empty file is
valid; a missing key keeps its default. Unknown keys,
wrong types and an unreadable or malformed file exit 2 with `usage`, naming the file and
the key or parse error. An explicitly named (`--config` or `PYREFMAN_CONFIG`) missing file
is also exit 2, and an empty `library` value is rejected the same way. Without `--json`
the error is a plain line on stderr; with `--json` it is the usual JSON Lines error object.

The configuration is read for every command that needs a library, even when `--library` or
`PYREFMAN_LIBRARY` supplies the path, so `unique_keys` is always honoured unless
`--no-config` is passed. `--version` and `--help` never read it. The file is never written,
and secrets do not belong in it. Changes to the file take effect on the next invocation;
there is no live reload.

## Origins and Sources

Two different things have similar names, and the CLI keeps them apart:

- **Origin** is the provenance label on a field or an attachment: which route brought the
  value or file (`manual`, `download`, `doi`, …). In the CLI it is the `--origin` option of
  `add` and `attach`, and the `origin` key in an attachment's JSON and in a merge field
  decision. In a stored record it is the `origin` key under `custom.refman`.
- **Source** is an external library pyrefman reads from, such as a Zotero library. In the
  CLI it is `import --source NAME`, naming a registered Source plugin (for example
  `zotero`). The same word names the `ImportReport.source` (the file path an import read,
  or `null` for a Source import) and `ImportReport.source_name` (the Source that was read)
  in JSON.
- The CSL field **`source`** is an ordinary bibliographic field (publisher or archive
  provenance) and is set with `--field source=VALUE`. It has nothing to do with either
  option above.

So `add --origin doi` records how the metadata arrived, `attach --origin download` records
how a file arrived, and `import --source zotero` reads a different library.

## Commands

### `find [QUERY]`

List every reference in the library, or the ones matching `QUERY`. The query language is
the facade's: `author:smith`, `year:>=2020`, bare terms, `and`, `or`, `not` and
parentheses. The order is the facade's order. Without a query every reference is listed;
no matches exits 0 and prints nothing.

Plain output is one line per reference: citation key, type, short title and year, separated
by two spaces. The title is whitespace-collapsed and cut to 60 characters with `...`:

```text
smith2020  article-journal  On Widgets  2020
```

### `show KEY`

Show the one reference whose citation key (or alias) is `KEY` exactly. Plain output prints
`key`, `type`, one `  name: value` line per field (structured values as deterministic
JSON), `collections:` (`none` or comma-separated), and then either `attachments: none` or
an `attachments:` block with each attachment's `path`, `sha256`, `added`, `origin` and
`managed`:

```text
key: smith2020
type: article-journal
fields:
  author: [{"family": "Smith", "given": "Jane"}]
  issued: {"date-parts": [[2020]]}
  title: On Widgets
collections: Reading list
attachments:
  - path: 2020-smith2020/widgets.pdf
    sha256: ...
    added: 2026-12-22T...
    origin: download
    managed: true
```

A missing key exits 1 with `not_found`; a key matching several references exits 1 with
`failed` and names the keys on stderr.

### `add [OPTIONS]`

Create a manual reference. The options map onto the facade's `add()`:

- `--title TEXT` sets the title.
- `--author "Family, Given"` adds one author; repeat it to build the list in order. A value
  without a comma is a family name only.
- `--year YYYY` sets `issued` to `{"date-parts": [[YYYY]]}` with an integer year.
- `--type TYPE` sets the CSL item type (default `article`).
- `--key KEY` sets the citation key.
- `--collection PATH` files the reference in one collection and is repeatable.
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
pyrefman --library ~/Library add --title "On Widgets" \
  --author "Smith, Jane" --year 2020 --type article-journal --key smith2020
pyrefman --library ~/Library add --title "A Dataset" \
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
(the file path, the Source name, or `(none)`) and counting `added`, `merged`, `skipped`,
`files`, `file_records` and `warnings`, followed by `record_warnings: none` or a
`record_warnings:` header with one `  KEY: COUNT` line per record. Every report warning is
written to stderr in the normal diagnostic format and does not change the exit code on
success. Unknown Source names and other facade refusals exit 1 with `failed`.

### `export PATH --fmt FORMAT`

Export the library through the exporter registered under `FORMAT` (default `bibtex`).
Plain text prints the path written; `--json` writes that path as a JSON string. An unknown
format exits 2 with `usage` without writing a file.

### `cite KEY [--style STYLE]`

Render one reference as an inline citation. The `--style` option defaults to
`author-year`; `numeric` is also available. An unknown style exits 2 with `usage`, and a missing key exits 1 with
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

Plain text prints `kept_id`, `folded_id`, every field decision with its `name`, `outcome`,
`origin`, `value` and `rejected` value, then `attachments_added`, `aliases_added` and
`aliases_dropped`; `--json` writes the same public fields with nested values intact. A
missing key exits 1 with `not_found`; merging a reference into itself exits 1 with `failed`
and the reason on stderr.

### `attach KEY FILE [--origin NAME]`

Copy `FILE` into the library and attach it to the reference `KEY`. `--origin` records how
the file arrived and defaults to `manual`. Plain text prints the attachment's `path`,
`sha256`, `added`, `origin` and `managed`; `--json` writes exactly those keys. A missing key
exits 1 with `not_found`; other facade or filesystem refusals, such as a missing source file
or a reserved destination name, exit 1 with `failed` and the reason on stderr.

### `organize [KEY] [--apply]`

Move records and managed attachments onto the layout in force. Without `KEY` the whole
library is planned and repaired. With `KEY`, a citation key or alias, only that reference
and its managed attachments are planned and repaired; a missing key exits 1 with
`not_found`, and a store without paths exits 1 with `failed`. Without `--apply` it is a
dry run: the plan is printed, no file moves, and the exit code is 0. With `--apply` the
planned moves and renames are carried out. The dry run is the default so a typo costs
nothing.

Plain text prints the `moved` count followed by the `moves` and `renames` sections, each a
`  old -> new` line or `  (none)`; `--json` writes `moved` (the count of moved records,
not counting renames), `moves` and `renames`, each list entry holding `old` and `new`
paths as strings. Both formats are the same with or without `KEY`.

### `update KEY [OPTIONS]`

Change the fields, type or citation key of the reference known by `KEY` (a citation key or
alias). Only supplied options change anything: omitted fields keep their values and
provenance, and `--type` has no default and changes the type only when supplied. The options
map onto the facade's `update()`:

- `--title TEXT` sets the title.
- `--author "Family, Given"` sets the author list; repeat it to build the list in order. A
  value without a comma is a family name only.
- `--year YYYY` sets `issued` to `{"date-parts": [[YYYY]]}` with an integer year.
- `--type TYPE` sets the CSL item type.
- `--field NAME=VALUE` patches an arbitrary CSL field and is repeatable. The value is a
  string unless it begins with `{` or `[`, in which case it is parsed as JSON. Malformed
  JSON or a missing `=` exits 2 with `usage`.
- `--clear-field NAME` removes a CSL field and its provenance and is repeatable; any CSL
  field name such as `issued` or `author` is accepted.
- `--new-key NEW` sets an explicit citation key. It follows the `rename` rules: the key is
  validated, a key or alias held by another reference is refused, an alias is promoted when
  named, and the previous key stays as an alias.
- `--refresh-key` derives the key from the updated reference through the active key pattern,
  excluding the reference's own key and aliases from the taken set. A collision is suffixed
  when `unique_keys` is true and kept when it is false.
- `--origin NAME` sets the provenance origin recorded for changed fields (default
  `manual`).

Repeated `--field` entries for the same name use the last value, and the sugar flags
`--title`, `--author` and `--year` override a `--field` for the same field. Setting and
clearing the same field in one invocation, combining `--new-key` and `--refresh-key`, or
giving no field, type, clear or key change exits 2 with `usage`. Protected model-owned names
are not validated by the CLI: the facade refuses them and the command exits 1 with `failed`
and the facade reason. A missing key exits 1 with `not_found`; a malformed or taken key and
other facade refusals exit 1 with `failed`. `--identifier` is not part of `update`;
`--field DOI=…` stores a raw identifier value without a lookup.

Plain text prints the updated reference in the `show` format, followed by the `organize`
report format for the actual moves and renames (`moved`, `moves` and `renames`, with
`  (none)` for empty lists), including Record moves and managed Attachment renames caused by
a key, type, field or Pattern change. `--json` writes one document with `reference` (the
reference shape above), `moves` and `renames` (lists of `old` and `new` path strings).

```sh
pyrefman --library ~/Library update smith2020 --title "On Widgets, revised" \
  --author "Smith, Jane" --year 2020
pyrefman --library ~/Library update smith2020 --clear-field note --origin xmp
pyrefman --library ~/Library update smith2020 --new-key smith-widgets-2020
pyrefman --library ~/Library update smith2020 --year 2021 --refresh-key
```

### `reconcile`

Compare records on disk with what the index last saw and report the findings without
repairing them: `missing`, `changed`, `adopted` and `orphaned`. Plain text prints a count
and one `  path (reference_id: id)` line per finding (or `  (none)`); `--json` writes those
four lists with each finding's `path` as a string and `reference_id` (or `null`). The exit
code is 0 even when there are findings.

### `check`

Report layout conformance and what answers a query. The report lists `misplaced` files
(with `reference_id`, `expected`, `actual` and `reason`), `unknown` files in a record's
directory, and the `search` status (`mode`, `current`, `problem`, or `null` when the store
cannot answer). Plain text prints the counts, paths and search status; `--json` writes the
public fields with paths as strings.

`check` exits 0 when the library is clean and 1 when there are layout findings
(`misplaced` or `unknown`), still writing the report to stdout. A stale search status alone
does not make the library unclean or change the exit code.

### `plugins`

List every plugin group, the names installed in it, and the plugin load warnings. All seven
groups are always shown, in this order, even when a group is empty:

`importers`, `sources`, `exporters`, `resolvers`, `layouts`, `repositories`, `identifiers`.

Plain text prints one `group: name, name` line per group with names sorted, an empty group as
`group: (none)`, then `warnings: none` or a `warnings:` header with one indented line per
warning. For example, with all the in-tree plugins installed:

```text
importers: bibframe, bibtex, cff, csl-json, csl-yaml, endnote, hayagriva, isi, marc, medline, mods, ovid, pdf, refer, refworks, ris, zotero-rdf
sources: zotero
exporters: bibframe, bibtex, cff, csl-json, csl-yaml, csv, endnote, hayagriva, mods, ris, tei, zotero-rdf
resolvers: arxiv, crossref, dblp, doi, googlebooks, openlibrary, pubmed, wikipedia
layouts: (none)
repositories: (none)
identifiers: arxiv, dblp, doi, isbn, pmid
warnings: none
```

With `--json` the document has exactly `plugins` (an object with all seven group keys, each
a sorted array of names, empty when the group is empty) and `warnings` (an array of
strings). The same installation prints:

```json
{
  "plugins": {
    "importers": [
      "bibframe",
      "bibtex",
      "cff",
      "csl-json",
      "csl-yaml",
      "endnote",
      "hayagriva",
      "isi",
      "marc",
      "medline",
      "mods",
      "ovid",
      "pdf",
      "refer",
      "refworks",
      "ris",
      "zotero-rdf"
    ],
    "sources": [
      "zotero"
    ],
    "exporters": [
      "bibframe",
      "bibtex",
      "cff",
      "csl-json",
      "csl-yaml",
      "csv",
      "endnote",
      "hayagriva",
      "mods",
      "ris",
      "tei",
      "zotero-rdf"
    ],
    "resolvers": [
      "arxiv",
      "crossref",
      "dblp",
      "doi",
      "googlebooks",
      "openlibrary",
      "pubmed",
      "wikipedia"
    ],
    "layouts": [],
    "repositories": [],
    "identifiers": [
      "arxiv",
      "dblp",
      "doi",
      "isbn",
      "pmid"
    ]
  },
  "warnings": []
}
```

The built-in default layout and directory repository are wired by the core directly, not
registered as entry-point plugins, so `layouts` and `repositories` are `(none)` and `[]`
unless an installed plugin registers one.

Load warnings also go to stderr in the diagnostic format, on both text and `--json` runs,
and never change the exit code: the command still exits 0. A missing library exits 3 with
`library`. Under `--json`, stdout is one JSON document with no diagnostic lines mixed in.

## Output

Without `--json`, output is deterministic plain text: no color, no pager, no table chrome,
and nothing is interactive. With `--json`, the result alone is written to stdout as one
JSON document:

- a reference has exactly `id`, `citation_key`, `type`, `fields`, `aliases`, `collections`
  and `attachments`;
- an attachment has exactly `path`, `sha256`, `added`, `origin` and `managed`;
- `find` writes an array of references; `show`, `add` and `rename` write one reference
  object; `attach` writes one attachment object;
- `import` writes the `ImportReport` public fields as one object: `source`, `source_name`,
  `added`, `merged`, `skipped`, `files`, `warnings`, `file_records` and
  `record_warnings`, with nested values intact and paths as strings;
- `merge` writes the `MergeReport` public fields `kept_id`, `folded_id`, `fields` (each with
  `name`, `outcome`, `origin`, `value` and `rejected`), `attachments_added`, `aliases_added`
  and `aliases_dropped`;
- `organize` writes `moved`, plus `moves` and `renames`, each a list of `old` and `new`
  paths as strings, for the whole library or for the selected key;
- `update` writes one object with `reference`, `moves` and `renames`, the reference in the
  shape above and each path list holding `old` and `new` strings;
- `reconcile` writes `missing`, `changed`, `adopted` and `orphaned`, each a list of
  findings with `path` and `reference_id`;
- `check` writes `misplaced` (each with `reference_id`, `expected`, `actual`, `reason`),
  `unknown` (paths as strings) and `search` (`mode`, `current`, `problem`) or `null`;
- `plugins` writes exactly `plugins` (all seven group keys) and `warnings`;
- `export` writes the written path as a JSON string; `cite` writes the citation string as a
  JSON string.

Reports are written as their public dataclass fields with nested values intact: nested
dataclasses become objects, paths become strings, dates become ISO 8601 text and lists keep
their order.

Warnings and errors always go to stderr. Without `--json` they are plain lines:

```text
warning: ...
error: ...
```

With `--json` they are JSON Lines, one JSON object per line:

```text
{"warning": "..."}
{"error": {"code": "library", "message": "..."}}
```

Warnings never change the exit code. Plugin problems raised when the library is opened are
routed to stderr in that format rather than left as Python warning noise.

## Exit codes and error codes

- `0`: success, including `find` with no matches, `reconcile` or dry-run `organize` with
  findings, and `plugins` with warnings.
- `1`: a check finding or refusal: `not_found` (a requested key does not exist, including
  `organize KEY` and `update KEY`, or an identifier did not resolve) or `failed` (a facade
  refusal, including an ambiguous `show` key, an invalid citation key, a taken key in
  `update --new-key`, a missing attachment source, an `organize` on a store without paths, a
  protected model-owned name or a taken identifier in `update` or an unknown Source name), or
  `check` with layout findings.
- `2`: `usage`, including an unknown option or command, a query syntax error, an unknown
  citation style or export format, malformed `--field` JSON or a missing `=`, an `update`
  that sets and clears the same field, names no change or combines `--new-key` and
  `--refresh-key`, missing or conflicting `import` arguments, and `merge` without `--yes`.
- `3`: `library`, when the library is missing, unset, explicitly empty, not a directory or
  unusable.

The error codes are `usage`, `not_found`, `failed` and `library`. A failure other than
`check` with layout findings writes nothing to stdout; `check` still writes its report
before exiting 1.

## Implementation boundary

The CLI source (`src/pyrefman_cli`) builds only on public `pyrefman` names
(`ReferenceManager`, `Reference`, `Attachment`, `Query`, `QuerySyntaxError` and the public
registry and report types reached through the facade) and the Python standard library. It
never imports `pyrefman.core`, `pyrefman.adapters`, `pyrefman.plugins`, `pyrefman.ports`
or `pyrefman.use_cases`; a contract test parses the CLI source tree and fails on any such
import. That boundary applies to CLI source, not to the CLI test suite: the tests may
import core and plugin modules to construct offline stubs and assert stored state and
plugin registry behaviour. Plugins are discovered at runtime through the facade's
registry, not imported by the CLI.

**Status: alpha.**
