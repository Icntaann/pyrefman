# pyrefman-marc

Reads MARCXML for [pyrefman](https://github.com/Icntaann/pyrefman): a
`pyrefman.importers` entry point named `marc`. This is what a library catalogue hands out
when it exports a record as XML.

```sh
pip install pyrefman pyrefman-marc
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("~/Library")
report = manager.import_from("dnb.xml")
print(report.added, report.warnings)

report = manager.import_from("export.dat", fmt="marc")
```

## What it reads

One entry per MARC record, whether the file is a `collection`, a single bare `record`, or
a catalogue's SRU answer (`searchRetrieveResponse` with `zs:recordData` holding the record).
Namespaced records (`marc:record` / `xmlns="http://www.loc.gov/MARC21/slim"`) and records
without any namespace declaration are read the same way.

The fields it maps:

| MARC | CSL |
|---|---|
| `245 $a`, `$b` | `title` (`"Main title: subtitle"`) |
| `245 $c` | `note` |
| `100 $a`, `700 $a` | `author` (`"Family, Given"`; a name without a comma is a literal) |
| `260 $a`/`$b`/`$c`, `264 ind2=1` `$a`/`$b`/`$c` | `publisher-place`, `publisher`, `issued` |
| `020 $a`, `$9` | `ISBN` |
| `022 $a` | `ISSN` |
| `773 $t`, `$x`, `$g` | `container-title`, `ISSN`, `page` |
| `856 $u` | `URL` |
| `520 $a` | `abstract` |
| `041 $a`, `008`/35-37 | `language` |
| `008` positions 7-10, `leader` position 7 | `issued` fallback, item type |

A `773` host item is container information, never a second record: a journal article is one
entry whose `container-title` is the journal. A `264` with `ind2=4` is a copyright statement
and never supplies the year; the publication statement or `008` does.

An ISBN-13 wins over an ISBN-10 whatever their order. A date is the first `$c` that yields a
year, and `leader` position 7 decides a `book` from an `article`/`chapter` when no host item
does. Language codes are the MARC three-letter codes; the common ones are narrowed to their
two-letter CSL form and any other code is kept as written. A `008` shorter than MARC's fixed
40 characters, as the DNB fixtures are, still yields its language when it carries a known code.
Only the first `041 $a` becomes CSL's `language`; further codes have no field of their own
and are named in the report once for the record.

A `773 $g` page range is read with either a single hyphen or MARC's double hyphen, so
`pages 447--473` keeps both ends as `447-473`.

A tag outside the table is named once per record in the report, not once per occurrence; a
control field other than `008` (`001`, `003`, `005`, `007`) is named the same way, because
its value is read but not mapped. A record without a `245 $a` is reported and skipped rather
than imported blank. A file that is not XML, or holds no MARC record, is reported too;
nothing raises.

## What it deliberately does not do

Import only, in this release: there is no MARCXML exporter. Binary MARC and MAB2 are out of
scope, and so is the rest of the MARC element universe: `leader`, `008` and the tags in the
table above are read, everything else is named in the report. DOI (`024`) and notes (`500`,
`505`) are not mapped.

## Reading from text

`entries_from_text(text)` parses a document that is already in memory without writing a
temporary file. It returns the same entries and warnings as `load(path)`, with the warnings
not prefixed by a file name.

```python
from pyrefman_marc import entries_from_text

entries, warnings = entries_from_text(response.text)
```

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, so UTF-8, a byte-order mark,
UTF-16 with or without one and Windows-1252 all import the same way, and bad bytes never
raise.

## Detection

`.xml` is shared by several formats, so the importer declares the XML roots `collection` and
`record`. Catalogue SRU answers start with `searchRetrieveResponse` instead, which no root
signature names; a `sniff` recognises that envelope, so the file still reaches this importer
when another `.xml` importer is installed beside it.

**Status: alpha.**
