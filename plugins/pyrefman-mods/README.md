# pyrefman-mods

Reads and writes [MODS](https://www.loc.gov/standards/mods/) records for
[pyrefman](https://github.com/Icntaann/pyrefman): a `pyrefman.importers` and
`pyrefman.exporters` entry point named `mods`. MODS is the metadata format repository
exports and library catalogues write.

```sh
pip install pyrefman pyrefman-mods
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("export.xml")
print(report.added, report.warnings)

manager.export_to("deposit.xml", fmt="mods")
```

One `<mods>` element is one reference; inside a `<modsCollection>` every `<mods>` becomes
its own reference, in document order. An empty `<mods>` yields nothing. A record without a
title is reported and skipped, as in EndNote and MEDLINE: a blank reference is worse than a
reported omission.

## What it reads

The importer maps a deliberately small subset and counts everything else in the import
report, so a record is usable without carrying the whole element universe:

| MODS | CSL | MODS | CSL |
|---|---|---|---|
| `titleInfo/title`, `subtitle` | `title`, joined with `": "` | `identifier type="doi"` | `DOI` |
| `name` personal (`namePart` family/given) | `author` | `identifier type="isbn"` | `ISBN` |
| `name` corporate | `author` as a literal | `identifier type="issn"` | `ISSN` |
| `name` with role `editor` | `editor` | `location/url` | `URL` |
| `typeOfResource`, `genre` | CSL type, see below | `abstract` | `abstract` |
| `originInfo/dateIssued` | `issued` | `language` | `language` |
| `originInfo/publisher` | `publisher` | `note` (all of them) | `note`, newline-joined |
| `originInfo/place/placeTerm` | `publisher-place` | `relatedItem type="host"` | container, see below |

A personal name keeps its `family` and `given` parts; a corporate name, a name part without
a type, or a name with no parts becomes a CSL literal. A name whose role is neither
`author`, `creator` nor `editor` is not guessed into an author — it is named in the report.
An empty `publisher` element is not a value: `publisher` is only set when the element
carries text, the same way `place` only sets `publisher-place` when a `placeTerm` does.

The genre literal decides the CSL type (`journalArticle` → `article-journal`,
`Conference Publication` → `paper-conference`, `book` → `book`, and so on), because the
`authority` attribute only says who coined the word. A specific `typeOfResource` decides
when the genre is unknown (`software, multimedia` → `software`, `still image` → `graphic`);
`text` is deliberately not mapped, because it covers a book and a paper alike. A record
with nothing else is `article`.

## Host items

`relatedItem type="host"` describes the journal, book or proceedings the record sits in, so
it becomes container information:

| Host part | CSL |
|---|---|
| `titleInfo/title` | `container-title` |
| `part/detail type="volume"/number` | `volume` |
| `part/detail type="issue"/number` | `issue` |
| `part/extent unit="page"` or `"pages"` `start`/`end` | `page`, as `"610-620"` |
| `identifier type="issn"` or `"isbn"` | `ISSN` or `ISBN` |
| `originInfo` publisher, place, date | `publisher`, `publisher-place`, `issued` |

A host value only fills a field the record does not describe itself. The host's genre
refines the record's type when the record has none: a periodical makes an
`article-journal`, a book a `chapter`, proceedings a `paper-conference`. The host is never
a second reference.

## What it writes

`export_to(path, fmt="mods")` writes one `<modsCollection>` with one `<mods>` per
reference, in library order — never one file per record. Only the elements the importer
reads are written, so the file imports back without a report line:

| CSL | MODS |
|---|---|
| `title` | `titleInfo/title` |
| `author`, `editor` | `name` with `namePart` family/given or a literal, and the role word |
| CSL item type | `genre` (or `typeOfResource` where no genre names it) |
| `issued` | `originInfo/dateIssued`, at the record's precision |
| `publisher`, `publisher-place` | `originInfo/publisher`, `place/placeTerm` |
| `DOI`, `ISBN`, `ISSN` | `identifier type="doi"`, `"isbn"`, `"issn"` |
| `URL` | `location/url` |
| `abstract`, `language`, `note` | `abstract`, `languageTerm type="text"`, one `note` per line |
| `container-title`, `volume`, `issue`, `page` | `relatedItem type="host"`, see above |

The round trip keeps titles, names, dates, identifiers and the host item. A citation key
is not written: MODS has no element the importer maps for one, and an `identifier` of an
unknown kind would only add a report line. The importer derives a key from the record, as
it does for any foreign MODS file.

## What it does not read

Every element outside the table is ignored and counted once per file, not once per
occurrence: a collection with twenty `<subject>` elements reports `subject (20)` in one
line. The same applies to a qualifier the importer declines to guess, such as
`titleInfo (type=alternative)`, `relatedItem (type=series)`, `name (role=translator)` or
`identifier (type=citekey)`. The record imports anyway; nothing raises for the content.

A file that is not well-formed XML, a file with no `<mods>` element and an empty `<mods>`
are report lines too — the import continues with the next file. A record that carries no
`titleInfo/title` is reported as `no title; skipped` and is not imported, whatever else it
contains.

## Reading from text

`entries_from_text(text)` parses a document that is already in memory without writing a
temporary file. It returns the same entries and warnings as `load(path)`, with the warnings
not prefixed by a file name.

```python
from pyrefman_mods import entries_from_text

entries, warnings = entries_from_text(response.text)
```

## Detection

MODS and the other XML formats share `.xml`, so the root element decides: the importer
declares `mods` and `modsCollection` as XML-root signatures, and detection ranks the root
element above a regex or a prefix. A file whose root is `records` (EndNote) or `collection`
(MARCXML) is left to that format's importer, whichever order the plugins are installed in.

Namespaces are not matched: a default `http://www.loc.gov/mods/v3` and a file that binds
the same namespace to a `mods:` prefix read the same way.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, the same reader every importer
of this tier uses: UTF-8, a byte-order mark, UTF-16 with or without one, and Windows-1252
all import the same way, and bad bytes never raise.

**Status: alpha.**
