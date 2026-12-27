A file record carries a file and no bibliography
================================================

Zotero lets an attachment or a note stand alone: a PDF dragged into the library, a note
written without an item. pyrefman ties every Attachment to a Reference, so a source that
meets such an item can either drop it or invent a reference for it. Dropping it loses a file
the user kept; inventing a bibliographic reference guesses a title that does not exist.

**Decision: a stand-alone attachment or note becomes a File record.** It is a Reference with
the CSL type `document`, the file name as its title, no other bibliographic fields and the
file as its Attachment. Its citation key comes from the ordinary key pattern and
`ensure_unique`, so it behaves like any other record: it can be found, renamed, organised and
exported. The title is the file name because that is what the record is, not a guess at a
scholarly title, which the PDF importer still refuses to make. A stand-alone note becomes a
File record the same way, with its Markdown rendering as the attachment.

*Considered options.* Skipping them would leave files the user deliberately kept, and
reordering a Zotero library into pyrefman would silently lose them. A library-wide area for
attachments without a record would need a second lifecycle beside the Reference (listing,
renaming, organising and exporting would all need a second implementation) and every
consumer of the library would have to learn it. A placeholder reference with an empty title
would be indistinguishable from a broken record.

*Consequences.* `document` is a real CSL type, so an exporter that knows CSL can write the
record; a format with no document type falls back as it does for any unknown type. A File
record has no author and no year, so under the default `{family}{year}` key pattern its
normalized key is empty and becomes `anon`, and `ensure_unique` makes later ones distinct:
ugly keys are the honest result of a record with no bibliography. Deduplication cannot match a File record by title against a real record, and it
should not: a PDF without metadata is not evidence of a work. If the file later gains
metadata, the user renames and fills the record; nothing merges it automatically.
