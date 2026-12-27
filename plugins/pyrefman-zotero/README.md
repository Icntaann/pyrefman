# pyrefman-zotero

Reads a live [Zotero](https://www.zotero.org/) library and imports and exports Zotero's
RDF/XML exports for [pyrefman](https://github.com/Icntaann/pyrefman). Everything
Zotero-shaped ships in this one package, through three entry points: a `pyrefman.sources`
Source named `zotero` reads `zotero.sqlite` directly, and a `pyrefman.importers` and a
`pyrefman.exporters` entry point named `zotero-rdf` read and write the RDF vocabulary
Zotero exports.

```sh
pip install pyrefman pyrefman-zotero
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("~/Library")

report = manager.import_source("zotero")  # reads ~/Zotero/zotero.sqlite
print(report.added, report.file_records, report.warnings)

report = manager.import_from("zotero-export.rdf")
print(report.added, report.warnings)

manager.export_to("zotero-export.rdf", fmt="zotero-rdf")
```

One item in the export is one reference. Every item carries `<z:itemType>`, which decides
its CSL type; an item that carries no title is reported and skipped, as in MODS and
EndNote, because a blank reference is worse than a reported omission.

## Reading a live library

`import_source("zotero")` imports every item of every non-feed library (the personal
library, the publications library and every group library) straight out of Zotero's
database. There is no export step to repeat and no need to close Zotero.

The path you give `ReferenceManager` is the new library, not Zotero's. Everything lands
under that root, one directory per record
(`<root>/<id>_<given>_<family>_<year>/refman.csl.yaml` with the copied files beside it),
while Zotero's data directory is only read. A linked file stays where it
is and `organize()` never moves it.

```python
from pyrefman import ReferenceManager
from pyrefman_zotero import ZoteroSource

manager = ReferenceManager("~/Library")  # finds the installed plugins

# Only for a library that does not sit in ~/Zotero: replace the Source on the
# manager's own registry, so its importers, exporters and resolvers stay registered.
manager.registry.register("sources", ZoteroSource("/home/me/Zotero"))

# A Linked Attachment Base Directory is a pref in Zotero's profile, which modern
# Zotero keeps apart from the data directory: name its prefs.js (or profile folder).
manager.registry.register(
    "sources",
    ZoteroSource("/home/me/Zotero", prefs_file="/home/me/.zotero/zotero/abc123.default"),
)

report = manager.import_source("zotero")
```

Installing the package is enough for the default: a Source built without an argument reads
`~/Zotero`. The registration above is for another data directory, or for pointing at a
`storage/` directory, which is read as the data directory around it. A `prefs_file` is
only needed for a relative linked attachment; without one, the Source looks for `prefs.js`
in the data directory and then its parent, the legacy layout where the database sits in a
profile's `zotero/` folder.

A report names every item it left behind, with a closing count: `3 items skipped: 1 in the
trash, 1 under an item in the trash, 1 without a title`. A line about one record (an
attachment whose file is gone, a note with no text) carries the citation key the record was
accepted under and is also in `report.record_warnings` under that key, so a caller can show
what a single record lost without reading the whole list.

- **Which items.** An ordinary item becomes a record carrying its CSL item type and its
title. A note or attachment that hangs on no item becomes a File record of its own (a
Reference of CSL type `document`, titled with its file name), while an item that yields no
file, such as an embedded image or a URL-only attachment, is not a record. A note on an item
arrives as a Markdown file on that item instead.
- **The trash.** An item in Zotero's trash is skipped, and so is a child of a trashed item,
which Zotero marks only on the parent. Both are named in the report.
- **What cannot be represented.** An item with no title, and an item whose type has no CSL
counterpart, are named in the report instead of becoming a blank or mistyped record.
- **Read-only.** The database is opened `mode=ro` in one transaction, so the read sees one
snapshot and works while Zotero is running and writing. Nothing is written to the data
directory; the only file a read may create is SQLite's own `-shm` companion.
- **No network.** A read is a read: nothing is looked up or enriched.
- **A snapshot.** Running the import again adds nothing, because the library deduplicates
by identifier and title; the second report shows the merges.

### Attachments

The files arrive with their records, and Zotero's link mode decides what happens to each
one:

| `linkMode` | Zotero's name | What the import does |
|---|---|---|
| 0 | `imported_file` | Copies `storage/<key>/<leaf>` into the record's directory and marks it managed; `organize()` moves it with the record. |
| 1 | `imported_url` | Copies the snapshot's entry file the same way. A snapshot is a directory, so the report names the file it copied and says its other assets were not. |
| 2 | `linked_file` | Records the file where it lies, unmanaged, at its absolute path and with its sha256; `organize()` never moves it. |
| 3 | `linked_url` | Creates no file and names the URL in the report. |
| 4 | `embedded_image` | Skips the bytes and reports the attachment once. |

An `attachments:<relative>` linked path resolves through the
`extensions.zotero.baseAttachmentPath` pref in Zotero's profile `prefs.js`; without a
pref that names it, or when the path leaves the base directory, the attachment is reported
and no path is invented. Modern Zotero keeps the profile apart from the data directory, so
pass `prefs_file` (the file or its profile folder); with none, `<data>/prefs.js` and then
`<data>/../prefs.js` are tried for the legacy layout. A stored file that is gone, an empty
stored path, a leaf containing a separator, a key outside Zotero's `[A-Z0-9]{8}` shape and
an unknown link mode are one report line each, so every other item still imports. Zotero's
own `.zotero*` files inside a storage directory are not attachments and are skipped. A
trashed attachment, and one under a trashed item or a note filed under one, stays skipped
with the rest of the trash.

The same bytes reach a record once: `attach()` compares the digest, so two attachment rows
that point at one file, or a second import of the same library, add no second copy. Two
different records each own their own copy; that is not a duplicate.

### Notes

A note is an item of its own in Zotero, and it arrives as a Markdown file on the record it
hangs on. The `note` column is converted whole with `markdownify`, so the wrapper `div`
Zotero keeps around the text costs nothing and the note's paragraphs, emphasis, `*` and
numbered lists, links and headings survive as Markdown. The `itemNotes.title` column is
never the source: Zotero stores the note's first 120 characters there for its own item list.

| Note | The file |
|---|---|
| The first note written | `<item key>-note.md` |
| The *n*-th note written | `<item key>-note-<n>.md` |

The name comes from the Zotero key of the item the note hangs on (the eight-character key
that also names its `storage/` folder), not from the citation key: a citation key is derived
and may be suffixed, so the same note would land under a different name on a second import.
The number counts the notes that became a file, so neither a trashed note nor one with no
text consumes one: the first note written is always `<item key>-note.md`, and a note whose
bytes repeat another's does not renumber the rest. A note with no text (the default note a
new one starts as, or whitespace alone) is never written as an empty file; it is named in
the report instead: `note NOTE0007: no text; skipped`.

The file is a managed attachment like a stored one, so `organize()` moves it with the
record, and the same bytes reach a record once: two notes with identical text yield one file
and a second import adds nothing. A note in Zotero's trash, and a note under a trashed item,
are not converted; a note that hangs on no item becomes a File record of its own, described
below. The converter, `markdownify`, is MIT-licensed like this package and declared as a
dependency.

### Stand-alone items

Zotero lets an attachment or a note stand alone: a PDF dragged straight into the library, a
note written without an item. Each one that yields a file becomes a **File record**, a
Reference of CSL type `document` whose title is the file's name and whose Attachment is the
file (ADR-0018). It is a record like any other: `find()` matches its title, `rename()`
renames it, `organize()` moves it with its file, and an exporter writes it.

| Stand-alone item | Title |
|---|---|
| A stored attachment (`linkMode` 0 or 1) | the leaf of `storage:<leaf>`, such as `paper.pdf` |
| A linked attachment (`linkMode` 2) | the last component of the path it lies at |
| A note | `<item key>-note.md`, the Markdown file it is attached as |

The attachment's `title` field is a description such as `Full Text PDF`, not its file name,
so the name always comes from the path. The record has no author and no year, so under the
default key pattern `{family}{year}` its empty normalized key becomes `anon`, made unique by
`ensure_unique`: the first File record is `anon`, the next `anona`, then `anonb`. Two stand-alone files that carry the same name share
a title, and deduplication matches titles, so the second folds into the first as a second
attachment instead of becoming a record of its own; its bytes are never lost, and
`organize()` keeps both. A stand-alone item that yields no file never becomes a file-less
record, because the file is what the record is: a URL-only attachment (`linkMode` 3) is
named in the report as `attachment <key>: URL only (<url>)` with no record, an embedded
image as `attachment <key>: embedded image skipped`, a stored or linked file that is gone
as `attachment <key>: file missing (<leaf>)` or `attachment <key>: linked file not found
(<path>)`, and a note with no text as `note <key>: no text; skipped`. A stand-alone item in
Zotero's trash is skipped and named in the report like any other trashed item.

`ImportReport.file_records` counts the File records an import created, apart from the
ordinary items: `added` still holds every record created, and `file_records` names the ones
that came from a stand-alone item. A File record that folded into a known record is in
`merged`, because this import created nothing.

### Collections

Zotero's filing survives the import. Each item arrives carrying the full slash-separated
path of every collection it is in, such as `Konferenzen` and `Konferenzen/2024`, and the
library stores them on the record's own `collections` field: not in a directory and not in
the citation data.

- **The full path, never a leaf.** `Konferenzen/2024` stays distinguishable from a
top-level `2024`; the segments come from `collections.parentCollectionID`, joined top first
with no leading or trailing slash.
- **Membership is not inherited.** An item in `Konferenzen/2024` carries exactly that path
and not `Konferenzen`; an item filed in both carries both, because Zotero stores both rows.
Every membership is kept, including the same name in a personal and a group library, which
the model does not namespace.
- **The trash is not filing.** A collection in Zotero's trash contributes no membership,
while the item's other memberships stay.
- **An empty collection creates nothing.** Only a `collectionItems` row yields a path, so a
collection holding no item is never invented as a record, a directory or a path.
- **File records carry their own.** A stand-alone attachment or note keeps the memberships
Zotero stored for it. A child attachment or note has none of its own (Zotero forbids them)
and reaches the record of the item it belongs to, which already carries that item's filing.

`import_source("zotero", collections="ignore")` drops every membership before the record is
accepted, for a one-off migration that does not want the filing; the report names each
record and how many memberships it dropped, such as `anon: 3 collections dropped`. The
switch is for a fresh import, not a purge: a second run leaves the collections an earlier
`"store"` run wrote, because a merge takes the union of both records.

Collections live only on the record. Nothing writes them into a Layout path, a CSL field,
BibTeX, RIS or any other export, and the read never writes a membership or a trash row back
into Zotero's database.

## What it reads from RDF

The reader maps the citation slice and leaves the rest of Zotero's RDF in the file:

| Zotero RDF | CSL |
|---|---|
| `dc:title`, or `z:displayTitle` when no title exists | `title` |
| `bib:authors` → `rdf:Seq` of `foaf:Person`, `foaf:surname` / `foaf:givenName` | `author` |
| `bib:editors`, `bib:translators` | `editor`, `translator` |
| `dc:date` or `dcterms:issued` | `issued`, at the precision the value carries |
| `dcterms:isPartOf` → `dc:title` | `container-title` |
| `prism:volume`, `prism:number` on the container | `volume`, `issue` |
| `bib:pages` | `page` |
| `dc:identifier` written as `DOI …`, `ISSN …` or `ISBN …` | `DOI`, `ISSN`, `ISBN` |
| `dc:identifier` → `dcterms:URI` → `rdf:value` | `URL` |
| `<z:itemType>` | CSL item type, see below |

A name keeps its family and given parts. A creator value that is already a literal is read
as `Family, Given` when it has a comma and as a literal name otherwise. A container
identifier is read from the journal or book the item is part of, and an item identifier
wins when both carry one. A book section is stepped through to its book, so the section
title does not replace the book title.

The item type is Zotero's own word: `journalArticle` becomes `article-journal`, `book`
becomes `book`, `bookSection` becomes `chapter`, `conferencePaper` becomes
`paper-conference`, `thesis` becomes `thesis`, `webpage` becomes `webpage`, and so on. An
item type the table does not know falls back to the item's RDF class, then to `article`.

## Dublin Core and Bibliontology

Zotero can also export the same library as unqualified Dublin Core or as Bibliontology
RDF. A document declares its vocabulary in the root element, and the reader chooses by
that declaration, not by the order the plugins were installed:

| Vocabulary | Declared by | Mapping |
|---|---|---|
| Unqualified Dublin Core | `xmlns:dc="http://purl.org/dc/elements/1.1/"` | `dc:title`, `dc:creator`, `dc:date`, `dc:identifier` |
| Bibliontology | `xmlns:bibo="http://purl.org/ontology/bibo/"` | `dcterms:title`, `bibo:authorList`, `dcterms:issued`, `dcterms:isPartOf` |

A Dublin Core creator written as `Family, Given` becomes a CSL name, `dc:date` becomes
`issued` at the precision it carries, and `DOI …`, `ISSN …`, `ISBN …` and a bare URL in
`dc:identifier` land in their fields. A Bibliontology item is typed by its BIBO class
(`bibo:AcademicArticle` is `article-journal`, `bibo:Book` is `book`), its author list is
read through the FOAF people it references, and an issue is stepped through to the journal
or book that holds it. A document that mixes vocabularies imports what it can and names
the properties it could not map, once per record.

## Attachments stay where they are

An attachment is a subject of the document, not a reference. Zotero writes it as
`<z:Attachment>` with `<z:itemType>attachment</z:itemType>`, a title and a `z:path`; the
parent item links to it with `link:link`. The importer names every attachment in the import
report, with its path when it has one, and creates no attachment, copies no file and adds
no second record. A foreign library's files must not become managed attachments here.

```
article.rdf: attachment not imported: Full Text PDF (files/4/oxygen.pdf)
```

Notes, tags, relations and collections are not imported either. They remain in the export
and are not turned into fields or attachments.

## Detection

The importer claims `.rdf` and `.xml`. `.rdf` is also BIBFRAME's suffix, so selection is by
declaration: a regex signature looks for the `rdf:RDF` root together with one of Zotero's
export namespace, unqualified Dublin Core or BIBO, and `sniff` repeats the check for a
document whose declaration sits in an unusual layout. A BIBFRAME document is left to the
BIBFRAME reader whichever plugin was installed first.

A file that is RDF but declares none of these vocabularies is refused with a report line
naming Zotero RDF; it is not parsed as an empty library and does not raise.

## Reading from text

`entries_from_text(text)` parses a document already in memory. It returns the same entries
and warnings as `load(path)`, with the warnings not prefixed by a file name.

```python
from pyrefman_zotero import entries_from_text

entries, warnings = entries_from_text(response.text)
```

## What it writes

`export_to(path, fmt="zotero-rdf")` writes one `rdf:RDF` document with one item subject
per reference, in library order. The document carries the vocabulary Zotero itself writes,
so a colleague can open it in Zotero, and this package's importer reads it back into the
same record:

| CSL | Zotero RDF |
|---|---|
| `title` | `dc:title` |
| `author`, `editor`, `translator` | `bib:authors` / `bib:editors` / `bib:translators`, an `rdf:Seq` of `foaf:Person` with `foaf:surname` and `foaf:givenName`, or `foaf:name` for a literal name |
| CSL item type | `z:itemType`, plus the Bibliontology class as the subject's RDF type |
| `issued` | `dc:date` as `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, at the record's precision |
| `container-title` | `dcterms:isPartOf` → a journal, book or other container with a `dc:title` |
| `volume`, `issue` | `prism:volume`, `prism:number` on the container |
| `page` | `bib:pages` |
| `DOI`, `ISBN`, `ISSN` | `dc:identifier` written as `DOI …`, `ISBN …` or `ISSN …` on the container, or on the item when it has none |
| `URL` | `dc:identifier` → `dcterms:URI` → `rdf:value` |
| `attachments` | `link:link` → a `z:Attachment` subject with its file name and `z:path` |

Only the citation slice the importer reads is written, so an export imports back into the
same record. A citation key is not written: Zotero RDF has no property for one, and the
importer derives a key from the record. An item with no attachments produces no
`link:link` and no attachment subject; when it has one, the importer names the attachment
in its report as it does for any Zotero file.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, the same reader every importer
of this tier uses: UTF-8, a byte-order mark, UTF-16 with or without one, and Windows-1252
all import the same way, and bad bytes never raise. The exporter writes UTF-8 and says so
in the document's XML declaration.

**Status: alpha.**
