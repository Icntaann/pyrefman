# pyrefman-csl

Reads and writes [CSL-JSON](https://github.com/citation-style-language/schema#csl-json-schema)
and CSL YAML for [pyrefman](https://github.com/Icntaann/pyrefman). Two importers and two
exporters: `csl-json` and `csl-yaml` in each entry-point group.

```sh
pip install pyrefman pyrefman-csl
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
manager.import_from("library.json")  # an array of CSL items
manager.export_to("library.json", fmt="csl-json")

manager.import_from("library.yaml")  # CSL YAML or Hayagriva; the content decides
manager.export_to("library.yaml", fmt="csl-yaml")
```

## What it reads

### CSL-JSON

A bare array of items, an object with an `items` array (Zotero and others wrap that way), or
a single item object. An item's fields are already CSL fields, so they are taken as they are;
`id`, `type` and `citation-key` are read into the model's own slots. An item without a `type`
is skipped and named in the report — the schema requires it.

### CSL YAML

The shape JabRef's YAML layout writes: a `references:` root holding one CSL item per record,
the citation key in `id`, and the layout's lower-case `doi` and `url` (the schema's
upper-case spelling is accepted too). JabRef's scalar date (`issued: 2020-10-14`) becomes CSL
`date-parts`, and its literal-only names are kept as literal name objects.

CSL YAML and Hayagriva share the `.yaml` suffix, so the file's content selects the importer:
this one claims a `references:` root behind an optional `---` marker. A Hayagriva file is
named in the report and produces no records — with this plugin installed alone as well as
beside `pyrefman-hayagriva` — and a `.yaml` that is neither dialect is reported by naming
both, never raised over. Files are decoded by `pyrefman.core.encoding.read_text`, so a UTF-16
or Windows-1252 export imports like any other.

## What it writes

### CSL-JSON

Every reference as it is stored: the CSL fields, `id`, `type`, `citation-key`, and the
model's bookkeeping under `custom.refman`. A record's `collections` are the one exception:
a place in this library is not a fact about the work, so it never leaves. UTF-8, two-space
indent, one trailing newline.

### CSL YAML

A `references:` root of CSL items, behind the `---` document marker, with each item's `id`
set to its citation key. Field names follow JabRef's layout, so `DOI` and `URL` are written
as `doi` and `url`; the other fields keep their schema names. Dates are written in JabRef's
scalar shape at the record's precision. UTF-8.

#### Deliberate divergences from JabRef

- **Names are CSL name objects.** `author: [{family: Müller, given: Jana}]` rather than
  JabRef's literal-only `author: [{literal: "Test Author"}]`, so a given name survives. A
  literal name imports as a literal, so JabRef's files still read. This is the one
  deliberate divergence.
- **The model's bookkeeping is not written.** `aliases`, `attachments`, `collections` and
  `provenance` describe this library, not the work, and a file may not set them on import.
  Our own extra slots and other tools' `custom` keys are kept.

Dates are not a divergence: a year-only date is an integer, a year and month `YYYY-MM`, and
a full date a YAML date (`2020-10-14`), exactly as JabRef's layout writes them. The
importer also accepts CSL `date-parts`, so both tools' files read.

## Custom blocks

An item's `custom` block is split the way the record stores it: our own slots go under
`custom.refman`, every other tool's keys are preserved verbatim for a lossless rewrite, and
the model-owned keys (`aliases`, `attachments`, `collections`, `provenance`) are left behind
with a line in the report — an attachment imported as managed would make a foreign file
deletable here.

Export writes the remaining block, so a library moving between two pyrefman installations
keeps its own slots and its identifiers.

## Text, not only files

`entries_from_text()` parses a CSL-JSON document that is already in memory — for a resolver
or an importer that received CSL-JSON over HTTP instead of from disk.

**Status: alpha.**
