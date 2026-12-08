# pyrefman-bibframe

Reads [BIBFRAME 2.0](https://www.loc.gov/bibframe/) RDF/XML for
[pyrefman](https://github.com/Icntaann/pyrefman): a `pyrefman.importers` entry point named
`bibframe`. BIBFRAME is the linked-data model the Library of Congress builds on MARC, and
its RDF/XML is what `marc2bibframe2` and library exports write.

```sh
pip install pyrefman pyrefman-bibframe
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("export.rdf")
print(report.added, report.warnings)
```

One top-level `<bf:Work>` becomes one reference. A Work is realised in an Instance, linked
by `bf:hasInstance` and `bf:instanceOf`; the importer follows the link, so a date or an
ISBN that lives on the Instance still lands on the Work's record. A file with several
Works imports one record per Work, in document order. A Work without a title is reported
and skipped: a blank reference is worse than a reported omission.

## What it reads

The ontology is far larger than a reference, so the importer maps a deliberately small
core and names everything else in the import report:

| BIBFRAME | CSL |
|---|---|
| `bf:title/bf:Title/bf:mainTitle` and `bf:subtitle` (Work, then its Instance) | `title`, joined with `": "` |
| `bf:contribution/bf:Contribution/bf:agent/bf:Agent/rdfs:label` with `bf:role` `aut` or `cre` | `author` |
| the same contribution with role `edt` | `editor` |
| `bf:provisionActivity/bf:ProvisionActivity/bf:date` (EDTF) | `issued` |
| `bf:provisionActivity/bf:ProvisionActivity/bflc:simpleDate` | `issued`, when no `bf:date` parses |
| `bflc:simpleAgent`, `bflc:simplePlace` on the Instance | `publisher`, `publisher-place` |
| `bf:identifiedBy/bf:Isbn/rdf:value` | `ISBN` |
| `bf:identifiedBy/bf:Issn/rdf:value` | `ISSN` |
| `bf:identifiedBy/bf:Doi/rdf:value` | `DOI` |
| `rdf:type` `bf:Monograph` (book) or `bf:Serial` (serial) | CSL type `book` or `article-journal` |

A creator label in the `Family, Given` form becomes a CSL family/given name; any other
label becomes a literal. A contribution with a relator the importer does not map — a
translator, say — is named in the report rather than guessed into an author.

The Instance is not guessed from a position: each date, publisher and identifier comes
from the first Instance that carries it. An Instance may be nested inside
`bf:hasInstance` or stand beside the Work and be linked by `rdf:resource`; both forms
resolve. When no Instance carries an identifier, a Work's own `bf:identifiedBy` is the
fallback.

## What it does not read

Every element outside the table is named in one report line, counted once per file and not
once per occurrence: a document with three `bf:adminMetadata` blocks reports
`bf:adminMetadata (3)` in a single line. That line is the honest account of the ontology
left behind — subjects, summaries, administrative metadata, media and extent, edition
statements, electronic locators and relations included. The record imports anyway;
nothing raises for the content.

A file that is not well-formed XML, a root that is not `rdf:RDF`, and an `rdf:RDF`
document with no `bf:Work` are report lines naming BIBFRAME, not tracebacks. The import
continues with the next file.

## Detection

BIBFRAME shares `.rdf` with Zotero and Dublin Core exports and `.xml` with every XML
importer, so installation order must not decide. The document declaration does: the
importer declares a regex signature that matches an `rdf:RDF` root which binds
`http://id.loc.gov/ontologies/bibframe/`, and a `sniff` with the same rule. A Zotero RDF
document does not declare the BIBFRAME namespace, so this importer does not claim it, and
a MODS or MARCXML document under `.xml` keeps its own importer.

A `.rdf` file that names no BIBFRAME namespace is still read when this importer is the
only claimant; its `load` reports that it is not a BIBFRAME document.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, the same reader the other
importers of this tier use: UTF-8, a byte-order mark, UTF-16 with or without one, and
Windows-1252 all import the same way, and bad bytes never raise.

## Reading from text

`entries_from_text(text)` parses a document that is already in memory without writing a
temporary file. It returns the same entries and warnings as `load(path)`, with the
warnings not prefixed by a file name.

```python
from pyrefman_bibframe import entries_from_text

entries, warnings = entries_from_text(response.text)
```

**Status: alpha.**
