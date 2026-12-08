# pyrefman-pdf

A PDF importer for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-pdf
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("paper.pdf")
print(report.added, report.skipped)
```

It reads what the file says about itself: **XMP** first, then the **document information
dictionary**. Each field records which of the two it came from — `pdf-xmp` or `pdf-docinfo` —
so provenance and merge precedence can tell a considered embedding from an old one.

When neither XMP nor the document information dictionary carries an identifier the
installation recognises, the first pages are read for one: page 1 first, pages 2 and 3
only when it names nothing. A DOI lands in `DOI`, an arXiv id in `custom.identifiers.arxiv`
and an ISBN in `ISBN`. A page that carries a references heading (`References`,
`Literaturverzeichnis`, …) contributes nothing below it, identical hits are one hit, and
two different values of one scheme are not adopted — the import report names both. The
metadata identifiers and the text scan consult the identifier kinds the installation
provides, so no DOI, arXiv or ISBN pattern lives in this package: with no DOI kind
installed, a DOI in the metadata is not adopted either. No title, author or year is taken
from the text, and a file without metadata is still reported as skipped instead of being
invented.

Every identifier found in the file is resolved through the resolver stage by the manager: a
PDF is enriched unless `enrich=False`, and the DOI, the arXiv id and the ISBN are all looked
up. The plugin itself never touches the network.

**Status: alpha.**
