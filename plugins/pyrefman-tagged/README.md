# pyrefman-tagged

Imports tagged plain-text reference exports for
[pyrefman](https://github.com/Icntaann/pyrefman). The formats in this family share a shape —
`Tag value` lines and a blank line or end tag between records — so they share one parser;
each format is a dialect table. This package ships the ISI / Web of Science dialect under the
`pyrefman.importers` entry point named `isi`, and the RefWorks Tagged dialect under
`refworks`.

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

## RefWorks Tagged

A RefWorks export opens each record with `RT` and separates records with a blank line. Tags
are two upper-case characters, and `A1` is the primary author while `A2` is the secondary
author, imported as the CSL editor.

| RefWorks tag | CSL | RefWorks tag | CSL |
|---|---|---|---|
| `RT` | item type | `YR`, `FD` | `issued` |
| `A1` | `author` | `VO` | `volume` |
| `A2` | `editor` | `IS` | `issue` |
| `T1` | `title` | `SP` + `OP` | `page` |
| `T2`, `JF` | `container-title` | `DO` | `DOI` |
| `JO` | `container-title-short` | `UL` | `URL` |
| `AB` | `abstract` | `K1` | `keyword` |
| `PB`, `PP` | publisher, place | `SN`, `LA` | ISSN, language |

`RT` values map onto CSL types through the translator's own type table — `Journal Article`,
`Book, Whole`, `Book, Section`, `Conference Proceedings`, `Dissertation`, `Report`, `Web
Page` and the rest. A value the table does not know imports as `article` and adds a report
line naming it, so a new RefWorks type is visible instead of silent.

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
`FN ISI Export Format` banner and a line-start `PT` tag. A text file is therefore claimed
by its content rather than by installation order, and `fmt="isi"` selects the importer when
the suffix lies.

The RefWorks importer claims `.txt` with a line-start `RT` tag. With both installed, an ISI
file is claimed by `FN`/`PT` and a RefWorks file by `RT`; `fmt="refworks"` selects it
explicitly.

`entries_from_text(text)` parses a document already in memory and returns the same entries
and warnings as `load(path)`, without the file-name prefix. Each module provides its own:
`pyrefman_tagged.entries_from_text` for ISI and
`pyrefman_tagged.refworks.entries_from_text` for RefWorks.

**Status: alpha.**
