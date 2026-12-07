# pyrefman-endnote

Reads and writes EndNote XML exports for [pyrefman](https://github.com/Icntaann/pyrefman):
a `pyrefman.importers` entry point and a `pyrefman.exporters` entry point, both named
`endnote`. This is the format EndNote, Bookends and a few library tools write when a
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
  silent.
- A file whose root is not `<xml><records>` is reported as such; a foreign `<xml>` document
  does not import as an empty EndNote library. Malformed XML and an unreadable file are
  report lines, never exceptions.

PDF and text links are attachments rather than the work's URL, so they are not imported;
the related and web URLs are.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`: UTF-8, a byte-order mark,
UTF-16 with or without one, and Windows-1252 all import, and bad bytes never raise.

## Detection

The importer declares an `xml` root signature, so a contested `.xml` file is claimed by its
content and not by registration order. `.xml` carries EndNote, MODS, CFF and MARCXML; the
root tells them apart, and a file whose root is empty or unreadable is skipped with a note.

**Status: alpha.**
