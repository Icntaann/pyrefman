One fold, before the index
==========================

Three candidates for one job disagreed. SQLite's ``lower()`` folds only ASCII. The
normalisation the library already had transliterates to ASCII, which turns a Cyrillic or
Japanese title into the empty string. A full-text tokenizer folds by its own rules, which do
not include diacritics or ``ß``. One text, three answers — and a query that matches in one
place and not in another.

**Decision: one fold, in the core, computed before anything stores or indexes text.** NFKD,
remove only the combining marks of the Latin block, case-fold, recompose, collapse whitespace.
Nothing else folds. The stored search text is folded, the query is folded, and an index is
handed text that is already folded, so its own folding has nothing left to do.

*Considered options.* A custom tokenizer would fold in one place, but it needs a compiled
extension in a library that installs as pure Python. Letting SQL fold would put the rule in
one adapter, where a second adapter would need a copy of it. Keeping accents significant
would make ``Muller`` miss ``Müller``, which is the search everyone types.

*Consequences.* Changing the fold costs a rebuild of the stored search text and of everything
built from it, so the fold carries a version and every row carries it too. Removing only the
Latin combining marks is deliberate: stripping all of them would drop the voicing mark from
Japanese kana and ``か`` would match ``が``. Equality in a query is folded equality, because
there is no unfolded text left to compare against.
