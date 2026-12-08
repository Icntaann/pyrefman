# pyrefman-bibtex

Reads BibTeX and BibLaTeX, writes BibLaTeX, for [pyrefman](https://github.com/Icntaann/pyrefman):
one `pyrefman.importers` entry point and one `pyrefman.exporters` entry point, both named
`bibtex`.

```sh
pip install pyrefman pyrefman-bibtex
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
manager.import_from("references.bib")  # folded by identifier, then by title
manager.export_to("export.bib")
```

## What it reads

`@article`, `@book`, `@inproceedings` and the rest map onto CSL types; a type BibTeX has no
name for is imported as `article` with a warning in the report. Fields land where CSL has a
slot and are dropped where it does not — never renamed to something invented.

BibLaTeX is read by the same importer, so a file may mix both dialects and needs no flag or
per-entry choice. Its extra types keep their meaning: `@online`, `@software`, `@report` and
`@thesis` become `webpage`, `software`, `report` and `thesis`. Its field spellings are
accepted beside the BibTeX ones:

- `journaltitle` is the container title, and `location` is the publisher place.
- `date` becomes the issued date, from `YYYY`, `YYYY-MM` or `YYYY-MM-DD`; `urldate` becomes
  the accessed date.
- `eprint` and `eprinttype` become a URL and a note: an arXiv identifier becomes
  `https://arxiv.org/abs/<id>`, and another archive is named in the note.
- `version`, `shorttitle` (`title-short`), `subtitle` (joined to the title) and `pagetotal`
  (`number-of-pages`) land in their CSL slots; `institution` is a publisher.

Where both dialects name the same slot, the BibTeX field wins: an entry carrying both
`address` and `location` keeps the `address`. The record does not remember which dialect an
entry arrived in.

A file's encoding is whatever the tool that wrote it used: UTF-8, UTF-8 with a BOM, UTF-16
(JabRef), or Windows-1252 for older collections. A block that does not parse is reported
with its line number and skipped, so one broken entry does not cost the file.

## What it writes

BibLaTeX. Every reference becomes an entry under its current citation key, and the
fields go out under their BibLaTeX spellings:

- `@online`, `@software`, `@report` and `@thesis` keep the names BibLaTeX gives them; a
  CSL type with no BibLaTeX counterpart is written as `@misc` rather than dropped.
- A journal container is `journaltitle`; any other container — a chapter's book, a
  proceedings — is `booktitle`.
- `date` carries the issued date with the precision the record has (`2020`, `2020-05`
  or `2020-05-01`), and `urldate` carries the accessed date.
- `location` is the publisher place, `pages` the page range, `number` the issue;
  `version`, `doi`, `url`, `edition`, `series`, `pagetotal`, `shorttitle` and the rest
  of the plain-string fields use their BibLaTeX names too.
- `title`, `author` and `editor` keep their structured handling.

Two things do not come back as they went in, because the record does not keep what a
lossless reverse would need. `subtitle` is folded into the title on import, so export
writes one `title`; `eprint` is turned into a `url` and a `note` on import, so export
writes those and not `eprint`. Inventing a split or an identifier back from the stored
value would be guessing.

Both directions read the same table: one declaration per field and per entry type says
which spellings the importer accepts and which single spelling the exporter writes, so
the two cannot drift apart.

## What it deliberately does not do

No `@string` expansion beyond what `bibtexparser` provides, no `.bib`-file watching, no
LaTeX-to-Unicode conversion beyond the parser's own decoding. Cross-file `crossref` fields
are read as they come and not followed.

## Text, not only files

`entries_from_text()` parses BibTeX that is already in memory. A resolver that receives
BibTeX — DOI content negotiation returns exactly that — uses it instead of writing a
throwaway file and inheriting a problem it never had.

**Status: alpha.**
