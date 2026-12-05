# PROTOTYPE — pyrefman

Throwaway code. It answers **one** question:

> Does a model of UUID identity, citation key as alias and per-field provenance carry the
> merge cases behind an API of nine methods — without callers knowing field details?

This is **not** the start of the production codebase. Deliberately omitted: tests, error
handling, real resolvers, SQLite as a second repository adapter, PDF parsing, entry-point
discovery in operation (present, but unused by the demo).

## Running it

```sh
PYTHONPATH=pyrefman/proto .venv/bin/python -m refman_proto
```

Creates `proto/.demo-library/`, wipes it on start and walks nine steps: import, duplicate via
DOI, duplicate via PDF metadata, key collision, custom key function, rename, layout change,
file loss with `reconcile`, export.

## What the walk showed

- **Duplicate detection through identifiers works**: the same work from three sources yields
  one reference, not three. The precondition is that the resolver returns the identifier —
  without it only title matching applies, and that fails on differing titles. That is a
  requirement on resolver plugins, not a given.
- **Provenance decides, not order**: BibTeX beats PDF for the author even though the PDF
  arrived later. Without per-field origin that decision would be unjustifiable.
- **The key is not the identity**: after a rename the reference stays the same, the old key
  becomes an alias — and a merge collects aliases correctly.
- **A key change moves the record**: the layout hangs off the key, so `save` has to take the
  old file along. On the first run copies were left behind; the reconciler surfaced it
  rather than preventing it.
- **Two managers on one root directory see different index states**: whoever runs
  `organize` in a second process leaves the first index stale. That is exactly the case
  `reconcile` exists for — and the reason the index must never be authoritative.

## What stays open

- Conflict detection for concurrent writers (lockfile, foreign change via hash) is designed
  but not implemented.
- `cite` knows only two trivial styles; real CSL rendering needs citeproc.
- The PDF importer is a stand-in: it pretends metadata came from a PDF.
