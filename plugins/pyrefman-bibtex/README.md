# pyrefman-bibtex

Reads and writes BibTeX for [pyrefman](https://github.com/Icntaann/pyrefman): one
`pyrefman.importers` entry point and one `pyrefman.exporters` entry point, both named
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

A file's encoding is whatever the tool that wrote it used: UTF-8, UTF-8 with a BOM, UTF-16
(JabRef), or Windows-1252 for older collections. A block that does not parse is reported
with its line number and skipped, so one broken entry does not cost the file.

## What it writes

Every reference becomes an entry under its current citation key. A CSL type with no BibTeX
counterpart is written as `@misc` rather than dropped.

## What it deliberately does not do

No `@string` expansion beyond what `bibtexparser` provides, no `.bib`-file watching, no
LaTeX-to-Unicode conversion beyond the parser's own decoding. Cross-file `crossref` fields
are read as they come and not followed.

## Text, not only files

`entries_from_text()` parses BibTeX that is already in memory. A resolver that receives
BibTeX — DOI content negotiation returns exactly that — uses it instead of writing a
throwaway file and inheriting a problem it never had.
