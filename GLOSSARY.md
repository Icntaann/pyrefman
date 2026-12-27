# Glossary

The words we use when talking about `pyrefman`. Language only, no implementation.

## Reference

A single bibliographic work: a paper, a book, a software entry. Not to be confused with
the *file* it lives in, or with an *entry* in an index.

## Tagged record

One block of tag lines in a tagged-text export, before it becomes a Reference. The readers
say "record 2: no title" about this block; it is not a Record, which is the durable form on
disk.

## Record

The durable form of a Reference on disk: a `refman.csl.yaml` plus the files that belong to
it. The Record is the source of truth. When Record and Index disagree, the Record wins.

## Index

A derived, disposable acceleration structure over all Records: for search, filtering and
merges. The Index may be wrong; it must merely never stay wrong *unnoticed*.

## Library

The totality of Records under one root directory, plus the rules that decide where they
sit.

## Layout

The rule for where a Record lives and what its files are called: which directory pattern,
which file name, where attachments go. A Layout is replaceable; a Library survives a Layout
change through `organize`.

## Organize

The repair that moves Records and their managed Attachments onto the active Layout. It
changes no fields and deletes no files, and it may act on the whole Library or on one
selected Record.

## Check

The report of how a Library's files deviate from the active Layout: misplaced Records,
misplaced or misnamed managed Attachments, and unknown files. Check changes nothing;
Organize is its repair.

## Pattern

A rule that derives a name from a Reference: a format string over raw Field values or a
callable. A format string's destination normalizes the rendered name, for example into a
Citation key or a safe path segment; a callable returns the finished name and is checked at
the boundary.

## Identity

What keeps a Reference the same across renames, key changes and re-exports. Not the key,
not the directory name, not the title.

## Citation key

The short human-readable name of a Reference (`smith2020a`), as BibTeX and LaTeX use it.
Changeable. Several keys may point at the same Reference.

## Alias

A Citation key that used to be a Reference's primary key and still resolves to it after a
merge, a rename or a Field update.

## Model-owned name

A name on a Record that the model owns rather than a CSL Field: identity, type, Citation
key, aliases, Attachments, Collections and Provenance. A Payload cannot forge one, and a
caller may not change one through a Field patch; each changes only through its own operation.

## Attachment

A file belonging to a Reference: PDF, supplementary material, note. The Attachment is not
the Reference; the same Reference can exist without one.

## Provenance

The Origin of a field value and when it was read there. Provenance decides which value wins
during a merge.

## Origin

The label on a value's Provenance or on an Attachment saying what brought it: an Importer, a
Resolver or `manual`. An Origin is not a Source.

## Merge

The act of folding two References that describe the same work into one. The result is a
Reference with the older Identity, the better fields of both, and the attachments of both.

## Field update

The act of changing fields, type or Citation key of an existing Reference while keeping its
Identity and Attachments. Changing the Citation key keeps the previous key as an Alias. A
Field update is not a Merge and does not create a second Reference.

## Payload

What a plugin brings back about fields: the CSL fields, the Origin of each, our own slots
under `custom.refman` and other tools' custom keys. An Importer returns one Payload per entry,
a Resolver exactly one. It is a value, not a contract: nothing inherits from a Port, and
`reference_from()` is the single place that turns a Payload into a Reference.

## Key pattern

The Pattern that turns a Reference into a Citation key. Replaceable by the user, with a
default built from family name and year. A callable remains the escape hatch.

## Reconcile

The comparison between Records and Index. Reports what is missing, what is orphaned, what
changed outside the tool and what was adopted, instead of guessing. Nothing is deleted.

## Adopted

A Record that was valid and complete but unknown to the Index, left there by another
machine, a sync tool or a hand copy. `Reconcile` takes it into the Library instead of
treating it as foreign.

## Head

The first few kilobytes of a file, decoded to text, that detection may read. A Head is a
sample, not the file: only the choice of Importer is decided from it.

## Signature

What an Importer claims its format looks like at the start of a file: a literal prefix, an
anchored regex or an XML root element name. A Signature is data, not code, so detection runs
without the plugin. Several matching Signatures are resolved by a fixed ranking, and the
runner-up is still reported.

## Selection

The choice of which Importer reads one file and what that choice had to say: the winner, a
runner-up, a heuristic that failed, or no Importer at all when a contested file was empty. A
Selection is a value, not an action.

## Plugin

A replaceable building block at the edge of the system: an Importer, a Resolver, an
Identifier kind, a Layout or a Repository. The core knows only the contracts, never the
blocks.

## Frontend

A package that presents a Library to a person: at the command line, in a terminal or as a
GUI. A Frontend is not a Plugin: it implements no port and the core neither discovers nor
calls it.

## Resolver

Turns an Identifier into a Payload: one call, one answer. The Library chooses a Resolver by
Scheme, never by name, and asks the preferred one first; the others are tried only when it
fails.

## Scheme

The name under which an Identifier kind and its Resolvers are known: `doi`, `arxiv`, `isbn`,
`pmid`, `dblp`. It is read from what the caller typed (a prefix, a URL or the bare value),
using the shape the kind's owner provides, and it selects both the kind that recognises a
value and the Resolver that can look it up.

## Identifier kind

The rule for one Scheme, provided by a plugin: what counts as that identifier, how it is
validated and what its canonical form is. Exactly one plugin owns a kind. A value whose
Scheme has no installed owner is not an Identifier, however much it looks like one.

## Service

The external service a Resolver asks: Crossref, Open Library, Google Books, Wikipedia,
`doi.org`, DBLP, PubMed or arXiv. One Resolver may know several Services; Provenance
records the one that answered. A Service is queried over the network; a Source is read.

## Source

A library outside pyrefman from which records are imported, such as a Zotero library. A
Source is read once into a Library; it is not a Service and it is not an Importer, because
it brings records and their files rather than one document.

## Reading

The value a Source returns: the records it found, and the warnings that belong to no single
record (an item it skipped, a name it could not map, the count of what it left behind). It
is a value rather than an iterator, so the whole library is read before the import writes
anything and a Source that raises costs no record. A warning that is about one record is
not here: it travels on that record, and the import prefixes it with the key the record was
accepted under.

## Collection

A named place a Reference is filed in, such as `Konferenzen/2024`. A Reference may belong to
several Collections; a Collection is independent of the Layout and of the directory tree, so
filing never moves a record. The Reference carries them in its `collections` field, a list of
slash-separated paths; membership of a parent Collection is not inherited.

## File record

A Reference whose content is a file and whose bibliography is empty, such as a PDF that
Zotero held without a parent item. It has the CSL type `document`, takes its title from the
file name and carries the file as its Attachment.

## Identifier

A value that names a work in a registry outside the Library (a DOI, an ISBN, an arXiv id)
as opposed to the Citation key, which is ours. An Identifier has a Scheme and a canonical
form, survives a Merge, and a Reference may carry several; the Library recognises only those
whose Scheme an installed plugin owns.

## Query

The form of a question about which References match. A Query is a value, not an action: it
can be written down, compared with another Query, combined with one, and printed back as the
text a reader typed.

## Term

A word or phrase in a Query that names no field. A Term asks whether the text occurs in what
makes a Reference recognisable: its title, its keys and aliases, its names, its identifiers.

## Field

A named value a Reference carries. CSL spells its own; keys, aliases, collections,
attachments, provenance and the type belong to the model and live beside them. Which fields a
Query may name is the register's decision, not a property of the field.

## Field query

A Query that names a field of a Reference, an operator and a value, such as `year:>=2020`. The
field may be one CSL spells or one the model owns; the register decides which names exist and
which operators a field's type admits. A word that looks like a field but is not one is a
Term, not an error.

## Searcher

The part of the system that narrows which References a Query is evaluated against. A Searcher
may return too many and must never return too few; whether a Reference matches is decided
once, for every Searcher alike.

## Search text

The folded form of everything in a Record that a Query can name, kept beside the Record so a
Searcher can compare against it without reading the Record. It is derived: the same Record
must always produce the same Search text for the same Fold.

## Fold

The reduction of text to a form in which two spellings compare equal in a search: case,
accent and typographic variant disappear, the script does not. Folding happens before any
index sees the text, so no index folds on its own.
