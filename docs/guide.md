# Guide

## A library is a directory

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
```

Nothing is created until the first record. A record is one file, `refman.csl.yaml`, inside a
directory named after its identity — so the library survives a rename of anything a person can
edit.

## Add a work

```python
reference = manager.add(
    {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
    type="article-journal",
)
print(reference.citation_key)  # smith2020 — derived, unique, an alias
print(reference.id)  # the identity, which never changes
```

An identifier is enough when the resolver stage knows it:

```python
manager.add(identifier="10.1038/nphys1170")  # Crossref
manager.add(identifier="arXiv:2101.00001")  # arXiv
```

Two records of the same work fold into one: by identifier first, by normalised title second.

## Files belong to the record

```python
attachment = manager.attach(reference.citation_key, "/tmp/widgets.pdf")
print(attachment.path)  # 2020-smith2020/widgets.pdf — copied into the library
print(attachment.managed)  # True: the library owns it now
```

An attached file moves with its record and is removed with it. A path the library did not copy
— one you pointed at in an older version — stays `managed=False` and is never touched.

## Import and export

```python
report = manager.import_from("references.bib")  # BibTeX
report = manager.import_from("paper.pdf")  # XMP, then DocInfo
print(report.added, report.merged, report.skipped, report.warnings)

manager.export_to("references.bib")
```

A file with nothing usable inside is reported in `skipped`, never turned into an empty record.

## What happened while nobody looked?

```python
report = manager.reconcile()
print(report.missing, report.changed, report.adopted, report.orphaned)
```

Nothing is repaired by guessing. `reconcile()` reports; the caller decides.

## Does the library still follow its own layout?

```python
print(manager.check().misplaced)
manager.organize(dry_run=True)  # what would move
manager.organize()  # do it
```

A library named by identity cannot fail this check — which is why that is the default.

## Cite and discover

```python
print(manager.cite("smith2020"))  # Smith 2020
print(manager.cite("smith2020", "numeric"))
from pyrefman.plugins import Registry

print(list(Registry().discover("resolvers")))
```

## Plugins

Everything external is a plugin, discovered through entry points:

| group | what it does | shipped |
|---|---|---|
| `pyrefman.importers` | reads a file into records | `pyrefman` (BibTeX), `pyrefman-pdf` |
| `pyrefman.resolvers` | turns an identifier into fields | `pyrefman-crossref`, `pyrefman-arxiv` |
| `pyrefman.layouts` | decides where files live | built in |
| `pyrefman.repositories` | stores records | built in (files, SQLite) |

A plugin registers a class; the library calls it and turns its failures into report lines.
