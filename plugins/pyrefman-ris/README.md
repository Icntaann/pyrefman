# pyrefman-ris

Reads and writes RIS for [pyrefman](https://github.com/Icntaann/pyrefman): a
`pyrefman.importers` entry point and a `pyrefman.exporters` entry point, both named `ris`.
This is what library catalogues, Scopus, Web of Science and publisher sites hand out.

```sh
pip install pyrefman pyrefman-ris
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("export.ris")
print(report.added, report.warnings)

manager.export_to("share.ris", fmt="ris")
```

## What it reads

One record per `TY  - ` … `ER  - ` block. A wrapped line — a tag line's continuation — is
folded into the value above it, which is how an export wraps a long abstract.

The record type becomes its nearest CSL item type: `JOUR` is `article-journal`, `BOOK`,
`CHAP` is `chapter`, `CONF` and `CPAPER` are `paper-conference`, `THES` is `thesis`, `RPRT`
is `report`, and `GEN` is `article`. Any other type is imported as `article` too, and
named in the report rather than dropped.

The tags it maps:

| RIS | CSL | RIS | CSL |
|---|---|---|---|
| `AU`, `A1` | `author` | `VL` | `volume` |
| `A2`, `ED` | `editor` | `IS` | `issue` |
| `TI`, `T1` | `title` | `SP`, `EP` | `page` |
| `JO`, `JF`, `JA`, `T2` | `container-title` | `DO` | `DOI` |
| `T3` | `collection-title` | `UR` | `URL` |
| `PB` | `publisher` | `AB` | `abstract` |
| `CY`, `AD` | `publisher-place` | `KW` | `keyword` |
| `Y1`, `PY`, `DA` | `issued` | `N1` | `note` |

A field takes the first of its tags that the block actually has, so a catalogue's `T2` and
a hand-written `JF` do not fight over the container title. Repeated `KW` tags are joined
with `", "`; repeated `N1` tags are joined with a newline. `SP` and `EP` become one page
string, `"2309-2327"`. A date is read in the forms catalogues emit — `2020`, `2020///`,
`2020/05//`, `2020/05/01/` — and a missing or zero month or day is left out rather than
written as `0`.

A tag outside the table is named in the report and the rest of the record is still
imported. A block without a `TY` line costs only itself; the file's other records are
unaffected. RIS has no citation key, so the manager derives one.

## What it writes

One `TY  - ` … `ER  - ` block per record, in the order the library lists them. The type is
mapped back through the same table the importer reads: `article-journal` is `JOUR`, `book`
is `BOOK`, `chapter` is `CHAP`, `paper-conference` is `CONF`, `thesis` is `THES`, `report`
is `RPRT`, and `article` is `GEN`. A CSL type RIS has no counterpart for is written as
`GEN` rather than dropped.

A block carries `AU` per author — `Family, Given`, or a literal for a corporate author —
then `TI`, `T2` for the container, `PY`, `VL`, `IS`, `SP`/`EP`, `DO`, `UR`, `AB` and `KW`.
A field the record does not have is omitted, never written as an empty tag. A page range is
split at its hyphen, and a single page is written as `SP` only. A date keeps the parts it
has: `2020`, `2020/05/` or `2020/05/01/`. The `keyword` string is written as one `KW` line
and imports back joined the same way.

RIS has no quoting and no escaping, so a value that would break the line format is
rewritten rather than truncated: a newline becomes a space, and a tag-like run inside a
value is spaced differently (`ER  - ` becomes `ER - `). Every word of the original survives.

Export then import returns the same type, year, container title and pages, and the same
title, authors, volume, issue, DOI, URL, abstract and keywords wherever the record had them.

## What it deliberately does not do

The exporter writes the catalogue tags above, not every field a record may hold: editor,
publisher, place and notes stay in the library. There is no Zotero RIS extension, no site
scraper, and no attempt at tags or record types beyond what catalogues actually emit. An
unmapped tag is reported on import, not guessed into a field.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, the same reader BibTeX uses:
UTF-8, a byte-order mark, UTF-16 with or without one, and Windows-1252 all import the same
way, and bad bytes never raise. The exporter writes UTF-8.

## Detection

The importer declares a line-start signature on `TY  - `, so a `.ris` file is claimed by its
content and not by registration order.

## Text, not only files

`entries_from_text()` parses RIS that is already in memory — for a caller that received it
over HTTP instead of from disk.

**Status: alpha.**
