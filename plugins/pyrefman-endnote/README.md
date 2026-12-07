# pyrefman-endnote

Reads and writes EndNote exports for [pyrefman](https://github.com/Icntaann/pyrefman): an
importer under `pyrefman.importers` and an exporter under `pyrefman.exporters`, both named
`endnote`. Both the XML form and the older percent-tagged form are read; the exporter writes
the XML form. This is the format EndNote, Bookends and a few library tools write when a
colleague sends a whole library as one file.

```sh
pip install pyrefman pyrefman-endnote
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("EndNote Library.xml")
print(report.added, report.warnings)

manager.export_to("EndNote Library.xml", fmt="endnote")
```

Both forms go through the same entry point, so a `.enw` file needs no other call:

```python
report = manager.import_from("older-export.enw")
```

`entries_from_text()` parses EndNote XML or tagged text that is already in memory — for a
resolver that received it over HTTP instead of from a file. It picks the form from the
content, exactly as `load()` does.

## What it reads

An EndNote XML export is `<xml><records>` with one `<record>` per reference. Every record
that carries a title becomes a reference; the type comes from `<ref-type>`, preferring its
`name` and falling back to its number, and a name this reader does not know is named in the
report.

The values are read recursively, because every producer wraps them differently: Bookends
and EndNote put the text inside `<style face="normal" size="100%">`, JabRef writes it bare.
Whitespace inside a value collapses to one space, so a value wrapped over several source
lines arrives as one line.

| EndNote XML | CSL |
|---|---|
| `<titles><title>` | `title` |
| `<contributors><authors><author>` | `author` |
| `<contributors><secondary-authors><author>` | `editor` |
| `<titles><secondary-title>`, `<alt-title>`, `<periodical><full-title>` | `container-title` |
| `<volume>` | `volume` |
| `<issue>`, `<number>` | `issue` |
| `<pages>` | `page` |
| `<dates><year>` | `issued` |
| `<publisher>` | `publisher` |
| `<pub-location>` | `publisher-place` |
| `<electronic-resource-num>` | `DOI` |
| `<urls>` | `URL` |
| `<abstract>` | `abstract` |
| `<keywords><keyword>` | `keyword` |
| `<isbn>` | `ISBN` |
| `<label>` | the citation key |

`secondary-title` is the journal or book the work sits in; `alt-title` fills in only when
`secondary-title` is absent, and `<periodical><full-title>` is the last fallback. Repeated
keywords are joined with `", "`. `<isbn>` also carries the ISSN of an article, as EndNote
does not separate the two, and the value is kept whole. `<label>` is EndNote's label slot,
which EndNote users write citation keys into; a value that cannot be a citation key costs the
key and the manager derives one, with a report line.

A pub date (`<dates><pub-dates><date>`, for example `Mar 3`) is kept beside the year in the
record's own `custom.refman.date` slot instead of being folded into `issued`: the year is
what CSL cites, and the finer date is not thrown away.

## Tagged text (`.enw`)

Older EndNote setups write one `%0` line per record and one `%X value` line per field.
There is no blank-line separator: a new `%0` starts the next record, a field runs to the
next tag line, and the last line may end without a newline. A repeated `%A` collects every
author, a repeated `%J` keeps the first value as the container title, and a repeated `%R`
the last; a `doi:` prefix on `%R` is stripped.

| EndNote tag | CSL |
|---|---|
| `%0` | the item type |
| `%A` | `author` |
| `%T` | `title` |
| `%J` | `container-title` |
| `%D` | `issued` (and the raw value in `custom.refman.date`) |
| `%V` | `volume` |
| `%N` | `issue` |
| `%P` | `page` |
| `%R` | `DOI` |
| `%U` | `URL` |
| `%K` | `keyword` |
| `%X` | `abstract` |
| `%I` | `publisher` |
| `%C` | `publisher-place` |

`%0` names are matched case-insensitively against EndNote's record types (`Journal Article`,
`Book`, `Book Section`, `Edited Book`, `Conference`, `Report`, `Review`, `Thesis`, ...); an
unknown name imports as `article` with a report line. A record without a title, and one that
carries no tag beside `%0`, are reported and not created — the same threshold as the XML
reader. A record without `%0` is reported too.

## What it writes

`export_to("library.xml", fmt="endnote")` writes one `<record>` per reference under
`<xml><records>`, using only the elements this reader maps. An exported file therefore
imports back through this package without a report line; that round trip is what proves the
mapping.

| CSL | EndNote XML |
|---|---|
| `title` | `<titles><title>` |
| `author` | `<contributors><authors><author>` |
| `editor` | `<contributors><secondary-authors><author>` |
| `container-title` | `<titles><secondary-title>` |
| `volume` | `<volume>` |
| `issue` | `<number>` |
| `page` | `<pages>` |
| the `issued` year | `<dates><year>` |
| `publisher` | `<publisher>` |
| `publisher-place` | `<pub-location>` |
| `DOI` | `<electronic-resource-num>` |
| `URL` | `<urls><related-urls><url>` |
| `abstract` | `<abstract>` |
| `keyword` | one `<keywords><keyword>` per keyword |
| `ISBN` | `<isbn>` |
| the citation key | `<label>` |

A name with a family name is written `Family, Given` (and `Family,` alone without a given
name), a literal name bare, the two shapes the importer reads back. The record type becomes
the EndNote `ref-type` name and number that map to it — `Journal Article`, `Book`, `Book
Section`, `Conference Paper`, `Thesis`, `Report`, `Web Page`, `Dataset`, `Artwork` and the
rest of the named types. A CSL type EndNote has no name for is written as `Generic`, which
reads back as `article`: the alternative would be a type name this reader does not know and a
report line on every re-import. Only the issued year is written; a finer pub date has no slot
this reader restores into `issued`, so it is not invented.

## What it reports

- A record without a title is skipped with its position in the file (`record 3: no title`)
  instead of becoming an empty reference.
- Elements outside the table are named together in one line per file (`unmapped element(s):
  auth-address, call-num`), not once per element and record. The export's bookkeeping
  (`database`, `source-app`, `rec-number`, `foreign-keys`) is not bibliographic and stays
  silent. In tagged text, tags outside the table (`%7`, `%@`, `%B`, ...) are named once the
  same way, and a record without `%0`, a record with only `%0`, and a record without a title
  are each reported with their position.
- A file whose root is not `<xml><records>` is reported as such; a foreign `<xml>` document
  does not import as an empty EndNote library. Malformed XML and an unreadable file are
  report lines, never exceptions.

PDF and text links are attachments rather than the work's URL, so they are not imported;
the related and web URLs are.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`: UTF-8, a byte-order mark,
UTF-16 with or without one, and Windows-1252 all import, and bad bytes never raise.

## Detection

The importer declares an `xml` root signature and a line-start `%0`, so a contested `.xml`
or `.enw` file is claimed by its content and not by registration order. `.xml` carries
EndNote, MODS, CFF and MARCXML; the root tells them apart. A tagged file is claimed by its
first record-type line, and a file whose head matches neither is skipped with a note.

**Status: alpha.**
