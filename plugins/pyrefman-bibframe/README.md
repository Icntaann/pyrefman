# pyrefman-bibframe

Reads and writes [BIBFRAME 2.0](https://www.loc.gov/bibframe/) RDF/XML for
[pyrefman](https://github.com/Icntaann/pyrefman): a `pyrefman.importers` and
`pyrefman.exporters` entry point named `bibframe`. BIBFRAME is the linked-data model the
Library of Congress builds on MARC, and its RDF/XML is what `marc2bibframe2` and library
exports write.

```sh
pip install pyrefman pyrefman-bibframe
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("export.rdf")
print(report.added, report.warnings)

manager.export_to("export.rdf", fmt="bibframe")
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

## What it writes

`export_to(path, fmt="bibframe")` writes one RDF/XML document holding one `bf:Work` and the
`bf:Instance` that realises it per reference, linked by `bf:hasInstance` and
`bf:instanceOf` and listed in library order — never one file per record:

| CSL | BIBFRAME |
|---|---|
| `title` | `bf:title/bf:Title/bf:mainTitle` |
| `author`, `editor` | `bf:contribution/bf:Contribution`, an `bf:Agent` labelled `Family, Given` and the relator `aut` or `edt` |
| CSL item type | `rdf:type` `bf:Serial` for `article-journal`, `bf:Monograph` otherwise |
| `issued` | `bf:provisionActivity/bf:ProvisionActivity/bf:date`, EDTF, at the record's precision |
| `publisher`, `publisher-place` | `bflc:simpleAgent`, `bflc:simplePlace` on the ProvisionActivity |
| `ISBN`, `ISSN`, `DOI` | `bf:identifiedBy/bf:Isbn`, `bf:Issn`, `bf:Doi` around an `rdf:value` |

Only the elements the importer maps are written, so an exported document imports back
without a report line: title, names, date, publisher, place and identifiers return
unchanged, and the Work's `rdf:type` brings a journal article back as one. Each pair is
named by a `urn:uuid:` URI derived from the record's identity, so the same library exports
to the same resource names.

What the importer does not map is not invented on the way out. BIBFRAME has a place for the
journal or book a record sits in, but this package's importer reads no container, so a
`container-title` is not written and the record returns without one. A name with no given
part is written as its family name alone and comes back as a literal, because the label is
all the importer keeps.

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
