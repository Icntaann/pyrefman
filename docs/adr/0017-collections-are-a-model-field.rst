Collections are a model field, not a directory
==============================================

Zotero files an item into collections: nested folders, many per item, stored apart from the
item's metadata. pyrefman has no equivalent, and putting collections into the directory tree
would make the Layout answer a question it should not own — one directory has one parent,
while an item may sit in five collections, and moving an item between collections would move
its files.

**Decision: a Reference carries a `collections` field, a list of paths such as
`["Konferenzen/2024", "Leseliste"]`, and the field is model-owned like aliases and
attachments.** The slash keeps Zotero's hierarchy readable without a second data structure.
Membership is not inherited: an item in `Konferenzen/2024` is not thereby in
`Konferenzen`. `find("collection:Konferenzen")` matches that collection and everything beneath
it, because a caller asking for a tree means the tree; an exact hit remains possible by naming
the full path. A merge takes the union of both records' collections, so folding two copies
loses no filing. Collections never leave the library: CSL and BibTeX have no field for them,
and writing them into `keyword` would disguise an ordering as metadata and could not be told
apart again on the way back in.

*Considered options.* Subdirectories under the Layout would have made collections visible to
other tools, but they cannot represent several memberships, they tie filing to file placement,
and a collection rename becomes a mass file move. A `custom.refman.collections` slot would
have avoided the model change, but every reader would have to dig the value out and the merge
and query rules would have nowhere to live. A tree structure would model an ordering only one
producer provides.

*Consequences.* The record format grows a model-owned key, so a record written by an older
version simply has no collections. Filing never moves a file and the Layout stays unaware of
collections. Nothing outside pyrefman sees the field; a user who needs collections in another
tool still has tags, which are `keyword` and do travel. An empty list and an absent key mean
the same thing, and a collection path is a name, not a location: renaming a collection is a
record edit, not a directory rename.
