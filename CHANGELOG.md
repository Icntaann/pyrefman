# Changelog

All notable changes to `pyrefman` and its plugins. The core and the plugins version
separately, so one entry per package.

## pyrefman 0.1.0a11 (unreleased)

**Added**

- `ReferenceManager.update()` changes fields and the CSL type of an existing Reference
  in one save. `fields` is a patch: a missing name is untouched, `None` removes the field
  and its Provenance, a changed value records the requested `origin` and the current
  timestamp, equal values keep their Provenance, and a `type` change records no field
  Provenance. Model-owned names in `fields` (including `type`) and duplicate changed
  identifiers or normalised titles raise `ValueError` and leave the Library unchanged;
  a missing selector raises `KeyError`, and an unchanged call writes nothing. Every save
  recomputes the Layout target and moves the Record and managed Attachments, applying the
  current Attachment Pattern even when the directory stays the same and resolving name
  collisions with a suffix instead of overwriting another file, while unmanaged
  Attachments stay put. `UpdateReport` carries the saved `reference`, record `moves` and
  managed Attachment `renames` with actual old and new paths; pathless stores return empty
  lists. Identifier and normalised-title lookup data is refreshed after the save when
  either changed, without scanning the whole Library, and `update()` does not call
  `reconcile()`, `check()` or `organize()`. `update()` also
  takes an explicit `new_key`, following `rename()` rules (validation, refusal of a key
  or alias held by another Reference, alias promotion and keeping the previous key as
  an alias), or `refresh_key=True`, which derives the key from the updated Reference
  through the active `key_pattern`, excludes the Reference's own key and aliases, and
  suffixes a collision through the same uniqueness helper as `add()` while recording
  `(requested, used)` in `last_collision`. `unique_keys=False` keeps the validated
  derived key. `new_key` and `refresh_key=True` are mutually exclusive and raise
  `ValueError`; `last_collision` resets to `None` at the start of every update (and is set
  only after a successful key refresh changes the key, not when the suffix matches the
  Reference's own current key), and `rename()` shares the same key-changing logic and
  returns the saved Reference.
- `organize()` accepts an optional keyword selector `key`. Without it the whole Library is
  planned and repaired as before; a current citation key or Alias selects one Record, and
  only that Record and its managed Attachments are planned and repaired. A missing selector
  raises `KeyError`, while a store without the `Organizer` capability raises
  `NotImplementedError` before the selector is resolved. The selector accepts only a key or
  Alias, not a query. The report is the same `OrganizeReport`, targeted dry run changes
  nothing, targeted apply moves only the selected Record, repeated calls are idempotent, an
  already conforming Record returns an empty report, and unmanaged Attachments stay where
  they are; a targeted run does not scan the rest of the Library.
- `Pattern` is the public type alias `str | Callable[..., str]` in `pyrefman.core.patterns`,
  beside `render()` and `PatternError`, and names the pattern parameter of the default layout
  and its attachment rule.
- `ReferenceManager` expands a leading `~` in its root, so `ReferenceManager("~/Library")`
  names the home library instead of a directory called `~`.
- `check()` learns what answers a query through a port of its own:
  `SearchStatusProvider`, whose `search_status()` reports the mode, whether the text is
  current and what is wrong when it is not. The directory store and the SQLite store
  implement it; a store that keeps no derived text implements nothing and reports no
  status, and the core asks with `isinstance` instead of guessing from an attribute.
- `find` takes a query value as well as text. `Query.term("muller")`, `Query.match_all()`
  and `Query.from_text("…")` build the closed set of immutable nodes ADR-0019 describes;
  `MatchAll()` matches every record, so `find("")` needs no special case. `Query`, `Term`
  and `MatchAll` are exported from the package.
- A bare word is a `Term` and reaches every field the register names. `find("muller")` and
  `find("MÜLLER")` both find a record titled `Müller`; a name matches by family, given,
  literal and the joined form, and an identifier by scheme and value.
- `find` reads `field:value`: the field name resolves case-insensitively through a register
  that records what kind of value the field holds, which operators it admits and which
  aliases name it. `Field`, `FieldSpec`, `FIELDS` and `field_spec` expose the node and the
  table; `Query.field("author", "smith")` builds one without text, and
  `Query.collection("Konferenzen")` names a collection path nobody has to quote. A date
  compares at the granularity the value names, so `year:2020` matches `2020-03-04` and
  `year:<=1999` includes `1999-12-31`; a number compares numerically before it falls back to
  text; a name matches family, given, literal and the joined form; a page stays a whole
  label; and a collection matches its tree and not a longer name.
- The register holds CSL 1.0.2's whole variable set beside the model's `key`, `collection`,
  `type` and `attachment`, with `by`, `year`, `journal` and `citation-key` as aliases. Its
  rows and their kinds are a frozen contract, so a changed meaning fails a test.
- A query has a text form that reads back to the value it stands for. `parse` (and
  `Query.from_text`) read the seven operators after a field's colon, a `"…"` value that
  holds spaces and keeps `\"` and `\\`, and a field name that resolves case-insensitively
  through an alias, so `by:smith` prints as `author:smith`. Adjacent words are conjoined and
  an explicit `and` says the same, so `Nature: a review` searches for its three words rather
  than raising; `And` is the node that holds them, and `str` joins its children with one
  space. `str(parse(text))` is the canonical text and `parse(str(query))` the value it came
  from; a value is written bare where it reads back unchanged and quoted where it would not.
  Text that cannot be a query (a quote or a parenthesis left open, `and` with a query on
  one side, `author:` with nothing after it, an operator a field does not admit) raises
  `QuerySyntaxError`, a `ValueError` that names the part that was wrong.
- A query is an algebra. `or` disjoins and binds looser than `and`, `not` and a leading `-`
  negate the primary they stand in front of, and parentheses group, so
  `(author:smith or author:jones) and year:>=2010` means what its parentheses say. Negation
  has exactly one spelling in the value: `not author:smith` and `-author:smith` build the
  same `Not`, and `~` is the complement a program applies. `Or` and `Not` are the two new
  nodes and join `And` as exported values; `&`, `|` and `~` build every one of them without
  text, and each combinator leaves the node canonical: a nested conjunction or disjunction
  is flattened, a child that appears twice is kept once, the children are ordered by their
  printed form so `a and b` is `b and a`, a connective left with one child stands for that
  child, and two negations cancel. A conjunction, a disjunction or a negation that would
  swallow the query matching everything is refused rather than kept as a value that means
  nothing.
- `pyrefman.core.query` holds the one fold, and `FOLD_VERSION` names the rule. It drops
  case, accents and typographic variants but keeps the script, so `か` and `が` stay apart
  (ADR-0021). `search_text` builds the folded text a record contributes, `matches` and
  `rank` answer a query over it, and `matching` returns the matches most specific first, so
  a Searcher added later can only narrow the candidates (ADR-0020).
- A library on the SQLite store narrows `find` from folded search text kept beside each
  record, and the core still decides: `Searcher` is the port, `ReferenceManager` takes one
  and defaults to the scan, and `SqliteRepository.searcher()` answers the same queries as a
  scan in the same order (ADR-0020). The store carries the fold version beside the text,
  rebuilds a row written under another fold on open, and repairs a table from an older
  schema instead of failing. `check()` reports a `SearchStatus`: what answers a query (the
  scan or the stored text) and whether what it reads is current.
- The SQLite store projects that folded text into an FTS5 trigram index, kept current by
  triggers on insert, update and delete, so a field query over ten thousand records answers
  in milliseconds while the text is compared for the fallback; the index still only
  narrows and the core decides (ADR-0020). It is rebuilt from the stored text when the
  fold or the structure changed or its rows no longer match the record table, `check()`
  reports mode `trigram`, and a SQLite without FTS5 answers every query by comparing the
  same text while `check()` names the unavailable index. `SqliteRepository(...,
  trigram=False)` forces that fallback, so the differential test can put it in front of
  every query.

**Changed**

- The key setting is `key_pattern` (a format string or a callable, default
  `"{family}{year}"`), replacing `key_fn`; `default_key` and `KeyFn` are removed from the
  public API without aliases, `default_key` is gone from `pyrefman.core.keys` and
  `family_name` remains there. A key format string reads the shared raw fields `id`, `given`,
  `family`, `year` and `type` but not `key`, renders missing values empty, and normalizes
  the result to lowercase ASCII key characters (`a-z0-9._:-`), becoming `anon` when empty
  and validated with the key rules. A callable keeps the signature `(reference, taken)`,
  returns the finished key and is validated without a second normalization. Explicit keys
  in `add()` and `rename()` remain overrides. A record with a year but no author now derives
  the year under the default pattern (`anon2020` becomes `2020`), while a record with
  neither still derives `anon`. This is a breaking change to the public API and to keys
  derived for records without an author.
- The default record directory is `{id}_{given}_{family}_{year}` instead of `{id}`: the
  identity without dashes keeps it unique, and the first author's given and family name and
  the year make it readable. `DefaultLayout.fields_for()` now exposes `given` and `family`.
  A layout change or an external move still needs `organize()`.
- Directory and attachment patterns follow one Pattern rule (ADR-0005): format strings
  render the shared raw fields (`id`, `given`, `family`, `year`, `key`, `type`; attachments
  also `original` and `ext`) and the destination normalizes the result. Missing values are
  empty and an unknown field raises `PatternError` naming the available fields.
  `DefaultLayout.fields_for()` now returns raw names instead of sanitized ones. A directory
  format string splits on `/`, keeps nested segments, keeps dots inside a segment and trims
  leading and trailing dots, hyphens and underscores before dropping empty or dot-only
  segments, so `Müller` stays readable and spaces become underscores. An attachment format
  string yields one safe file name with inner dots and its extension kept and edge dots
  trimmed, so `my paper.pdf` becomes `my_paper.pdf`; attachment names are never nested.
  Layout and attachment callables receive the raw fields as keywords and their results are
  checked at the boundary without being normalized again: a directory callable must stay
  relative inside the library root, and an attachment callable must return one file name
  inside the record directory. Existing libraries whose attachment names, or whose callable
  layout or attachment names, no longer match the normalized pattern are reported by
  `check()` and repaired by `organize()`.
- The label on provenance and on an attachment is `origin`, not `source` (ADR-0023).
  `FieldPayload.origin` and `field_origins`, `Reference.create(..., origin=...,
  field_origins=...)`, `ReferenceManager.add(..., origin=...)`, `attach(..., origin=...)`,
  `Records.add`, `Attachments.attach`/`attach_bytes`/`link`, `Attachment.origin` and
  `FieldDecision.origin` carry the new name, and `custom.refman` stores `origin` for every
  provenance entry and attachment. This is a breaking change to the public API and to the
  record. Records written with the old `source` key still load: a legacy `source` is read
  when `origin` is absent and normalized to `origin`, which the next save writes. A
  top-level CSL field `source`, `ImportReport.source` and `source_name`,
  `import_source(source=...)`, the `Source` port and the CSL register entry for `source`
  are unchanged, because they never meant this label.
- The SQLite searcher is the store's own again. It is constructed with the connection and
  whether the trigram index answers, and narrows from `bib_references` and the projection
  itself instead of forwarding to the repository. Which comparisons the stored text can
  answer is the register's decision, through `pyrefman.core.fields.narrowing_needle`: every
  kind of field is declared narrowable (`NARROWABLE_KINDS`) or impossible for the text to
  answer (`UNNARROWABLE_KINDS`), so a kind added later cannot silently fall out of
  narrowing.
- `pyrefman.core.query` is split by reason to change, and three of its neighbours are new:
  `pyrefman.core.fold` holds the one fold and `FOLD_VERSION`, `pyrefman.core.fields` the
  register, the field comparisons, `search_text` and the folded needle a comparison can be
  narrowed with, and `pyrefman.core.ranking` `matches`, `rank` and `matching`. The algebra
  and its text form stay in `pyrefman.core.query`. An import of `fold`, `FOLD_VERSION`,
  `FIELDS`, `FieldSpec`, `field_spec`, `search_text`, `matches`, `rank` or `matching` from
  `pyrefman.core.query` moves with them; nothing else changes.
- The query nodes are value objects a caller constructs by keyword: `Term`, `FieldQuery`,
  `And`, `Or`, `Not`, `MatchAll`, `FieldSpec` and `SearchStatus` are all `kw_only`, so a
  field added to one of them later cannot silently rebind an earlier argument.
  `FieldQuery` is the node `Field` used to be (the glossary keeps *Field* for a value a
  Reference carries and *Field query* for the question), and stays reachable through
  `Query.field(...)`. That constructor now takes the parts in the order the text form
  writes them, `Query.field(name, operator, value)`, so `author:==smith` is
  `Query.field("author", "==", "smith")` written down.
- A Source returns its reading instead of yielding records: `Source.read()` returns a
  `SourceReading` carrying `records` and `warnings`, and the core takes that value whole
  before it writes anything, so a Source that raises still costs the import and leaves no
  record and no attachment behind (ADR-0016). The core materialises the records itself, so
  a plugin that hands back a generator raises before the first record is accepted rather
  than halfway through an import.
- Warnings have two levels. What a Source could not read about one record travels on
  `SourceRecord.warnings`; what belongs to no record (an item in the trash, a library name
  with no CSL counterpart, the closing count) stays on `SourceReading.warnings`.
- `ImportReport.record_warnings` indexes the report's warnings by the citation key they are
  about, so a caller can file them without reading the flat list; the same sentences are in
  `warnings`, which stays complete and ordered. A record warning is prefixed with the key
  the record was accepted under, after any collision rename, and `import_from` prefixes an
  importer's entry warnings the same way so both channels read alike. A core-generated line
  about a record (a file that could not be placed, a dropped `collections="ignore"`
  membership, a key that had to be generated) is indexed there too. A warning about an
  identifier keeps its identifier prefix and stays in `warnings` alone.
- `Reference.matches` is gone: a reference is a value, and whether it matches is the core's
  decision.
- `find` takes no `collection` keyword any more: a collection is a field like any other, so
  `find("collection:Konferenzen")` names one, and it still matches `Konferenzen/2024` but
  not `Konferenzen2`.
- Search results come back most specific first: an exact hit on a key, an alias or an
  identifier leads, then a title hit, then a name, then other text, equality before prefix
  before containment, and the citation key (then the record's identity when two records
  share a key) ends the tuple, so the order is total. Only an equality counts as identity:
  a key or an identifier that merely contains the word is other text, so a title that
  equals the word still leads. The order depends on the records and the query alone: two
  calls agree, a reopened library agrees, and `find("")` now comes back in citation-key
  order rather than the order the records were added in. A disjunction is as close as its
  closest matching branch and a negation adds nothing to the rank, so a record is placed by
  what it was found by.
- A query and the stored text are compared folded, so `10.1000/XYZ` finds `10.1000/xyz`,
  `jane` finds the given name it belongs to, and identifiers are reachable by a bare word
  where before only the title, the keys and the family names were.
- A bare word reaches what makes a reference recognisable and nothing else: the title, every
  key and alias, every name spelling and the identifiers. An abstract, a publisher, a note,
  a filed collection or a type is answered only when the query names the field, as the
  glossary's *Term* says; the search text an index narrows with still carries every field.
- A regular expression a query cannot compile is refused when the query is built, as
  `QuerySyntaxError`, rather than when a record happens to be compared: `find("title:~[")`
  raises on an empty library too.

## pyrefman-cli 0.1.0a1 (unreleased)

**Added**

- The command-line frontend `pyrefman-cli` lives under `frontends/pyrefman-cli/` as its
  own distribution built only on the public `pyrefman` package. It installs the `pyrefman`
  console script and answers `python -m pyrefman_cli`; `--version` needs no library.
- `find [QUERY]` lists every reference in the façade's order or filters with the query
  language, exiting 0 when nothing matches. `show KEY` queries the key field exactly,
  exiting 1 with `not_found` when missing and `failed` listing the keys when ambiguous.
- `--library PATH` or `PYREFMAN_LIBRARY` names an existing library directory; when none
  names one, `~/Library` is used. An empty directory is valid, and a missing, explicitly
  empty (`--library ""`) or unusable path exits 3 with `library` without creating a
  directory; an empty `PYREFMAN_LIBRARY` is treated as unset and falls through to the
  configured library (and then to `~/Library`). `--library` and `--json` work before or
  after the subcommand.
- The CLI reads one optional, read-only TOML configuration file: `--config PATH` beats
  `PYREFMAN_CONFIG`, which beats `$XDG_CONFIG_HOME/pyrefman/config.toml` when
  `XDG_CONFIG_HOME` is set and non-empty or `~/.config/pyrefman/config.toml` otherwise,
  when that file exists; `--no-config` ignores all of them, combining `--no-config` with
  `--config` is a usage error, and an empty `--config ""` is a usage error. Its flat
  optional keys are `library` (a non-empty string, overridden by
  `--library`/`PYREFMAN_LIBRARY`, validated like the flag, and defaulting to `~/Library`)
  and `unique_keys` (`true` by default). Missing keys keep defaults; unknown keys, wrong
  types, an empty `library` and unreadable or malformed files exit 2 `usage`, while a
  missing default file is fine.
  The file is read for every library command even when the path comes from flag or
  environment; `--version`/`--help` never read it.
- Plain text is deterministic without color, pager or table chrome; `--json` writes only
  the result on stdout, with references as `id`, `citation_key`, `type`, `fields`,
  `aliases`, `collections`, `attachments` and attachments as `path`, `sha256`, `added`,
  `origin`, `managed`. Warnings and errors go to stderr as plain text or JSON Lines, with
  `usage` (2), `not_found`/`failed` (1) and `library` (3) codes; plugin construction
  warnings are routed there and never change the exit code.
- `frontends/` is wired into `scripts/dev-setup.sh`, `scripts/check.sh`, mypy, the docs
  build and the pre-commit allow list; the guide ships as `docs/cli.md` and the core
  packaging contract discovers every `frontends/pyrefman-*` distribution.
- `add` creates a manual reference from `--title`, repeatable `--author "Family, Given"`
  (family-only without a comma), `--year YYYY`, repeatable `--field NAME=VALUE` (strings
  unless a value starts with `{` or `[`, then JSON; malformed input is a usage error),
  repeatable `--collection`, `--type`, `--key`, `--origin` (default `manual`) and
  `--identifier` (resolved through the facade; unresolved exits 1 `not_found` with
  `last_resolution`'s reason on stderr, while `--field DOI=…` stores the field without a
  lookup). The resulting reference is reported like `show`.
- `update KEY` patches an existing reference through the field update API: `--title`,
  repeatable `--author "Family, Given"`, `--year YYYY`, `--type` (no default, changes the
  type only when supplied), repeatable `--field NAME=VALUE` (strings unless a value starts
  with `{` or `[`, then JSON; malformed input is a usage error), repeatable
  `--clear-field NAME`, `--new-key NEW`, `--refresh-key` and `--origin` (default `manual`).
  Omitted fields stay untouched, repeated `--field` entries use the last value, sugar flags
  override `--field` for the same field, and setting and clearing the same field, giving no
  change or combining `--new-key` and `--refresh-key` exits 2 `usage`. `--new-key` follows
  the facade's rename rules (validation, refusal of a taken key or alias, alias promotion
  and keeping the old key as an alias), while `--refresh-key` derives the key through the
  active key pattern and the configured `unique_keys` collision policy. Protected
  model-owned names are refused by the facade; malformed or taken keys and other refusals
  map to `failed` (exit 1), missing keys map to `not_found`. Plain text prints the updated
  reference like `show` followed by the `organize` report format, and `--json` writes one
  document with `reference`, `moves` and `renames`, reporting the actual Record moves and
  managed Attachment renames caused by a field, type, key or Pattern change.
- `import PATH` takes `--fmt` and `--enrich`/`--no-enrich`; `import --source NAME` takes
  `--collections store|ignore`. A path and `--source` are mutually exclusive and either
  being absent or both supplied is a usage error. Import reports render concisely in text
  and as their public `ImportReport` fields in JSON (`source`, `source_name`, `added`,
  `merged`, `skipped`, `files`, `warnings`, `file_records`, `record_warnings`), with every
  warning on stderr and warnings never changing a success exit code.
- `export PATH --fmt` writes through the selected exporter plugin and prints the path
  (a JSON string under `--json`); an unknown format exits 2 `usage`. `cite KEY --style`
  renders `author-year` by default or `numeric`, prints the citation (a JSON string under
  `--json`), exits 2 `usage` for an unknown style and 1 `not_found` for a missing key.
- `rename OLD NEW` renames through the facade and reports the reference like `show`, with
  the old key kept as an alias; `merge KEEP OTHER` requires `--yes` (without it nothing
  changes and it exits 2 `usage`) and renders the `MergeReport` public fields including
  each `FieldDecision`'s `origin`, `value` and `rejected`; `attach KEY FILE` takes
  `--origin` (default `manual`) and reports the exact attachment object. Missing keys in
  mutations map to `not_found`; other facade or filesystem refusals map to `failed` with
  the reason on stderr.
- `organize [KEY]` plans by default (`dry_run=True`, exit 0, no file moved) and moves only
  with `--apply`, rendering `moves`, `renames` and the text `moved` count; `KEY` selects one
  reference by citation key or alias while omitting it keeps whole-library behavior, missing
  keys map to `not_found` and a store without the Organizer capability maps to `failed`, in
  both text and JSON output. `reconcile` renders `missing`, `changed`, `adopted` and
  `orphaned` findings and exits 0; `check` renders `misplaced`, `unknown` and `search`
  status, exiting 0 when clean and 1 on layout findings while still writing the report to
  stdout. Every report writes its public fields with nested values intact and paths as
  strings, and a stale search status alone does not make `check` fail.
- Facade refusals such as an invalid citation key or an unknown Source map to `failed`
  (exit 1) with the reason on stderr, while missing keys and unresolved identifiers map to
  `not_found`; diagnostics remain JSON Lines under `--json`.
- `plugins` lists all seven plugin groups (`importers`, `sources`, `exporters`,
  `resolvers`, `layouts`, `repositories`, `identifiers`) with their installed names sorted,
  including empty groups, plus the load warnings from `ReferenceManager.plugin_warnings`.
  Plain text prints each group and the warnings; `--json` writes exactly `{"plugins":
  {…all seven groups…}, "warnings": [...]}`. Warnings also go to stderr in the diagnostic
  format without changing exit 0, and a missing library still exits 3 with `library`.
- `frontends/pyrefman-cli/README.md` is the complete CLI user guide: install and both
  entry points, `--library`/`PYREFMAN_LIBRARY`, every command and option, the `--origin`
  versus `--source` distinction, text and JSON shapes for references, attachments, reports
  and plugins, JSON Lines stderr diagnostics, exit and error codes, and the safety flags of
  `organize` and `merge`. The packaging contract test checks the README names every command,
  global option, exit code and the origin/source distinction; `uv build` produces the wheel
  and sdist for `pyrefman-cli` and both pass `twine check`.

## pyrefman-doi 0.1.0a1 (2026-12-09)

**Added**

- A DOI resolver under the `doi` entry point that asks `https://doi.org/<doi>` for
  `application/vnd.citationstyles.csl+json`, so Crossref and DataCite DOIs resolve through
  one call and one provenance source, `doi` (ADR-0010). The standard-library client follows
  the cross-host redirect, sends a `User-Agent` naming the package, and checks the status
  and media type before parsing: a 404 or 400 is an error string, never a JSON decode, and a
  200 carrying a publisher's web page is not a success.
- The `doi` identifier kind, under the `pyrefman.identifiers` entry point: a bare value, a
  `doi:` prefix, `https://doi.org/…` and `http://dx.doi.org/…` parse to the bare DOI.
  DataCite's upper-cased `DOI` echo and its `id` collide with the model, so the caller's
  spelling wins and the model-owned key is dropped. Crossref's `journal-article` type is
  mapped to CSL's `article-journal`, while a type DataCite already sends in CSL is left
  alone.

**Changed**

- The resolver declares `priority = 10`, the fallback behind a resolver with richer
  agency-specific fields.

## pyrefman-tei 0.1.0a1 (unreleased)

**Added**

- A TEI P5 exporter under the `tei` entry point: one XML document with a `teiHeader` and one
  `biblStruct` per reference. An analytic type carries its title, authors and DOI in
  `analytic` and its container in `monogr`; a monograph carries them in `monogr` alone. The
  imprint holds place, volume, issue, page, publisher and year, and a URL is a `ptr`.
- A reference without authors or a year still exports as well-formed TEI.

## pyrefman-arxiv 0.1.0a3 (2026-12-09)

**Added**

- The package owns the arXiv identifier kind: its `pyrefman.identifiers` entry point
  registers the scheme, so the package being installed is enough for `Identifier.parse` and
  `find_identifiers` to recognise an arXiv id without the core's fallback.
- Every accepted spelling parses to one canonical value: the `arxiv:` prefix in any case, an
  `arxiv.org/abs/…` or `arxiv.org/pdf/…` URL, the bare new-style id and the pre-2007
  `hep-th/9901001` form. The canonical value is the bare id with any `vN` suffix removed,
  because a version is a rendition of one work and not a second identifier. A DOI or an ISBN
  is not claimed.

**Changed**

- Needs `pyrefman` 0.1.0a9, the first release with the identifier-kind contract.

## pyrefman 0.1.0a10 (2026-12-09)

**Added**

- A resolver can declare an optional `priority`; among the resolvers that claim one scheme,
  the lowest number is asked first and ties keep registration order. A resolver without the
  attribute counts as `0` and stays valid (`pyrefman-doi` declares `10` as a fallback).
- Identifier kinds are a plugin contract: a `pyrefman.identifiers` entry point names the
  scheme it owns, the patterns that find a value in text and the validator that returns the
  canonical form (ADR-0012). `Identifier.parse` and `find_identifiers` consult only the
  installed kinds, a second kind for one scheme is refused with a warning, and an
  unrecognised value's error names the schemes the installation provides.
- Startup names the incomplete pairings it can see: `ReferenceManager.plugin_warnings`
  reports a resolver whose scheme no installed kind owns and a kind no installed resolver
  claims, alongside the plugins that failed to load. Constructing a manager also raises each
  of them as a `UserWarning`, so an installation that cannot work says so when a library is
  opened instead of waiting to be asked. A healthy installation produces none, and reading
  the property twice repeats no message.
- A whole library is a `Source`, registered under the `pyrefman.sources` entry point
  (ADR-0016). A Source yields records that carry CSL fields, an optional key, a CSL type,
  the files that belong to each record and the Collections it is filed in. `import_source(name,
  collections="store")` reads it through the ordinary accept path, so duplicate detection,
  merge, keys and the report behave as for any import; a managed file is copied in and an
  unmanaged one is recorded where it lies with its digest. `collections="ignore"` drops
  every membership before the record is accepted, and the report names how many
  memberships each record dropped, counted from the paths the Source resolved. The Source
  contract is separate from `Importer`, which stays one file in and entries out.
- A Source says when a record is a File record (a file it held without a bibliography)
  with `SourceRecord.file_record`, because `document` is also an ordinary item type and the
  type alone cannot mark one. `ImportReport.file_records` lists the File records an import
  created, apart from the items `added` holds; a File record that folded into a known record
  is in `merged`, because the import created nothing.

**Changed**

- The `enrichers` and `renderers` entry-point groups are gone: neither had a protocol or a
  plugin, so the registry promised work the core cannot do (ADR-0015). Every remaining group
  maps to a documented port, and the packaging contract keeps it that way.
- The core recognises no identifier on its own. `classify`, its scheme table and its DOI and
  arXiv patterns are gone, and `add(identifier=...)` reads a value only through the kinds the
  installation provides: install an owning package (`pyrefman-doi` for a DOI,
  `pyrefman-arxiv` for an arXiv id, `pyrefman-isbn` for an ISBN) or the value is unknown. A
  prefix naming an installed kind whose validator turns the value down still reports
  `invalid <scheme>`, and the PDF text scan finds exactly what the façade can resolve.

## pyrefman 0.1.0a9 (2026-12-07)

**Added**

- Signature detection: when several importers claim one suffix, an importer's optional
  `signatures` (a literal prefix, an anchored regex or an XML root element name) decide
  which one reads the file (ADR-0008). Ranking is XML root, then longer prefix, then regex,
  then `priority` and name; the runner-up is noted in the import report.
- `sniff(head)` as the last-resort detection capability, asked only after every signature
  failed. A heuristic that raises becomes a report line instead of failing the import.
- `import_from(path, fmt=...)` names the importer explicitly and skips detection entirely.
- A shared head decoder, so one signature matches a UTF-16 export and its UTF-8 twin.
- A whole-file reader, `pyrefman.core.encoding.read_text`: an importer decodes UTF-8, a
  byte-order mark, UTF-16 with or without one and Windows-1252 with a single policy, and
  bad bytes never raise. `pyrefman-bibtex` reads through it.
- The documentation dependencies are a declared `docs` group, and a CI docs job builds the
  site with warnings as errors, so documentation cannot drift unnoticed.
- One-command setup and check scripts (`scripts/dev-setup.sh`, `scripts/check.sh`), a combined
  plugin-suite run and a packaging contract for every plugin distribution.

**Changed**

- An empty file under a contested suffix is skipped with a note instead of raising a
  selection error, so a bulk import continues.
- A plugin's malformed regex is a non-match, never an import failure, and `(?m)` anchors `^`
  at line starts as documented.
- `import_from` asks the importer for `enrich_by_default` when the caller does not decide, so
  a PDF import is enriched as its README always promised, and it resolves every identifier
  the importer supplied (DOI, ISBN and a resolver's `custom.identifiers` value alike)
  instead of only `entry.fields["DOI"]`.
- `Reference.identifiers()` lowercases the scheme as its documentation promised, so an arXiv
  id stored under `custom.refman.identifiers.arxiv` matches the arXiv resolver's own `arXiv`
  and a resolved identifier folds into the imported record instead of creating a second one.

## pyrefman-dblp 0.1.0a1 (unreleased)

**Added**

- A DBLP identifier kind under the `dblp` scheme: the bare key, the `dblp:` prefix and a
  `dblp.org/rec/...` URL with or without `.html` or `.xml` all parse to one canonical key,
  case preserved.
- A DBLP resolver that reads `https://dblp.org/rec/<key>.xml` with the standard library and
  maps the record to CSL: title, authors, the book or journal title as `container-title`,
  the year as `issued`, the publication element as the CSL type, and a DOI mined from
  `<ee>` with the record URL as fallback. A key dblp does not know is an error naming the
  identifier, never an exception.

## pyrefman-openlibrary 0.1.0a1 (unreleased)

**Added**

- An Open Library resolver under the `openlibrary` entry point, the first of the ISBN
  sources: it asks the `jscmd=data` URL with the standard library and maps title, authors
  as literal names, publisher, place, date, pages, the record URL and both ISBN spellings
  to CSL. It declares `priority = 10`, so a second source installed beside it is asked
  only after Open Library has no record.
- The package depends on `pyrefman-isbn` for the kind and the arithmetic and registers no
  identifier kind of its own (ADR-0014). A missing book, an HTTP status, a timeout and a
  malformed body are error strings naming Open Library and the ISBN, never exceptions.

## pyrefman-bibtex 0.1.0a2 (unreleased)

**Added**

- Reads BibLaTeX alongside BibTeX through the same importer, with no flag: a file may mix
  both dialects and every entry imports in one pass. `journaltitle`, `location`, `date`
  (`YYYY`, `YYYY-MM`, `YYYY-MM-DD`), `urldate`, `eprint`/`eprinttype`, `version`,
  `institution`, `shorttitle`, `subtitle` and `pagetotal` land in their CSL slots. An arXiv
  eprint becomes its `arxiv.org/abs` URL; another archive is named in the note.
- `@online`, `@software`, `@report` and `@thesis` import as `webpage`, `software`, `report`
  and `thesis` instead of falling back to `article`.

**Changed**

- Writes BibLaTeX. `@online`, `@software`, `@report` and `@thesis` keep their names
  instead of becoming `@misc`, `@techreport` or `@phdthesis`; a journal container is a
  `journaltitle`, a publisher place a `location`, the issued date a `date` (with the
  record's precision) and the accessed date a `urldate`. `pages`, `number`, `doi`, `url`
  and `version` use their BibLaTeX spellings too.
- The importer and the exporter read one declaration per entry type and per field: a
  row says which spellings the importer accepts and which single spelling the exporter
  writes, so the two directions cannot drift apart. Import behaviour is unchanged.
- Reads a file through `pyrefman.core.encoding.read_text` instead of carrying its own
  encoding guess, so BibTeX decodes UTF-8, a byte-order mark, UTF-16 and Windows-1252 the
  same way every other importer does. The behaviour is unchanged.
- Needs `pyrefman` 0.1.0a9, the first release with that reader.

## pyrefman-pubmed 0.1.0a1 (unreleased)

**Added**

- The PMID identifier kind under `pyrefman.identifiers`: `pmid:` in any case and the two
  PubMed URL spellings parse to the digits. A PMID is one to eight digits, and bare digits
  are never claimed: any number could be a page or a year, and the PDF importer's text
  scan would send all of them to the resolver (ADR-0012).
- `PubmedResolver` under `pyrefman.resolvers`, answering scheme `pmid` with PubMed's own
  `efetch.fcgi` XML. The fields are `pyrefman-medline`'s, so a resolved record agrees with
  an import of the same response body; the PMID travels in
  `custom.refman.identifiers.pmid`.
- An unknown PMID, a refused id, a rate limit, a network failure and a malformed body are
  report lines, never exceptions (ADR-0010). The request names the package and a contact
  URL in its `User-Agent`.
- Needs `pyrefman` 0.1.0a9 and `pyrefman-medline` 0.1.0a1.

## pyrefman-googlebooks 0.1.0a1 (unreleased)

**Added**

- A Google Books resolver under the `googlebooks` entry point: `volumes?q=isbn:<isbn>` is
  asked for the canonical ISBN and the first volume's `volumeInfo` becomes CSL fields:
  title and subtitle, authors as literal names, publisher, `publishedDate` as `issued`,
  `pageCount`, the canonical volume URL and `type: book`. Both ISBN spellings are kept: the
  requested value is canonicalised locally rather than read from the volume's
  `industryIdentifiers`, whose ten/ thirteen pairing can be wrong.
- The resolver declares `schemes = ("isbn",)`, `name = "isbn-google"` and `priority = 20`,
  so it chains behind an ISBN source that declares a lower number and the record's
  provenance names the source that answered (ADR-0014). It needs `pyrefman` 0.1.0a9 and
  `pyrefman-isbn` 0.1.0a1 for the kind and the checksum arithmetic.
- An empty `totalItems`, an HTTP status (`429` is the service's normal answer to a caller
  without an API key), a timeout and a malformed body are error strings naming Google
  Books and the ISBN, never exceptions (ADR-0010). The standard-library request sends a
  `User-Agent` naming the package.

## pyrefman-csl 0.1.0a2 (unreleased)

**Added**

- CSL YAML in both directions under the new `csl-yaml` entry-point name: a `references:`
  root with one CSL item per record, the citation key in `id`, and JabRef's lower-case
  `doi` and `url` field names.
- The exporter writes real CSL name objects instead of JabRef's literal-only names, the
  one deliberate divergence; dates follow JabRef's scalar shape at the record's precision.
  Scalar dates and literal names still import, so a JabRef file and our own file both
  round-trip.
- The importer declares a signature for the `references:` root (optional `---` marker) and a
  `sniff` fallback for a `.yaml` that is neither dialect, so a Hayagriva file is named as
  such and nothing raises out of selection.
- CSL YAML reads through `pyrefman.core.encoding.read_text`, so a UTF-16 or Windows-1252
  file imports like any other.
- Needs `pyrefman` 0.1.0a9, the first release with that reader.

**Changed**

- CSL-JSON behaviour is unchanged; it keeps its `csl-json` entry-point names.
- CSL YAML is recognised when comments or blank lines precede the `---` marker and sit
  between it and `references:`, so such a file can no longer be claimed by the Hayagriva
  importer and import nothing.

## pyrefman-isbn 0.1.0a1 (2026-12-09)

**Added**

- The ISBN identifier kind under `pyrefman.identifiers`: ten or thirteen digits, a
  `978`/`979` prefix for the thirteen-digit form and the check digit verified, with
  `ISBN:` labels, spaces and hyphens normalised. A valid ISBN-10 is converted locally to
  thirteen digits; a bad check digit is refused before a resolver is asked (needs
  `pyrefman` 0.1.0a9).
- `canonical_isbn` and `isbn10_from_13` are public: the validator the kind uses and the
  ten-digit twin of a `978` ISBN, which a source package needs and should not re-derive.

**Changed**

- The three sources left the package: Open Library, Google Books and Wikipedia are
  `pyrefman-openlibrary`, `pyrefman-googlebooks` and `pyrefman-wikipedia`, each a
  distribution of its own that depends on this one and chains by resolver `priority`
  (ADR-0014). The package owns the kind and nothing else; no mapping or transport lives
  here.

## pyrefman-wikipedia 0.1.0a1 (unreleased)

**Added**

- A Wikipedia source as its own distribution, `WikipediaResolver` under the
  `pyrefman.resolvers` entry point. It claims the `isbn` scheme and depends on
  `pyrefman-isbn` for the kind and the ISBN arithmetic (ADR-0014).
- The source is named Wikipedia but the article is found through Wikidata: Wikipedia's own
  search returns the pages that cite an ISBN, not a record of the book (ADR-0013). The
  lookup asks the SPARQL statement search for the edition whose P212 claim carries the
  value, reads that item with `wbgetentities` (title, authors, publisher, publication
  date, page count, both ISBNs) and reports the work's enwiki sitelink as the `URL`.
- An unknown ISBN, an HTTP status, a timeout and a malformed body are error strings naming
  Wikipedia and the ISBN, never exceptions. The `User-Agent` names the package and a
  contact address.

**Changed**

- Declares `priority = 30`, so it is asked after an Open Library or Google Books source
  installed beside it: the route takes three requests and is only as complete as
  Wikidata's ISBN statements.

## pyrefman-ris 0.1.0a1 (unreleased)

**Added**

- RIS as its own distribution: `RisImporter` under `pyrefman.importers`, so a catalogue
  export imports without a converter.
- Record types `JOUR`, `BOOK`, `CHAP`, `CONF`/`CPAPER`, `THES`, `RPRT` and `GEN` map onto
  their nearest CSL types; an unknown type becomes `article` with a report line.
- Author, editor, title, container title, publisher, place, year, volume, issue, pages,
  DOI, URL, abstract, keywords and notes are read; an unknown tag is named in the report
  and the record is kept.
- RIS dates in the forms catalogues emit (`2020`, `2020///`, `2020/05/01/`) become a
  CSL `issued` date instead of a string.
- Reads through `pyrefman.core.encoding.read_text`, and declares a line-start signature on
  `TY  - ` so a file is claimed by its content. Needs `pyrefman` 0.1.0a9.
- `RisExporter` under `pyrefman.exporters`, so `export_to(path, fmt="ris")` writes the
  library as RIS. One `TY  - ` … `ER  - ` block per record, in library order.
- Each block carries `AU` per author, `TI`, `T2` for the container, `PY`, `VL`, `IS`,
  `SP`/`EP`, `DO`, `UR`, `AB` and `KW`; a field the record does not have omits its tag.
- A value that would break the line format (a newline, a tag-like line, `ER  - ` inside a
  value) is rewritten so every word survives rather than truncated.
- CSL types map back through the importer's own table (`article-journal` to `JOUR`, and so
  on); a type RIS has no counterpart for is written as `GEN`.
- A round-trip test proves that export then import returns the same type, year, container
  title and pages.

## pyrefman-hayagriva 0.1.0a1 (unreleased)

**Added**

- Hayagriva as its own distribution: `HayagrivaImporter` under `pyrefman.importers`, so a
  Typst bibliography imports without a converter. `Article`, `Book`, `Chapter`, `Web`,
  `Report`, `Thesis` and `Software` map onto CSL; an unknown type becomes `article` with a
  report line.
- Titles, name lists (`{given-name, name}` and `"Family, Given"`), dates, URLs, DOI/ISBN/ISSN
  from `serial-number`, notes, places, editions, volumes, issues and page ranges are read; a
  `parent` block yields the container title and publisher. An unknown field is named and the
  entry is kept.
- Declares a signature for a column-zero citation key followed by an indented `type:`
  mapping that does not match a CSL YAML export, with `priority = -1` so the two `.yaml`
  claimants never tie. A CSL YAML file is named as such when this plugin is installed alone,
  and a `.yaml` that is neither dialect is reported, not raised over. Reads through
  `pyrefman.core.encoding.read_text`; needs `pyrefman` 0.1.0a9.
- Exports Hayagriva too: `HayagrivaExporter` under `pyrefman.exporters`, answering
  `fmt="hayagriva"`. One keyed entry per record, the CSL type written as its Hayagriva name
  (`Misc` for anything else), names as the strings the importer reads, dates at the record's
  precision, pages with Hayagriva's double hyphen, DOI/ISBN/ISSN in `serial-number`, and a
  `parent` block for a container with its publisher. UTF-8 output with stable key order and
  YAML quoting for a title with a colon, a hash, a quote or non-ASCII text.
- A round-trip test proves that export then import returns the same type, title, container
  title and year, along with publisher, pages, DOI and names.
- A generic `Article` is refined by its parent's `type` on import (`Periodical` to
  `article-journal`, `Newspaper` to `article-newspaper`, `Proceedings` or `Conference` to
  `paper-conference`), and a generic `article` writes a `Misc` parent, so export then import
  returns the record's type too.

## pyrefman-cff 0.1.0a1 (unreleased)

**Added**

- Citation File Format as its own distribution: `CffImporter` under
  `pyrefman.importers`, so a `CITATION.cff` imports without a converter. One document is
  one entry: a file with a `preferred-citation` block imports that block and the report
  says so, and a document without a title is a report line rather than an empty record.
- Titles, messages, authors with particles, suffixes, ORCIDs and affiliations, dates
  (`date-released` or `year`), DOI (top-level or from `identifiers`), URL,
  `repository-code`, abstracts (literal and folded blocks), keywords, licences and versions
  map onto CSL. `cff-version` is kept in the record's `custom.refman` slot so a re-export
  writes it again. A key outside the mapped set is named in the report and not taken;
  CFF types map onto CSL, an unknown one becomes `misc`.
- Reads through `pyrefman.core.encoding.read_text`, so UTF-16 and Windows-1252 files
  import like UTF-8; needs `pyrefman` 0.1.0a9.
- Exports CFF too: `CffExporter` under `pyrefman.exporters`, answering `fmt="cff"`. One
  file per record (the first at the requested path, every further record beside it as
  `<stem>-<key>.cff`, with the requested path returned), because the format describes one
  work. UTF-8 YAML with a `|` block for a multiline abstract, `cff-version` from the
  record or `1.2.0`, and the `cffinit` message when the record has no note.
- A round-trip test proves that export then import returns the title, author names with
  their particles and identifiers, DOI, URL, repository, date, abstract, keywords, licence,
  version and type.

**Fixed**

- A non-software record no longer leaves with an illegal root `type`: CFF 1.2 allows only
  `software` and `dataset` there, so a book, report or article travels as the
  `preferred-citation` of a software envelope and imports back with its own type.
- `date-released` is written only for a full date, because the schema requires
  `YYYY-MM-DD`; a year or a month is left out instead of completed with an invented day.
- An empty `preferred-citation` falls back to the top-level entry instead of costing the
  file its title.
- `license` is written only as a CFF 1.2 SPDX identifier; free text, an expression such as
  `MIT OR Apache-2.0` and a differently cased identifier are left out instead of making
  the file invalid.
- `entries_from_text(text)` exposes the importer's parsing without a file, as ADR-0007
  asks every format plugin to do.
- `cff-version` is written as `1.2.0`, the only value the schema accepts. A record imported
  from a 1.1.0 file keeps that version in `custom.refman` but no longer writes a file that
  GitHub and Zenodo reject.

## pyrefman-endnote 0.1.0a1 (unreleased)

**Added**

- EndNote XML as its own distribution: `EndnoteImporter` under `pyrefman.importers`, so a
  colleague's EndNote or Bookends export imports without a converter. One `<record>` from
  `<xml><records>` becomes one reference.
- `ref-type` is read by name first and by number second, so an export whose type name this
  reader does not know still gets the nearest CSL type; a type it cannot place becomes
  `article` with a report line.
- Titles, authors, secondary authors, the secondary title, volume, issue, pages, year,
  publisher, place, DOI, URL, abstract, keywords, ISBN and the label are read. Values are
  collected recursively, so the optional `<style>` wrappers Bookends and EndNote add and
  JabRef omits read the same way; an `<alt-title>` fills a missing `secondary-title`, and a
  pub date is kept beside the year in `custom.refman.date` rather than dropped.
- A record without a title is reported with its position and not created empty. Elements
  outside the mapped set are named together in one line per file, while the export's own
  bookkeeping stays silent.
- Declares an `xml` root signature and insists on `<records>` inside it, so a contested
  `.xml` file is decided by its content and a foreign `<xml>` document is reported instead
  of importing as an empty library. Reads through `pyrefman.core.encoding.read_text`, so a
  UTF-16 or Windows-1252 export imports; needs `pyrefman` 0.1.0a9.
- `EndnoteExporter` under `pyrefman.exporters`, named `endnote`: writes `<xml><records>`
  with one `<record>` per reference and only the elements this reader maps, so an export
  imports back without a report line. Authors, secondary authors, the secondary title,
  volume, issue, pages, year, publisher, place, DOI, URL, abstract, keywords, ISBN and the
  label are written; a record without authors or a year still exports and re-imports. A CSL
  type EndNote has no name for is written as `Generic`, which reads back as `article`.
- EndNote's tagged text imports through the same `endnote` importer and the new `.enw`
  extension; a line-start `%0` signature claims the file even when another text importer is
  installed. `load()` dispatches on the content, so the XML path is unchanged.
- Tags `%0`, `%A`, `%T`, `%J`, `%D`, `%V`, `%N`, `%P`, `%R`, `%U`, `%K`, `%X`, `%I` and
  `%C` map onto the CSL fields of the same meaning. `%0` names map case-insensitively to
  CSL types with an `article` fallback and a report line for an unknown name; a `doi:`
  prefix is stripped from `%R`, and a repeated `%J` keeps the first value.
- A new `%0` starts the next record even without a blank line, a field ends at the next tag
  line and the last line may lack a newline. Tags outside the table are named once per
  file, a record without `%0` is reported instead of created, and a record without a title
  is skipped with a report line, the same threshold the XML reader applies.

**Fixed**

- An exported reference without a title no longer writes an empty `<title/>` that this
  package's own reader then discards, and a list-valued field (keywords, a page list) is
  written element by element instead of as a Python representation.
- In tagged text, a continuation line lands on the field it belongs to even when the tag
  repeats (`%A`, `%K`, `%A`), and it joins the value with a space: a wrap is a soft break,
  not a paragraph. A record carrying only `%0` is reported instead of vanishing.
- The `Generic` record type is written without a number, because EndNote's `13` means
  "Document": the reader trusts the name, and a file opened in EndNote now shows the same
  type the name claims.
- Both readers are reachable from memory through `entries_from_text(text)`, beside
  `load(path)`, as ADR-0007 asks of every format plugin.

## pyrefman-medline 0.1.0a1 (unreleased)

**Added**

- PubMed as its own distribution: `MedlineImporter` under `pyrefman.importers`, answering
  `medline` for both the tagged `.nbib` export and PubMed XML. One package reads both because
  both describe the same record; the file's content decides which parser runs, so a renamed
  export still imports.
- Citation fields survive: title, authors (`FAU` over `AU`; a `CollectiveName` becomes a
  literal), journal and its abbreviation (`TA`/`MedlineTA`), volume, issue, pages, publication
  date and abstract (repeated values become paragraphs), the DOI from `LID`/`AID` with their
  `[doi]` marker or from `ELocationID`/`ArticleId`, and the PMID in
  `custom.refman.identifiers`.
- Declares a line-start `PMID-` regex (with or without the space after the dash, the way
  the parser reads a tag line) and the `PubmedArticleSet` XML root, so the importer is
  claimed by content when another plugin also answers `.xml`. Reads through
  `pyrefman.core.encoding.read_text`; needs `pyrefman` 0.1.0a9.
- `entries_from_text(text)` parses a document already in memory (a response body) and
  returns what `load(path)` returns without the file name in its warnings (ADR-0007).
- `DP` fills `issued`, and `SO` is known but deliberately unmapped because it repeats the
  fields their own tags carry. Every tag or XML element the importer does not read is named
  once per file, so an unknown element no longer disappears; `ArticleDate` supplies the date
  when the issue carries no `PubDate`.
- MeSH headings and other clinical metadata are not mapped. They are named once per file in
  the import report rather than once per record, and a record without a title is reported
  instead of imported as a blank reference. A malformed XML document is a report line, not a
  raise.

## pyrefman-marc 0.1.0a1 (unreleased)

**Added**

- MARCXML as its own distribution: `MarcImporter` under `pyrefman.importers`, so a catalogue
  extract imports without a converter. A `collection`, a bare `record` and a catalogue's
  SRU answer (`zs:searchRetrieveResponse`) all read, with or without a namespace declaration
  and with or without the `marc:` prefix.
- `245 $a` and `$b` become the title, `$c` the statement of responsibility (as a note), `100`
  and `700` the authors, `260`/`264 ind2=1` the place, publisher and year, `020`/`022` the
  ISBN and ISSN, `773` the container title, host ISSN and pages, `856 $u` the URL, `520` the
  abstract and `041`/`008` the language. A `264 ind2=4` copyright statement never supplies
  the year; an ISBN-13 wins over an ISBN-10.
- A host item stays container information: the record is one entry whose `container-title`
  is the parent, never a second record.
- A `773 $g` page range keeps both ends whether the catalogue writes a single or MARC's
  double hyphen (`447--473`), the date is the first `$c` that yields a year, and additional
  `041 $a` language codes are named in the report rather than lost.
- `entries_from_text(text)` parses a document already in memory and returns what
  `load(path)` returns without the file name in its warnings (ADR-0007).
- A tag outside the mapped set is named once per record, however often it occurs; a record
  without a `245 $a` is reported and skipped, and a file that cannot be parsed is reported
  rather than raised.
- Declares the XML roots `collection` and `record` and a `sniff` for the SRU envelope, whose
  root no MARCXML signature names. Reads through `pyrefman.core.encoding.read_text`, so a
  UTF-16 or Windows-1252 file imports like any other; needs `pyrefman` 0.1.0a9.

## pyrefman-bibframe 0.1.0a1 (unreleased)

**Added**

- BIBFRAME 2.0 RDF/XML as its own distribution: `BibframeImporter` under
  `pyrefman.importers`. One top-level `<bf:Work>` is one reference; a file with several
  Works imports one record per Work, in document order, and a Work without a title is
  reported and skipped.
- The core of the model is mapped onto CSL: the Work title (`bf:mainTitle` and
  `bf:subtitle`), a `bf:contribution` agent's label (role `aut` or `cre` as author, `edt`
  as editor), and the publication date, simple publisher and place, and ISBN/ISSN/DOI.
  A creator in `Family, Given` form keeps both parts; any other label becomes a literal.
- The Instance is followed through `bf:hasInstance` and `bf:instanceOf`, whether it is
  nested in the Work or linked by `rdf:resource`, so the date and identifiers that live
  on the Instance land on the Work's record. A Work with no Instance still imports its
  title and creators.
- Everything outside the mapped core is named in one report line, counted once per file
  and not once per occurrence, so subjects, summaries, administrative metadata, media,
  extent, edition statements, locators and relations are reported rather than dropped.
- Declares a document-declaration signature (an `rdf:RDF` root that binds the BIBFRAME
  namespace) and the same rule as `sniff`, so a Zotero or Dublin Core RDF file is not
  claimed by installation order. Claims `.rdf` and `.xml`. A document that is not
  BIBFRAME, and malformed XML, are report lines naming BIBFRAME, not tracebacks. Reads
  through `pyrefman.core.encoding.read_text`. Needs `pyrefman` 0.1.0a9.
- `entries_from_text(text)` parses a document already in memory and returns what
  `load(path)` returns without the file name in its warnings (ADR-0007).
- `BibframeExporter` under `pyrefman.exporters` as the format name `bibframe`, writing
  one BIBFRAME RDF/XML document: a `bf:Work` with its `bf:title`, its contributions and
  their `aut`/`edt` relators, and the `bf:Instance` that realises it, linked both ways by
  `bf:hasInstance` and `bf:instanceOf`. The Instance carries the `bf:provisionActivity`
  date as EDTF, `bflc:simpleAgent` and `bflc:simplePlace` for publisher and place, and an
  `bf:identifiedBy/bf:Isbn`, `bf:Issn` or `bf:Doi` around an `rdf:value` per identifier.
- The exporter writes only the elements the importer maps, so the round trip returns the
  same title, names, date, publisher, place and identifiers with no report line; a
  `bf:Serial` brings a journal article back as `article-journal`. A container is not
  written, because the importer reads none. Each Work is named by a `urn:uuid:` URI
  derived from the record's identity, so repeated exports agree.

## pyrefman-mods 0.1.0a1 (unreleased)

**Added**

- MODS as its own distribution: `ModsImporter` under `pyrefman.importers`, so a repository
  export imports without a converter. One `<mods>` is one reference, each `<mods>` in a
  `<modsCollection>` is one, and an empty `<mods>` or a record without a title yields none
  and a report line.
- Title and subtitle, personal and corporate names, `typeOfResource` and genre, the issued
  date, publisher and place of `originInfo`, DOI/ISBN/ISSN, the location URL, abstract,
  language and notes are mapped onto CSL. A genre literal decides the type; a specific
  `typeOfResource` does when the genre is unknown.
- `relatedItem type="host"` becomes container information (container title, volume, issue,
  page range, ISSN/ISBN and, where the record has none of its own, publisher, place and
  date) and never a second reference. Its genre refines the record's type. A page `extent`
  is read with `unit="page"` or the repository-normal `"pages"`; an empty `publisher` element
  sets no field.
- `entries_from_text(text)` parses a document already in memory and returns what
  `load(path)` returns without the file name in its warnings (ADR-0007).
- Everything outside that subset is ignored and counted once per file, not once per
  occurrence (`subject (20)`), including a qualifier the importer declines to guess such as
  `titleInfo (type=alternative)`, `relatedItem (type=series)` or `name (role=translator)`.
- Declares XML-root signatures for `mods` and `modsCollection`, so `.xml` is decided by the
  root element rather than installation order, and reads namespace-agnostically whether the
  namespace is the default or bound to a prefix. Reads through
  `pyrefman.core.encoding.read_text`, so UTF-16 and Windows-1252 exports import too. Needs
  `pyrefman` 0.1.0a9.
- A file that is not well-formed XML, a file with no `<mods>` element and an empty record
  are report lines, not exceptions.
- `ModsExporter` under `pyrefman.exporters`, reached with `export_to(path, fmt="mods")`:
  one `<modsCollection>` with one `<mods>` per reference, not a file per record. It writes
  only the subset the importer reads, so exporting and importing the same file returns the
  titles, names, dates and identifiers without a warning about unsupported elements. The
  type becomes a `genre` (or a `typeOfResource` where no genre names it), a note one
  `note` per line, and a page range a `start`/`end` pair. A record with a container writes
  `relatedItem type="host"` and reads back as the same container title, volume, issue and
  page; a citation key is not written, because the importer has no mapped element for it.

## pyrefman-tagged 0.1.0a1 (unreleased)

**Added**

- Tagged plain-text formats as one distribution: `IsiImporter` under `pyrefman.importers`,
  answering `isi` for ISI / Web of Science, INSPEC and MEDLINE-branded exports. The package
  carries a shared parser for the shape all four roadmap dialects share (tag lines, a
  record header, continuation lines and a blank line or end tag between records) and the
  ISI dialect as a table, so RefWorks, Refer and Ovid become tables rather than parsers.
- Citation fields survive: the item type from `PT`/`TY`/`DT`, authors (`AU`, one name per
  tag line or semicolon, with `Family, Given` and `Given Family` both read), title, source
  (`SO`/`JA`, with `JI`/`J9` as the short form), year and finer date (`PY`/`PD`), volume,
  issue, the page range (`PS`/`AR` over `BP`/`EP`), DOI (`DI`/`DO`, or a DOI inside `ID`),
  the WoS identifier (`UT`) in `custom.refman.identifiers`, abstract, keywords, language,
  ISSN and publisher.
- Declares the `FN ISI Export Format` banner as a literal prefix beside a line-start `PT`
  tag (not MEDLINE's `PT  -` spelling), so a `.txt` file is claimed by its content among
  several text importers. Reads through `pyrefman.core.encoding.read_text`, so UTF-16 and
  Windows-1252 exports import too; needs `pyrefman` 0.1.0a9.
- Refer / BibIX imports through the same package under the entry point named `refer`:
  authors, title, journal (`%J`/`%B`), date, volume, issue, pages, DOI, URL, keywords and
  abstract, with `%0` names mapped onto CSL types and an unknown name reported as it falls
  back to `article`. The literal `%0 ` prefix outranks EndNote's line-start `%0` regex, so
  a Refer file reaches this importer while an EndNote `.enw` still reaches `endnote`.
- `entries_from_text(text)` parses a document already in memory and returns what
  `load(path)` returns without the file name in its warnings (ADR-0007).
- `RefworksImporter` under `pyrefman.importers`, answering `refworks` for RefWorks Tagged
  exports. `RT` types map onto CSL (a value the table does not know imports as `article`
  with a report line), `A1` is the author and `A2` the editor, and title, journal, year,
  volume, issue, start and other page, DOI, URL, abstract and keywords land in their CSL
  fields. A line-anchored `RT` signature lets a `.txt` file shared with ISI reach its own
  importer in either registration order.
- A tag outside the dialect table is named once per file, not once per record. A record
  without a title is reported and skipped; an empty file, an unreadable file and a document
  with no records are report lines, never exceptions.
- `OvidImporter` under `pyrefman.importers`, answering `ovid` for Ovid's tagged `.txt`
  export: the `<n>` record header, a field name with an indented value, and the accession
  number, author, title, source, year, volume, issue, pages and DOI. `Source` is split into
  journal, volume, issue, pages and year; the bracketed type suffix is stripped from the
  title and affiliation markers from authors. It declares a `<n>`-header-plus-`Title`
  signature, so the same `.txt` suffix is decided by content in either installation order.

## pyrefman-zotero 0.1.0a1 (unreleased)

**Added**

- `ZoteroSource` under `pyrefman.sources`, answering `zotero`: a Zotero data directory is a
  Source, so `import_source("zotero")` reads the library without an export step. It reads
  every item of every non-feed library (personal, publications and group alike) and
  carries each item's CSL type and its bibliographic substance onto its record. Built
  without an argument it reads `~/Zotero`; built with a path it reads that data directory,
  and a `storage/` directory is accepted as the data directory around it. Needs `pyrefman`
  0.1.0a11, the first release with the Source contract as it returns its reading.
- The item's metadata reaches its record: Zotero fields become CSL fields, and its creator
  types become `author`, `editor` and `translator`: a split name kept as family and given
  names, a single-field name kept whole. Tags become `keyword`, deduplicated and sorted;
  collections never do, because a collection is the record's own and not a CSL field.
- Zotero dates are read by five ordered rules: an EDTF range, an ISO prefix, an English
  month name with its year, a bare four-digit year, and nothing. A month outside 1–12 or a
  day outside 1–31 is never written, so `2010-13` is the year 2010 rather than a
  thirteenth month. The result fills CSL `issued`, and the same parser fills `accessed`.
- A name with no CSL counterpart is reported once per library rather than once per item:
  an item type outside the table imports as `article`, and an unmapped field or creator
  type gets a line such as `library 1: field 'programmingLanguage' has no CSL field; not
  imported`.
- The item type, field, creator and date tables live in `pyrefman_zotero.mapping`, and the
  RDF importer reads them too, so a Zotero type is spelled the same whether it arrives as
  a database or an export.
- Zotero's trash is skipped, and a child of a trashed item with it, because Zotero marks
  the parent only; the two are named separately in the import report. An item without a
  title is named there instead of becoming a blank record, so one bad item never costs the
  import. A closing line counts the items skipped for each reason, such as `3 items
  skipped: 1 in the trash, 1 under an item in the trash, 1 without a title`; a library
  with nothing to skip reports nothing.
- An item's attachments arrive with its record, and Zotero's link mode decides what each
  becomes. A stored file (`linkMode` 0) and a stored URL snapshot (1) are copied into the
  record's directory as managed attachments, digest and all, so `organize()` moves them
  with the record; a snapshot is a directory, so the entry file named in `path` is copied
  and the report says its other assets were not. A linked file (2) is recorded where it
  lies, unmanaged, at its absolute path with its sha256, so `organize()` never touches it;
  an `attachments:<relative>` path resolves through the `extensions.zotero.baseAttachmentPath`
  pref in Zotero's profile `prefs.js` (named with `ZoteroSource(..., prefs_file=...)`,
  because modern Zotero keeps the profile apart from the data directory, or found in the
  data directory and its parent for the legacy layout) and is reported when that pref is
  absent or the path leaves it, never guessed. A URL-only attachment (3) creates no file
  and names its URL in the report, and an embedded image (4) is skipped and reported once
  per attachment key. A missing stored file, an empty path, a separator in the leaf, a key
  outside Zotero's eight-character shape and an unknown link mode are one report line
  each, so every other item still imports, and Zotero's own `.zotero*` files are not
  attachments. The same bytes reach a record once: `attach()` compares the digest, so two
  rows pointing at one file, or a second import, add no copy.
- An item's notes arrive as Markdown files on its record. Each note's HTML is the
  `itemNotes.note` column converted with `markdownify`, a new dependency that is MIT like
  this project, so paragraphs, emphasis, `*` and numbered lists, links and headings carry
  over and the wrapper `div` Zotero keeps around the text costs nothing. The file is named
  after the item's Zotero key, never the citation key: `<key>-note.md` for the first note
  written and `<key>-note-<n>.md` for the *n*-th, numbered by the notes that became a file,
  so a trashed or empty note consumes no number and one whose text repeats another's does
  not renumber the rest either. It is a managed attachment like a stored file, so
  `organize()` moves it with the record, and identical text yields one file through the
  digest. A note with no text (the default note a new one starts as, or whitespace alone)
  is reported as `note <key>: no text; skipped` and never written as an empty file, and a
  trashed note and a note under a trashed item are not converted.
- A stand-alone attachment or note (one Zotero held without a parent item) becomes a File
  record instead of being dropped (ADR-0018). A File record carries a file, so only an item
  that yields one becomes a record: the CSL type `document`, titled with the file name and
  carrying the file as a managed attachment, which is the leaf of `storage:<leaf>` for a
  stored file, the last component of the path for a linked one, and `<item key>-note.md` for
  a note. An item that yields no file is named in the report and leaves no file-less record:
  a URL-only attachment names its URL with no record, an embedded image is skipped and
  reported once, a stored or linked file that is missing from disk is one line, and a note
  with no text is one line. The attachment's `title` field is a description, never the
  name. The record has no author and no year, so the ordinary key function gives it `anon`
  and `ensure_unique` makes the next one `anona`; two stand-alone files with the same name
  share a title and the second folds into the first as a second attachment rather than
  being lost. `find`, `rename`, `organize` and an export treat it like any other record, a
  stand-alone item in the trash is skipped and named, and `ImportReport.file_records`
  counts the ones an import created apart from the items it imported.
- Zotero's collections become the record's own `collections` field (ADR-0017), one full
  slash-separated path per membership such as `Konferenzen/2024`. One recursive query
  resolves every path for the whole library, anchored at top-level collections so a corrupt
  cycle is never entered (a chain deeper than 64 is truncated); a collection in
  `deletedCollections` contributes no path without costing the item's other memberships, and
  a collection holding no item is never invented as a record or a directory. Membership is
  not inherited, so an item in a parent and its child carries both paths, and a stand-alone
  attachment or note that becomes a File record carries its own.
  `import_source("zotero", collections="ignore")` drops them before the record is accepted,
  and the report names how many memberships each record dropped, counted from the resolved
  paths so it describes what the user actually lost. The read stays read-only, and no
  collection reaches a CSL, BibTeX or RIS export.
- The database is opened read-only through a `mode=ro` URI with `query_only` set, in one
  transaction, so the read sees a single snapshot and completes while Zotero holds the
  database open in WAL mode: an item Zotero commits is read, an open write transaction is
  neither waited for nor seen. Nothing is written to the data directory.
- Zotero's own `document` item type maps to CSL's `document`, which is the type a File
  record carries, and the RDF export writes it back as a `document` item.
- Zotero RDF/XML in the Zotero package: `ZoteroRdfImporter` under `pyrefman.importers`,
  answering `zotero-rdf`, so a Zotero export imports without a converter. One item in the
  document becomes one reference, and the item's `<z:itemType>` decides its CSL type.
- Titles, creators (`bib:authors` as an `rdf:Seq` of FOAF people), dates, the container
  (`dcterms:isPartOf`, with its title, volume, issue, ISSN and DOI), pages and the URL
  written as a `dcterms:URI` identifier survive the import.
- Attachments are named in the import report with their title and relative path, and are
  never turned into attachments of a record: a foreign library's files stay where they are.
- Claims `.rdf` and `.xml` with a namespace-specific regex signature plus a `sniff`
  fallback, so a Zotero document is selected by its declaration rather than the install
  order even when BIBFRAME also claims `.rdf`. A document that is RDF but declares none of
  these vocabularies is refused by name instead of importing nothing or raising.
- Reads unqualified Dublin Core and Bibliontology RDF with the same entry point: the
  document's declared vocabulary chooses the mapping. Dublin Core's `dc:title`,
  `dc:creator`, `dc:date` and `dc:identifier` become the same CSL fields, and a
  Bibliontology item is typed by its BIBO class, with its author list and container read
  through the subjects it references. A document that mixes vocabularies imports what it
  can and reports the properties it could not map.
- Reads through `pyrefman.core.encoding.read_text`, so a UTF-16 or Windows-1252 export
  imports like any other. Needs `pyrefman` 0.1.0a9.
- `ZoteroRdfExporter` under `pyrefman.exporters`, answering `zotero-rdf`: one `rdf:RDF`
  document with one item subject per reference, written in Zotero's own vocabulary:
  `z:itemType` and the Bibliontology class for the type, `bib:authors` as an `rdf:Seq` of
  `foaf:Person`, `dc:title` and `dc:date`, `dcterms:isPartOf` for the container with
  `prism:volume` and `prism:number`, `dc:identifier` for the DOI, ISBN, ISSN and the URL
  written as a `dcterms:URI`. The file opens in Zotero and imports back here.
- Export then import returns the same title, creators, date, container, DOI, ISSN and URL:
  the writer covers exactly the citation slice the reader maps, so the round trip is proved
  by the importer rather than asserted.
- An item writes each attachment as a `link:link` to a `z:Attachment` subject with its file
  name and path; a record with no attachments writes no attachment link.

**Changed**

- The distribution is named `pyrefman-zotero` and holds everything Zotero-shaped. The RDF
  importer and exporter moved into it from a separate RDF-only package that was never
  published under the name `pyrefman-zotero-rdf`, so no install moves and both keep the
  format name `zotero-rdf`.
- The Source returns its records as a `SourceReading` instead of a `(records, warnings)`
  tuple, and every warning that is about one record now travels on that record:
  `SourceRecord.warnings` carries the attachment and note lines, unprefixed, so the import
  files them under the key it accepts the record under and `ImportReport.record_warnings`
  answers for one record. What belongs to no record (an item in the trash, an unmapped
  name, the closing count, an attachment under a child note) stays on the reading. The
  sentence itself is unchanged, so a line still names the attachment or note it is about.
  Needs `pyrefman` 0.1.0a11, the first release with the returning Source.
- A Zotero RDF bill and hearing import as CSL `bill` and `hearing` rather than both as
  `legislation`, and a blog post as `post-weblog` rather than `post`. The export side
  writes `bill`, `hearing`, `post-weblog` and `document` back, so a record of one of those
  types survives export and re-import instead of falling through to an article.

## pyrefman-csl 0.1.0a1 (2026-12-06)

**Added**

- CSL-JSON as its own distribution: `CslJsonImporter` under `pyrefman.importers` and
  `CslJsonExporter` under `pyrefman.exporters`.
- Reads a bare array of items, an object with an `items` array, or a single item. An item
  without a `type` is skipped and named: the schema requires it.
- Writes the record as it is stored, including `custom.refman`; reads our own slots and
  other tools' keys back. Model-owned keys (aliases, attachments, provenance) are not taken
  from a file and are reported.
- `entries_from_text()` parses a document that is already in memory, for a resolver that
  receives CSL-JSON over the network.

## pyrefman-csv 0.1.0a1 (2026-12-06)

**Added**

- CSV as its own distribution, exporter only: `CsvExporter` under `pyrefman.exporters`,
  answering `fmt="csv"`.
- A fixed column order with an English header: `citation-key`, `type`, `title`, `author`,
  `year`, `container-title`, `publisher`, `volume`, `issue`, `page`, `DOI`, `URL`, `id`.
  Authors share one cell joined with `; `, a missing field is an empty cell, and `year` comes
  from the record's issued date.
- RFC 4180 quoting through the standard `csv` module, so a comma, a quote or a newline in a
  cell cannot break the table. UTF-8, one header line.

## pyrefman 0.1.0a8 (2026-12-06)

**Changed**

- **BibTeX left the core.** `pip install pyrefman` no longer brings an importer or an
  exporter; `pyrefman-bibtex` provides both. `import_from("x.bib")` without it now skips the
  file with a report line, and `export_to("x.bib")` names the missing plugin.
- `bibtexparser` is no longer a dependency of the core.
- `default_registry()` no longer fabricates a BibTeX importer when discovery finds nothing.
  A bare source checkout has no importers, which is what it always claimed to have.
- Importers and resolvers now hand back the same value, `FieldPayload` (ADR-0007). One
  function turns it into a record, so a fix reaches both channels.
- **Fields carry the source they were read from.** `ImportedEntry.field_sources` was declared
  for per-field sources and no importer filled it; a PDF with the title in XMP and the author
  in DocInfo now records `pdf-xmp` and `pdf-docinfo` respectively.
- A `custom` block survives an import: our slots go to `custom.refman`, other tools' keys are
  preserved verbatim. Model-owned keys are dropped with a report line.
- `ResolutionReport` is frozen; the resolver stage builds it once instead of mutating it.

**Added**

- The `Exporter` port and the `pyrefman.exporters` entry-point group (ADR-0003, amendment).
  `export_to()` resolves the format through the registry instead of importing a class, so the
  core knows no format at all.

**Breaking for plugin authors**

- `ImportedEntry` and `ResolutionReport` are `kw_only`; positional construction no longer
  works. `ImportedEntry.key` and `.type` are required: a forgotten type is an error, not a
  silent `article`.
- `ResolutionReport.source` is a `str` (empty instead of `None`), `notes` is a tuple.

## pyrefman-bibtex 0.1.0a1 (2026-12-06)

**Added**

- BibTeX as its own distribution: `BibTeXImporter` under `pyrefman.importers` and
  `BibTeXExporter` under `pyrefman.exporters`. Moved out of the core unchanged: same
  encoding tolerance, same line-numbered warnings, same type mapping.
- `entries_from_text()` parses BibTeX that is already text, so a resolver that receives it
  from an HTTP response can reuse the format work.
- Needs `pyrefman` 0.1.0a8, which is the first release with an exporter protocol.

## pyrefman-crossref 0.1.0a4 (2026-12-09)

**Changed**

- The package registers no identifier kind of its own: the `doi` kind belongs to
  `pyrefman-doi` (ADR-0012), so `pyrefman-crossref` now depends on it. Installing Crossref
  is still enough for `Identifier.parse` to recognise a DOI, because the dependency provides
  the kind.
- `CrossrefResolver` declares `priority = 5`, ahead of the generic DOI resolver's `10`:
  Crossref answers first when both are installed, and a DOI Crossref does not know falls
  through to `pyrefman-doi`, whose fields are recorded with `doi` as their provenance.
- Needs `pyrefman` 0.1.0a9, the first release with the resolver `priority` contract, and
  `pyrefman-doi` 0.1.0a1 for the kind.

## pyrefman-arxiv 0.1.0a2 (2026-12-05)

**Fixed**: found by reviewing a release that had shipped

- Preprints were written as `posted-content`, which is Crossref's type, not a CSL one: those
  records failed the schema ADR-0002 promises. A preprint is now `article`, and one with a
  journal reference `article-journal`.
- `journal_ref` no longer becomes a `container-title`. It carries volume and pages
  ("Phys. Rev. Lett. 126, 061102"), so it goes into `note` where free text belongs.

## pyrefman-arxiv 0.1.0a1 (2026-12-05)

**Added**

- An arXiv resolver: `manager.add(identifier="arXiv:2101.00001")` fills a reference from the
  arXiv API and stores the identifier in `custom.refman.identifiers`: the slot CSL has no
  field for, and what lets a preprint and its published DOI be recognised as one work.
- Mapped: title (hard-wrapped lines flattened), authors as literal names, publication date,
  journal reference, DOI and URL. A preprint with a journal reference is typed
  `article-journal`, without one `posted-content`.

**Note:** this needs `pyrefman` 0.1.0a4 (below): a resolver may return a `custom`
payload, and the library reports what it had to ignore instead of dropping it silently.

## pyrefman-pdf 0.1.0a2 (2026-12-09)

**Added**

- Text identifiers, read only when XMP and DocInfo carried none: page 1 first, pages 2 and 3
  only when it names nothing. The scan consults `find_identifiers`, so the installed DOI,
  arXiv and ISBN kinds decide what counts; no pattern or check digit lives in this package.
  A hit lands in `DOI`, `ISBN` or `custom.identifiers.arxiv`; no title, author or year is
  guessed from the text.
- A references heading (`References`, `Literaturverzeichnis`, …) cuts the page there and ends
  the scan, so a cited work's identifier is not adopted. Identical hits are one hit; two
  different values of one scheme adopt neither and are both named in the report.
- A PDF is enriched by default even when `import_from` is called without `enrich`, and
  enrichment asks about every identifier the importer supplied: DOI, ISBN and arXiv id alike.

**Changed**

- The importer takes its identifier kinds from the registry the manager hands it (or the
  installed kinds when it is used directly), so the scan finds exactly what the installation
  can resolve. It needs `pyrefman` 0.1.0a9 for the identifier-kind contract.
- A file whose metadata carries no identifier now says `no identifier in the text` in the
  import report instead of leaving the miss unmentioned.

## pyrefman-pdf 0.1.0a1 (2026-12-06)

**Added**

- A PDF importer that reads what the file says about itself: XMP first, the document
  information dictionary for whatever XMP left empty, merged field by field. Each field
  records `pdf-xmp` or `pdf-docinfo`, and precedence now ranks them (3 and 4).
- A file with no title is reported in `ImportReport.skipped`; an unreadable or hostile PDF is
  reported too, never raised.
- A DOI found in the file is resolved through the resolver stage by default
  (`enrich_by_default`); a failing resolver becomes a line in the report instead of silence.
- A PDF whose bytes are already attached resolves to the reference that owns it.

**Deliberately absent:** text extraction, and `issued` from `/CreationDate`, because that
date says when the file was written, not when the work was published.

## 0.1.0a7 (2026-12-06)

**Added**: what the PDF importer needed from the core

- `ImportedEntry.field_sources`: an importer may say where *each* field came from, not only
  the entry as a whole.
- `ImportReport.duplicates`: a file whose bytes the library already holds.
- `import_from(path, enrich=…)` defers to the importer's `enrich_by_default` when not given.

**Fixed**: found by reviewing the PDF work before releasing it

- `import_from` checked "already attached" after parsing, so a metadata-less file never
  reached that check.
- A second reference created by enrichment was persisted and reported nowhere; a failing
  resolver's reason was discarded.
- Warnings were added twice when an importer returned them on both the entry and the result.

## 0.1.0a6 (2026-12-06)

**Added**

- Attachments become the library's own files: `attach()` copies the file into the record's
  directory and marks it `managed`. Only managed files are moved by `organize()`, by a key
  change or by a merge, and removed by `delete()`.
- Names come from a pattern, a format string or a callable (ADR-0005), for the citation
  key, the record directory and an attachment's file name.
- The default record directory is `{id}`: the record's identity, not its citation key. A
  default library therefore never moves, and `organize()` is the only thing that moves
  anything. Key-derived layouts stay available; the spec states what they cost.
- `check()` reports what exists but does not follow the layout (`misplaced`, `unknown`), and
  `organize(dry_run=True)` shows the plan before anything moves (ADR-0006).
- `reconcile()` also reports attachments: a deleted PDF is `missing`, a replaced one
  `changed`.

**Fixed**: found by reviewing this work before releasing it

- A collision suffix could still land on an occupied name and overwrite the file, in `attach`
  and in the rename repair. Both now search for a free name.
- Merging two references with same-named attachments replaced one of them; both survive now.
- `rename_attachment` would move a file the library does not own.
- `delete()` removed the files before the record, the inverse of the documented write order.
- `organize(dry_run=True)` announced record moves but not attachment renames.
- The default attachment name is `{original}{ext}`: a key-derived name would have
  reintroduced drift into the layout that is supposed to have none.

## 0.1.0a5 (2026-12-05)

**Fixed**: found by the same review

- Merging two references now carries the folded one's `custom.refman` extras, so an arXiv
  identifier survives being folded into a DOI record and duplicate detection keeps working.
- A resolver that returns something other than a mapping is reported instead of raising
  through `add()`.
- Keys the model owns (`aliases`, `attachments`, `provenance`) are refused at the top level
  too, not only inside `custom`, and the refusal is reported.

## 0.1.0a4 (2026-12-05)

**Added**

- A resolver may return a `custom` payload, stored under `custom.refman`. That is where an
  arXiv identifier lives, since CSL has no field for it, and it is what makes duplicate
  detection work for identifiers outside CSL.
- A resolver that returns keys the library owns (`id`, `citation-key`, or the model's own
  `aliases`, `attachments`, `provenance`) is told so in `last_resolution.notes` instead of
  having the data dropped in silence.

**Unchanged**: `pyrefman-crossref` has no code change; it stays at 0.1.0a3.

## 0.1.0a3 (2026-12-05)

**Added**

- The index is persisted beside the records (`.refman-index.json`, plus a journal that is
  folded in on reconcile), so a record deleted or edited while the tool was closed is
  reported as `missing` or `changed` on the next run instead of silently accepted. Paths are
  stored relative to the library root, so a moved library does not report itself lost. The
  cache stays a memo: deleting it costs one round of `adopted` reports and nothing else.

**Faster**: measured on 1,000 records

- `add()` a thousand times: 3.4 s → 0.6 s. The index is appended to instead of rewritten, and
  duplicate lookups use an identifier and title index rather than scanning the library.
- `reconcile()` on an unchanged library: 0.066 s → 0.049 s. A record whose size and
  modification time are unchanged is not read at all; SHA-256 stays the authority whenever
  either moved. Files touched within the last two seconds are still hashed, so a coarse
  filesystem clock cannot hide an edit.
- YAML goes through libyaml when the PyYAML build provides it: 5.5× faster in both
  directions, with a silent fallback to the pure-Python implementation.

**Unchanged**: `pyrefman-crossref` has no code change; it is bumped so both packages stay
in step.

## 0.1.0a2 (2026-12-05)

Found by running the importer over 1,126 real `.bib` files from the JabRef, papers, papis
and coBib test corpora.

**Fixed**

- A `.bib` file no longer has to be UTF-8. UTF-16 (with BOM) and Windows-1252 are read too:
  ten of the 1,126 files failed outright before, all of them exports from older tools.
- Parse failures now read as `line 6: Duplicate entry key 'Smith2020'` instead of
  `<bibtexparser.model.DuplicateBlockKeyBlock object at 0x7f…>`.

**Unchanged**: `pyrefman-crossref` has no code change in this release; it is bumped so both
packages stay in step.

## 0.1.0a1 (2026-12-05)

First alpha. The API may still change between alpha releases; no migration path is promised.

**Added: `pyrefman`**

- `ReferenceManager` with ten methods: `add` (with fields or an identifier), `import_from`,
  `export_to`, `find`, `merge`, `cite`, `attach`, `rename`, `organize`, `reconcile`.
- Records as CSL-JSON serialised to YAML (`refman.csl.yaml`), with attachments and
  per-field provenance under `custom.refman`.
- Identity as a UUID inside the record, citation keys as changeable aliases, and unique keys
  across both.
- Duplicate detection by identifier (DOI, ISBN, arXiv) and by normalised title; merging with
  per-field precedence: manual beats identifier beats BibTeX beats PDF.
- BibTeX import and export through `bibtexparser`, with type mapping and a report of what was
  skipped.
- File layouts as a replaceable plugin; `organize()` moves a library onto a new one.
- `reconcile()` reporting `missing`, `changed`, `adopted` and `orphaned` records without
  deleting anything.
- Plugin discovery through six entry-point groups, with explicit registration for tests and a
  reported reason whenever a plugin fails to load.
- Author-year and numeric citations.
- A SQLite repository as an opt-in alternative to files (see ADR-0004 for what it costs).

**Added: `pyrefman-crossref`**

- A Crossref resolver: `manager.add(identifier="10.1038/nphys1170")` fills a reference from
  the DOI, registering itself through `pyrefman.resolvers`.

**Known limits**

- The index is rebuilt from disk at startup, so a record deleted between two runs reads as
  the new truth rather than as `missing`.
- Layouts govern where records live, not where attachments live.
- Crossref mapping covers the fields a citation needs; relations, licences, funders and JATS
  abstracts are not mapped.
- No CLI and no sync between machines: both are out of scope by design.
