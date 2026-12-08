# pyrefman-zotero-rdf

Reads and writes [Zotero](https://www.zotero.org/) RDF/XML exports for
[pyrefman](https://github.com/Icntaann/pyrefman): a `pyrefman.importers` and
`pyrefman.exporters` entry point named `zotero-rdf`. The format is Zotero's own RDF
vocabulary, not a generic RDF dump.

```sh
pip install pyrefman pyrefman-zotero-rdf
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("zotero-export.rdf")
print(report.added, report.warnings)

manager.export_to("zotero-export.rdf", fmt="zotero-rdf")
```

One item in the export is one reference. Every item carries `<z:itemType>`, which decides
its CSL type; an item that carries no title is reported and skipped, as in MODS and
EndNote, because a blank reference is worse than a reported omission.

## What it reads

The reader maps the citation slice and leaves the rest of Zotero's RDF in the file:

| Zotero RDF | CSL |
|---|---|
| `dc:title`, or `z:displayTitle` when no title exists | `title` |
| `bib:authors` → `rdf:Seq` of `foaf:Person`, `foaf:surname` / `foaf:givenName` | `author` |
| `bib:editors`, `bib:translators` | `editor`, `translator` |
| `dc:date` or `dcterms:issued` | `issued`, at the precision the value carries |
| `dcterms:isPartOf` → `dc:title` | `container-title` |
| `prism:volume`, `prism:number` on the container | `volume`, `issue` |
| `bib:pages` | `page` |
| `dc:identifier` written as `DOI …`, `ISSN …` or `ISBN …` | `DOI`, `ISSN`, `ISBN` |
| `dc:identifier` → `dcterms:URI` → `rdf:value` | `URL` |
| `<z:itemType>` | CSL item type, see below |

A name keeps its family and given parts. A creator value that is already a literal is read
as `Family, Given` when it has a comma and as a literal name otherwise. A container
identifier is read from the journal or book the item is part of, and an item identifier
wins when both carry one. A book section is stepped through to its book, so the section
title does not replace the book title.

The item type is Zotero's own word: `journalArticle` becomes `article-journal`, `book`
becomes `book`, `bookSection` becomes `chapter`, `conferencePaper` becomes
`paper-conference`, `thesis` becomes `thesis`, `webpage` becomes `webpage`, and so on. An
item type the table does not know falls back to the item's RDF class, then to `article`.

## Attachments stay where they are

An attachment is a subject of the document, not a reference. Zotero writes it as
`<z:Attachment>` with `<z:itemType>attachment</z:itemType>`, a title and a `z:path`; the
parent item links to it with `link:link`. The importer names every attachment in the import
report, with its path when it has one, and creates no attachment, copies no file and adds
no second record. A foreign library's files must not become managed attachments here.

```
article.rdf: attachment not imported: Full Text PDF (files/4/oxygen.pdf)
```

Notes, tags, relations and collections are not imported either. They remain in the export
and are not turned into fields or attachments.

## Detection

The importer claims `.rdf` and `.xml`. `.rdf` is also BIBFRAME's suffix, so selection is by
declaration: a regex signature looks for the `rdf:RDF` root together with
`xmlns:z="http://www.zotero.org/namespaces/export#"`, and `sniff` repeats the check for a
document whose declaration sits in an unusual layout. A BIBFRAME document is left to the
BIBFRAME reader whichever plugin was installed first.

A file that is RDF but not Zotero RDF is refused with a report line naming Zotero RDF; it
is not parsed as an empty library and does not raise.

## Reading from text

`entries_from_text(text)` parses a document already in memory. It returns the same entries
and warnings as `load(path)`, with the warnings not prefixed by a file name.

```python
from pyrefman_zotero_rdf import entries_from_text

entries, warnings = entries_from_text(response.text)
```

## What it writes

`export_to(path, fmt="zotero-rdf")` writes one `rdf:RDF` document with one item subject
per reference, in library order. The document carries the vocabulary Zotero itself writes,
so a colleague can open it in Zotero, and this package's importer reads it back into the
same record:

| CSL | Zotero RDF |
|---|---|
| `title` | `dc:title` |
| `author`, `editor`, `translator` | `bib:authors` / `bib:editors` / `bib:translators`, an `rdf:Seq` of `foaf:Person` with `foaf:surname` and `foaf:givenName`, or `foaf:name` for a literal name |
| CSL item type | `z:itemType`, plus the Bibliontology class as the subject's RDF type |
| `issued` | `dc:date` as `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, at the record's precision |
| `container-title` | `dcterms:isPartOf` → a journal, book or other container with a `dc:title` |
| `volume`, `issue` | `prism:volume`, `prism:number` on the container |
| `page` | `bib:pages` |
| `DOI`, `ISBN`, `ISSN` | `dc:identifier` written as `DOI …`, `ISBN …` or `ISSN …` on the container, or on the item when it has none |
| `URL` | `dc:identifier` → `dcterms:URI` → `rdf:value` |
| `attachments` | `link:link` → a `z:Attachment` subject with its file name and `z:path` |

Only the citation slice the importer reads is written, so an export imports back into the
same record. A citation key is not written: Zotero RDF has no property for one, and the
importer derives a key from the record. An item with no attachments produces no
`link:link` and no attachment subject; when it has one, the importer names the attachment
in its report as it does for any Zotero file.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, the same reader every importer
of this tier uses: UTF-8, a byte-order mark, UTF-16 with or without one, and Windows-1252
all import the same way, and bad bytes never raise. The exporter writes UTF-8 and says so
in the document's XML declaration.

**Status: alpha.**
