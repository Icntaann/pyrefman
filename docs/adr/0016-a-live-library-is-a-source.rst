A live library is a Source, not an Importer
===========================================

A Zotero library is a SQLite database plus a directory of stored files. It is not a
document: one read returns thousands of records, each with its own files, and the database
also holds items pyrefman has no record for. The `Importer` contract — one file in, entries
out — cannot carry the files or say what to do with an item that has no bibliography. The
term `Source` was already used for the service a resolver asks; that meaning moves to
`Service`, so `Source` can name what it describes: a library you read from.

**Decision: a live library is a `Source`, registered under `pyrefman.sources` and reached
through `import_source(source, collections="store" | "ignore")`.** A Source reports records
as Payloads plus the files that belong to each. The records go through the ordinary accept
path, so duplicate detection, merge and the report apply unchanged; the files go through the
attachment path, so the Layout decides where they live. A source reads; it never writes to
the other library. The first implementation is `pyrefman-zotero`: it opens
`zotero.sqlite` read-only — Zotero runs it in WAL mode, so a concurrent read is safe — and
skips the trash. Everything Zotero-shaped moves into that one distribution, including the
RDF importer and exporter; the RDF-only distribution it leaves behind has never been
published, so it is deleted before release rather than kept as a second package.

**Files.** A file Zotero imported is copied with `attach()` and becomes managed. A linked
file stays where it is: the record carries an unmanaged Attachment with its digest, so
`organize()` never moves somebody else's file. A URL attachment without a stored file is
named in the report. Notes are HTML in the database, not files; they are converted with
`markdownify` (MIT) and attached as `<key>-note.md`, numbered when an item has several. An
attachment or note without a parent item becomes a File record (ADR-0018). Identical bytes
are attached once, because `attach()` decides by digest.

**Returns, not yields.** This ADR first said a Source "yields" records, while the shipped
contract returned `(records, warnings)`. The tuple existed for one reason: the whole library
is read before anything is written, so a Source that raises costs the import instead of
leaving a half-written record. That reason is the contract, not an accident of one
implementation, so the contract now says so. `read()` returns a `SourceReading` — the
records, and the warnings that belong to no single record — rather than an iterator,
because an iterator defers the reading until records have already been accepted: a Source
that raised on its thousandth item would leave nine hundred and ninety-nine records and
their files behind. The core materialises `reading.records` before the first accept, so the
promise does not rest on a plugin honouring its own annotation. Warnings have two levels:
what the Source could not read about one record travels on `SourceRecord.warnings` and the
import prefixes it with the key the record was accepted under, while an item that produced
no record at all stays on the reading. `ImportReport.record_warnings` indexes the first
kind by key, pointing at the same sentences `warnings` holds.

**Metadata.** Zotero tags become `keyword`; collections become the model's `collections`
field (ADR-0017); collections and notes that cannot be represented are counted in the
report rather than dropped silently. Reading is a snapshot: the import deduplicates by
Identifier and title and keeps no version state. Incremental sync needs versions,
deletions and a reconciliation rule, and stays on the roadmap as its own decision.

*Considered options.* An Importer for `zotero.sqlite` would have stretched the contract past
what it can express — no files, no stand-alone items, no place for the collection question.
A plugin that writes into the library itself would bypass merge, duplicate detection and the
report. Reading the Web API instead of the database would add authentication and pagination
without changing the model; the Source contract leaves room for it later, behind the same
port.

*Consequences.* `Source` gains a second meaning-free name and the glossary's old `Source`
becomes `Service`; resolvers still ask Services, sources are read. A Source without the
library's Layout has no way to place managed files, so it needs the same attachment-capable
Layout an import needs. Collections never reach the directory tree, so filing an item never
moves it and a library can be reorganised without touching files. The import is repeatable
but not incremental: running it twice adds nothing, because identity and title decide, while
a changed item in Zotero is not detected — that is the price of a snapshot.
