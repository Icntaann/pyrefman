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

**Deliberately absent:** text extraction. A title guessed from the first page cannot be told
apart from a real one once it is in a record, so this importer reports a file without
metadata as skipped instead of inventing a reference.

A DOI found in the file is resolved through the resolver stage by the manager
(`import_from(path, enrich=True)`, the default); `enrich=False` keeps only what the PDF said.
The plugin itself never touches the network.

**Status: alpha.**
