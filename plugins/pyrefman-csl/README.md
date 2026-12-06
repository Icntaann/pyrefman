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

## Custom blocks

An item's `custom` block is split the way the record stores it: our own slots go under
`custom.refman`, every other tool's keys are preserved verbatim for a lossless rewrite, and
the model-owned keys (`aliases`, `attachments`, `provenance`) are left behind with a line in
the report — an attachment imported as managed would make a foreign file deletable here.

Export writes the whole block, so a library moving between two pyrefman installations keeps
its own slots and its identifiers.

## Text, not only files

`entries_from_text()` parses a document that is already in memory — for a resolver or an
importer that received CSL-JSON over HTTP instead of from disk.
