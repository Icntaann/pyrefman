# pyrefman-medline

Imports PubMed exports for [pyrefman](https://github.com/Icntaann/pyrefman): a
`pyrefman.importers` entry point named `medline` that reads both the tagged `.nbib` file and
PubMed XML. The two variants describe the same work, so they are one package rather than
two tools.

```sh
pip install pyrefman pyrefman-medline
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("pubmed.nbib")
print(report.added, report.warnings)
```

## What it reads

The file's content decides the parser; the extension does not. A document whose first
element is XML is read as PubMed XML, anything else as the tagged MEDLINE format. That is
why a `.nbib` export renamed `.xml`, and the other way round, still import — and why
`fmt="medline"` works on a file with no useful suffix at all.

### Tagged MEDLINE (`.nbib`)

A record is a run of `TAG- value` lines. The tag is two to four upper-case characters
followed by `- `; a line indented under it continues its value, which is how PubMed wraps a
long title or abstract. A blank line separates records, and so does a new `PMID` line —
real exports use both. A line that is neither a tag nor an indented continuation is
ignored, so a stray sentence between records costs nothing.

The records it maps:

| MEDLINE | CSL | MEDLINE | CSL |
|---|---|---|---|
| `TI` | `title` | `VI` | `volume` |
| `AB` | `abstract` | `IP` | `issue` |
| `FAU`, `AU` | `author` | `PG` | `page` |
| `JT` | `container-title` | `DP` | `issued` |
| `TA` | `container-title-short` | `LID`, `AID` ([doi]) | `DOI` |
| `PT` | item type | `PMID` | `custom.refman.identifiers.pmid` |

`FAU` (the full name) wins over `AU` (the abbreviated one) when a record has both. A name
is `Family, Given[, Suffix]`; an `AU` such as `Long V` is read as family `Long`, given
`V`, and a name without a comma is kept whole as the family name.

`DP` fills `issued`. `SO` (`Adv Biomed Res. 2016;5:67.`) is a known tag but deliberately
not mapped: it repeats the journal, volume, issue and pages that `TA`, `JT`, `VI`, `IP`
and `PG` already carry, so reading it would only duplicate fields. Because it is known, it
is not named as unmapped.

Repeated `AB` values become paragraphs of one abstract; repeated `TI` values are joined
with a space. A DOI is taken from `LID`/`AID` only when the value carries the `[doi]`
marker or the `doi:` prefix, so a PII is not mistaken for one. A date is read in the forms
PubMed writes — `2016`, `2016 Apr 19`, `2010 06` — and a month or day is taken only when
the next token really is one.

`Journal Article` imports as `article-journal`, `Book` as `book` and `Technical Report` as
`report`; every other publication type keeps `article-journal`.

### PubMed XML

One entry per `PubmedArticle` under a `PubmedArticleSet` (a bare `PubmedArticle` root is
read too). The elements mapped:

| XML | CSL |
|---|---|
| `Article/ArticleTitle` | `title` |
| `Article/AuthorList/Author` (`LastName`, `ForeName`/`Initials`, `Suffix`, `CollectiveName`) | `author` |
| `Journal/Title` | `container-title` |
| `MedlineJournalInfo/MedlineTA`, else `Journal/ISOAbbreviation` | `container-title-short` |
| `Journal/JournalIssue/Volume`, `Issue` | `volume`, `issue` |
| `Article/Pagination/MedlinePgn` | `page` |
| `Journal/JournalIssue/PubDate` (`Year`, `Month`, `Day`, `MedlineDate`) | `issued` |
| `Article/ArticleDate`, when there is no `PubDate` | `issued` |
| `Article/Abstract/AbstractText` | `abstract` |
| `ELocationID[@EIdType="doi"]`, else `ArticleIdList/ArticleId[@IdType="doi"]` | `DOI` |
| `MedlineCitation/PMID`, else the pubmed `ArticleId` | `custom.refman.identifiers.pmid` |

A `CollectiveName` becomes a CSL literal name. Repeated `AbstractText` elements become
paragraphs of one abstract, separated by a newline. Element names are matched without their
namespace, so a namespaced PubMed document reads the same way. When the journal issue
carries no `PubDate`, an `ArticleDate` supplies the date instead.

## What it does not map

MeSH headings and the rest of PubMed's clinical metadata are out of scope: `MH` and the
other clinical tags in a `.nbib` file, and `MeshHeadingList`, `ChemicalList`, `GrantList`,
`KeywordList` and their siblings in XML. Any other tag or element the importer does not
read is treated the same way. All of them are named **once per file** in the import report
— not once per record — so a thousand-record export says what it carried without burying
the citation warnings.

A record without a title is named in the report and not imported; a blank reference is
worse than a reported omission. An unknown tag or element is never raised about: the rest
of the record still imports. A malformed XML document becomes a report line, and the file
is skipped.

PubMed writes no citation key, so the manager derives one.

## Reading from text

`entries_from_text(text)` parses a document that is already in memory — a response body, a
string handed over by another tool — without writing a temporary file. It returns the same
entries and warnings as `load(path)`, with the warnings not prefixed by a file name.

```python
from pyrefman_medline import entries_from_text

entries, warnings = entries_from_text(response.text)
```

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, the same reader every importer
uses: UTF-8, a byte-order mark, UTF-16 with or without one, and Windows-1252 all import the
same way, and bad bytes never raise.

## Detection

The importer claims `.nbib` and `.xml`. Because four formats share `.xml`, it also declares
two signatures: a line-start regex on a `PMID-` tag line and the `PubmedArticleSet` XML
root. A file is therefore claimed by its content, not by installation order, and
`fmt="medline"` selects it when the suffix lies.

**Status: alpha.**
