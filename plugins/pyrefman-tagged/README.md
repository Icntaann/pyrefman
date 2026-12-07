# pyrefman-tagged

Imports tagged plain-text reference exports for
[pyrefman](https://github.com/Icntaann/pyrefman). The formats in this family share a shape —
`Tag value` lines and a blank line or end tag between records — so they share one parser;
each format is a dialect table. This package ships the ISI / Web of Science, RefWorks
Tagged and Refer / BibIX dialects under the `pyrefman.importers` entry points named `isi`,
`refworks` and `refer`.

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

`RT` values map onto CSL types through the translator's own type table — `Journal Article`,
`Book, Whole`, `Book, Section`, `Conference Proceedings`, `Dissertation`, `Report`, `Web
Page` and the rest. A value the table does not know imports as `article` and adds a report
line naming it, so a new RefWorks type is visible instead of silent.

## Refer / BibIX

A Refer export is a run of `%X value` lines: `%0` names the item type, a blank line starts
the next record, and a line that is not a tag continues the value above it.

| Refer tag | CSL | Refer tag | CSL |
|---|---|---|---|
| `%0` | item type | `%D` | `issued` |
| `%A` | `author` | `%V` | `volume` |
| `%T` | `title` | `%N` | `issue` |
| `%J`, `%B` | `container-title` | `%P` | `page` |
| `%R` | `DOI` | `%U` | `URL` |
| `%K` | `keyword` | `%X` | `abstract` |

`%0` names map onto CSL types (`Book` → `book`, `Book Section` → `chapter`, `Conference
Paper` → `paper-conference`, and so on); an unknown name imports as `article` with a report
line naming it.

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

The ISI importer claims `.txt` and `.isi` and declares two signatures — the literal
`FN ISI Export Format` banner and a line-start `PT` tag. The Refer importer claims `.txt`
and declares the literal `%0 ` type line before a line-start percent tag, so its prefix
outranks EndNote's `%0` regex. A text file is therefore claimed by its content rather than
by installation order, and `fmt="isi"` or `fmt="refer"` selects the importer when the
suffix lies.

The RefWorks importer claims `.txt` with a line-start `RT` tag. With both installed, an ISI
file is claimed by `FN`/`PT` and a RefWorks file by `RT`; `fmt="refworks"` selects it
explicitly.

`entries_from_text(text)` parses a document already in memory and returns the same entries
and warnings as `load(path)`, without the file-name prefix. Each module provides its own:
`pyrefman_tagged.entries_from_text` for ISI and
`pyrefman_tagged.refworks.entries_from_text` for RefWorks.

**Status: alpha.**
