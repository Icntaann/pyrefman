# pyrefman-csl

Reads and writes [CSL-JSON](https://github.com/citation-style-language/schema#csl-json-schema)
for [pyrefman](https://github.com/Icntaann/pyrefman): one `pyrefman.importers` entry point and
one `pyrefman.exporters` entry point, both named `csl-json`.

```sh
pip install pyrefman pyrefman-csl
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
manager.import_from("library.json")  # an array of CSL items
manager.export_to("library.json", fmt="csl-json")
```

## What it reads

A bare array of items, an object with an `items` array (Zotero and others wrap that way), or
a single item object. An item's fields are already CSL fields, so they are taken as they are;
`id`, `type` and `citation-key` are read into the model's own slots. An item without a `type`
is skipped and named in the report — the schema requires it.

## What it writes

Every reference as it is stored: the CSL fields, `id`, `type`, `citation-key`, and the
model's bookkeeping under `custom.refman`. UTF-8, two-space indent, one trailing newline.

## The one asymmetry

Importing brings the bibliographic data, not the model's bookkeeping. Aliases, attachments
and provenance live under `custom.refman`; nothing in the import channel of the core carries
them, so the importer reports the block per item rather than dropping it in silence. Export
writes it, so a library moving between two pyrefman installations keeps everything — and a
future importer can take it up without changing the file format.
