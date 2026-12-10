A query is a value
==================

``find`` took a string and asked whether it occurred somewhere in the title, the keys or the
names. That is not what a reader of Zotero or Calibre types — they type ``author:smith
year:>=2020`` — and it is not something a program can build without assembling text and
escaping it by hand.

**Decision: a Query is a value.** A small closed set of immutable nodes — a bare term, a
field query, and the three ways to combine them — with a text form that parses into it and
prints back out of it, the two directions inverse. The text is a serialisation of the value,
not the model. Every operator is positive and negation is one node, so there is exactly one
way to say "not".

*Considered options.* A string alone would keep the model lossy: a caller could not take a
query apart, and every programmatic caller would have to escape text. A filter API alone
would be pleasant in Python and unusable on a command line. Hiding the nodes behind a single
façade type would remove decomposition while freezing the grammar just the same. Adopting
Lucene or SQL syntax would import semantics we do not want — prefix matching with wildcards,
or a foreign notion of what a field is.

*Consequences.* The node set is a public contract and is written down in the spec. The
canonical text depends on which field names exist, because a word is a field query only when
its field is known; a stored query is therefore only re-readable against the same field set,
and that version travels with it. Every backend compiles the same tree, which is what makes a
scan and an index comparable at all.
