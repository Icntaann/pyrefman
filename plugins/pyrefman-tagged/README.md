# pyrefman-tagged

Imports tagged plain-text reference exports for
[pyrefman](https://github.com/Icntaann/pyrefman). The formats in this family share a shape —
`Tag value` lines and a blank line or end tag between records — so they share one parser;
each format is a dialect table. This package carries the ISI / Web of Science and Ovid
Tagged dialects under the `pyrefman.importers` entry points named `isi` and `ovid`.

```sh
pip install pyrefman pyrefman-tagged
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("savedrecs.txt")
print(report.added, report.warnings)
```

## What it reads

A Web of Science, INSPEC or MEDLINE-branded ISI export is a run of `XX value` lines. `PT`
opens a record, `ER` closes it, and a line indented by three spaces continues the value
above it. `FN` and `VR` form the file banner and `EF` ends the file; all three are
bookkeeping and are not reported.

| ISI tag | CSL | ISI tag | CSL |
|---|---|---|---|
| `PT`, `TY`, `DT` | item type | `PY`, `PD` | `issued` |
| `AU` | `author` | `VL` | `volume` |
| `TI` | `title` | `IS` | `issue` |
| `SO`, `JA` | `container-title` | `BP`/`BR`/`SP` + `EP`, `PS`/`AR` | `page` |
| `JI`, `J9` | `container-title-short` | `DI`, `DO` | `DOI` |
| `AB` | `abstract` | `UT` | `custom.refman.identifiers.wos` |
| `KW`, `DE`, `ID` | `keyword` | `LA`, `SN`, `PU`, `PI` | language, ISSN, publisher, place |

An author line is one name, and a line may list several names separated by semicolons.
`Brown, J.M.` reads as family `Brown`, given `J.M.`; `James Marc Brown` reads as given
`James Marc`, family `Brown`. A page range already written as one (`PS`) wins over a
`BP`/`EP` pair. The DOI also comes from a bracketed identifier in `ID` when no `DI` is
present.

### Ovid Tagged (`.txt`)

An Ovid export starts each record with a `<1337>` header and writes one field name per
line, its value indented below. `Publication Type` names the item type and `Source` packs
the journal, volume, issue, pages and year into one line; those are split into their CSL
fields. The accession number is stored in `custom.refman.identifiers.ovid`, a bracketed
type suffix such as `[Review]` is not part of the title, and a trailing affiliation marker
(`Jakob 1`) is not part of an author's name.

| Ovid field | CSL | Ovid field | CSL |
|---|---|---|---|
| `Publication Type` | item type | `Year` | `issued` |
| `Author` | `author` | `Volume` | `volume` |
| `Title`, `Chapter Title` | `title` | `Issue` | `issue` |
| `Source` | `container-title` | `Pages` | `page` |
| `DOI Number` | `DOI` | `Accession Number` | `custom.refman.identifiers.ovid` |
| `Abstract`, `Author Keywords` | abstract, keyword | `ISSN`, `Language` | ISSN, language |

## What it reports

- A record without a title is skipped with its position (`record 3: no title`) instead of
  becoming an empty reference.
- A tag outside the table is named once per file (`unmapped ISI tag(s) not imported: XY`),
  not once per record, so a large export says what it carried without burying the
  citation warnings.
- An empty file, an unreadable file and a document with no records become report lines,
  never exceptions.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, the reader every importer
uses: UTF-8, a byte-order mark, UTF-16 with or without one, and Windows-1252 all import,
and bad bytes never raise.

## Detection

The importer claims `.txt` and `.isi` and declares two signatures — the literal
`FN ISI Export Format` banner and a line-start `PT` tag. The Ovid importer claims `.txt`
and declares a `<n>` record header followed by a `Title` field. A text file is therefore
claimed by its content rather than by installation order, and `fmt="isi"` or `fmt="ovid"`
selects an importer when the suffix lies or two dialects are plausible.

`entries_from_text(text)` parses a document already in memory and returns the same entries
and warnings as `load(path)`, without the file-name prefix.

**Status: alpha.**
