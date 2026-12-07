# pyrefman-cff

Reads and writes [Citation File Format](https://citation-file-format.github.io/) (CFF)
files for [pyrefman](https://github.com/Icntaann/pyrefman): a `pyrefman.importers` entry
point and a `pyrefman.exporters` entry point, both named `cff`. CFF is how software and
datasets ask to be cited, and it is the file GitHub and Zenodo read from `CITATION.cff`.

```sh
pip install pyrefman pyrefman-cff
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
report = manager.import_from("CITATION.cff")
print(report.added, report.warnings)
manager.export_to("CITATION.cff", fmt="cff")
```

## One file, one entry

A CFF document describes exactly one work. The importer therefore yields one record, and
the exporter writes one file per record. The exporter port takes a list of references and
one path, so the library is laid out like this:

- the first reference in library order is written to the path that was asked for;
- every further reference is written beside it as `<stem>-<key>.cff`, using the record's
  citation key, or its running number when the record has no usable key;
- the return value is the requested path, and it exists after the call — with no records
  it is an empty file.

That keeps `manager.export_to("CITATION.cff")` meaningful for a library of one and still
let a larger library leave as a set of CFF files rather than a list that is not CFF. The
format's own multi-entry `references:` block is not written and not read; it is named in
the report when a file carries one.

## What it reads

The document itself is the entry, unless it carries a `preferred-citation` block: then
that block is the entry and the report says `preferred-citation used`. A software
repository conventionally points at the paper it wants cited, and that paper is what a
reader came for. An empty `preferred-citation: {}` or a YAML null is not a block: the
top-level entry is used and the report says so, because an empty mapping carries no title
or authors.

| CFF | CSL | CFF | CSL |
|---|---|---|---|
| `title` | `title` | `url` | `URL` |
| `message` | `note` | `repository-code`, `repository` | `repository` |
| `abstract` | `abstract` | `keywords` | `keyword`, comma-joined |
| `license` | `license` | `date-released`, `year` | `issued` |
| `version` | `version` | `doi`, `identifiers[type=doi]` | `DOI` |
| `cff-version` | the record's `custom.refman` slot | `type` | the record's CSL type |

`cff-version` is not a bibliographic field, so it is kept in the record's own
`custom.refman` slot; a re-export writes the version the file carried instead of the
exporter's default. `date-released` is more precise than `year` and wins when a block
carries both. An empty `identifiers:` (YAML null) is fine. `keywords` is a list in CFF and
a comma-separated string in CSL, which is how the other importers in this repository spell
it.

An author object maps like this:

| CFF | CSL name |
|---|---|
| `family-names` | `family` |
| `given-names` | `given` |
| `name-particle` | `non-dropping-particle` |
| `name-suffix` | `suffix` |
| `orcid` | `ORCID` |
| `affiliation` | `affiliation` |
| `name` | `literal` (an organization) |

Particles and suffixes keep their own CSL slots instead of being pasted into the family
name, so `van Smith` and `Jones, Jr.` survive a round trip without guessing where the
name ends. An `ORCID` and an `affiliation` stay with the author they belong to, because
they are properties of a person, not of the work.

Types map onto the CSL type each one means:

| CFF | CSL | CFF | CSL |
|---|---|---|---|
| `software` | `software` | `conference-paper` | `paper-conference` |
| `dataset` | `dataset` | `conference`, `proceedings` | `collection` |
| `article`, `preprint` | `article` | `booklet` | `pamphlet` |
| `book`, `manual` | `book` | `pamphlet` | `pamphlet` |
| `report` | `report` | `thesis` | `thesis` |
| `misc` | `misc` | `unpublished` | `manuscript` |

A missing `type` is `software`, which is CFF's own default. A type outside the table is
named in the report and read as `misc` rather than costing the file.

A key outside the mapped set — say `commit` or the multi-entry `references:` — is collected
into one report line per entry, with the key names, and not taken. It is not an error: a
file from a newer CFF version still imports its bibliographic data. Unknown keys inside an
author object are reported the same way. A document without a title is a report line, not
a record with an empty title, because a work with no title cannot be cited or filed. That
applies to the preferred-citation block too: a non-empty block without a title is reported
rather than replaced by the top-level entry.

## Use without a file

The importer's parsing is also available as `entries_from_text(text)`, which takes the
decoded document and returns the same `(entries, warnings)` pair as `load(path)`; the
warnings carry no file name. ADR-0007 asks every format plugin for this function, so a
resolver that already has the text — DOI content negotiation returns BibTeX or CSL, not a
path — does not write a temporary file or own an encoding problem it never had.

```python
from pyrefman_cff import entries_from_text

entries, warnings = entries_from_text(text)
```

## What it writes

`export_to(path, fmt="cff")` writes UTF-8 YAML with one top-level mapping per file. The
fields are the inverse of the import table: `cff-version`, `message`, `title`, `type`,
`authors`, `date-released`, `identifiers` with the DOI, `url`, `repository-code`,
`abstract`, `keywords`, `license` and `version`.

`cff-version` is always `1.2.0`. The schema pins that one value, so a record imported from
an older CFF file still leaves as a file every validator accepts; the version it arrived in
stays in the record's `custom.refman` slot, where the import table put it. `message`
comes from the record's note; without one the exporter writes the sentence `cffinit`
writes, because CFF requires a message. A multiline abstract is written as a `|` block, so
the file reads the way a CFF file should.

CFF 1.2 allows only `software` and `dataset` as the top-level `type`. A software record
is written as `software`, a dataset as `dataset`, and both carry their fields at the top
level. A record of any other type — a book, a report, an article — is written inside a
`software` envelope: its title and authors appear at the root because the schema requires
them, and the record itself, with its true `type` and its other fields, becomes the
`preferred-citation` block. That block is what the importer reads back, so a book
round-trips as a book. CFF has no document type for a book of its own; the envelope is
the only shape the schema accepts. A record without the title or authors that block
requires cannot be wrapped: its fields stay at the root, and the file is incomplete for
the reason below.

`date-released` is written only when the record's `issued` has a full year, month and
day, as `YYYY-MM-DD`, the only shape CFF 1.2 accepts. A year-only or month-only date is
left out rather than completed with an invented month or day: a citation would show that
guess as the real release date. The record keeps the partial date.

`license` is written only when it is one exact SPDX identifier from CFF 1.2's list, such
as `MIT` or `Apache-2.0`. Free text (`All rights reserved`), an SPDX expression
(`MIT OR Apache-2.0`) and a differently cased identifier are not a single identifier in
that list and would make the file invalid; they are left out, and the record keeps the
text.

A record without a title or authors does not get invented ones: the key is left out, so
the file holds only what the record really says. Such a file is not schema-valid CFF —
inventing a title would make it import as a different record, which is worse.

## What it deliberately does not do

The mapped set is the one the spec asks for. A `preferred-citation` block usually carries
container and pagination keys too (`journal`, `volume`, `issue`, `start`, `end`, `month`,
`number`, `publisher`); this importer names them in the report and does not map them to
CSL fields, so the paper imports with its title, authors, DOI, URL and year but without
its journal coordinates. CFF `references:` (a multi-entry bibliography) is not read: the
format is one entry per file, and the key is reported like any other outside the set.
Identifier types other than `doi` are named in the report; they are not stored.

The type table is not injective. `manual` and `book` both become `book`, `preprint` becomes
`article`, and `conference`/`proceedings` become `collection`, so a round trip through CFF
returns the CSL side of those pairs. `software`, `dataset`, `article`, `report`, `thesis`,
`pamphlet`, `misc` and `conference-paper` round-trip as themselves. A CSL type the
exporter does not know (a chapter, a webpage) is written as `misc`.

## Detection

`.cff` is unique among the formats pyrefman reads, so the importer needs no signature and
the suffix selects it. `fmt="cff"` names it for a file with another suffix.

## Encoding

The file is read through `pyrefman.core.encoding.read_text`, the same reader every
importer of this tier uses: UTF-8, a byte-order mark, UTF-16 with or without one and
Windows-1252 all import the same way, and bad bytes never raise. The exporter writes
UTF-8, which is what GitHub, Zenodo and `cffinit` produce and read.

**Status: alpha.**
