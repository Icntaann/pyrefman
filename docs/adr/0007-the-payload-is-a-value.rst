The payload is a value, the ports stay structural
==================================================

An importer and a resolver answer the same question: which CSL fields describe this work,
and where did each value come from. Until now they answered in two shapes —
`ImportedEntry` and `ResolutionReport` — that drifted apart. `ImportedEntry.field_sources`
was declared for per-field sources and no importer filled it: the PDF importer computed one
source per field and then collapsed them into a single `source`, so a PDF that read its title
from XMP and its author from DocInfo recorded the same source for both. The CSL-JSON importer
could not hand over a `custom` block, because the import channel had no slot for it, and said
so in a warning instead.

**Decision: one value type, `FieldPayload`, carried by both channels.** It holds the
fields, the source, per-field overrides, our own `custom` slots and other tools' custom
keys. `ImportedEntry` adds `key`, `type` and `warnings`; `ResolutionReport` adds
`identifier`, `scheme`, `notes` and `error`. Both are frozen — the attributes cannot be
reassigned; the dicts they hold are the caller's, and deep-freezing them would buy nothing
while making the payload clumsy to build.

The ports are untouched: `Importer.load()` still reads a file, `Resolver.resolve()` still
asks a register. A value hierarchy is not a contract hierarchy — nothing inherits from a
Port, and a plugin satisfies `Importer` by having `name`, `extensions` and `load`, as
before.

**Considered options.** A single protocol for both stages, with a `kind` attribute for
dispatch: rejected in ADR-0003 and rejected again — a PDF importer would have to implement
a `resolve()` that cannot work, and the core would have to branch on a tag it cannot type.
A protocol without a shared base: rejected, because the two shapes would drift apart again,
which is exactly what happened.

**Consequences.** One function, `reference_from()`, turns a payload into a record; both
channels go through it, so a fix in one place reaches both. Model-owned keys (`aliases`,
`attachments`, `provenance`) are *not* taken from an imported payload: an attachment
imported as managed would make a foreign file deletable by this library. A file's
model-owned keys are reported and dropped.

Format plugins also expose their parsing as a text function (`entries_from_text`) beside
`load(path)`. A resolver that receives BibTeX — DOI content negotiation does exactly that —
can reuse the format work without writing a temporary file and without owning an encoding
problem it never had.
