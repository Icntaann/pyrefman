The index narrows, the core decides
===================================

An index that answers a query faster also answers it more narrowly, and a match it loses is
lost silently: the core never sees what it was not given. A prefilter that returns too much
costs time; one that returns too little costs correctness, and nothing reports it.

**Decision: a Searcher returns a superset, and only the core decides.** A Searcher may return
too many references and must never return too few. The scan over the stored records is the
reference implementation; an index is an accelerator in front of it. Whatever the index cannot
answer — a term shorter than its tokenizer's minimum, a script it does not cover, or an
environment where it is not available at all — is answered by plain comparison over the same
stored text.

*Considered options.* Filtering exactly in SQL would create two implementations of one
semantics, and they drift apart on case, accents and script the moment the data is not
English. Making the index the only path would make its blind spots the library's blind spots.
Keeping the index contentless would remove the text that the fallback and the rebuild need.

*Consequences.* Two implementations exist at once and are compared by a test that runs the
same query through both and demands the same references in the same order; the scan is the
oracle, not a leftover. The index may become stale and is repaired from the stored text, but
it may never narrow silently. Whether it exists is a capability of the environment, checked
when the store is opened, never an assumption.
