# Design plan: checking that a library conforms to its layout

Status: draft for discussion · 2026-12-06

## The question

Two different things are being conflated:

1. **What happened?** A record or attachment disappeared, was edited outside the tool, or
   arrived from elsewhere. `reconcile()` answers this by comparing the cached index with the
   disk, and reports `missing`, `changed`, `adopted`, `orphaned`.
2. **Does the library follow its own rule?** A file exists and is unchanged, but sits in the
   wrong directory or carries a name the current layout would not produce. Nothing has
   happened — the convention simply moved.

Today only the first question is asked. `organize()` answers a third one, "put it right",
without reporting what was wrong.

The gap, reproduced: an attachment created under `{key}{ext}`, then a layout whose
`attachment_pattern` is `{year}-{key}{ext}`. `reconcile()` reports nothing, `organize()`
moves nothing, the file keeps its old name. A stray file inside a record's directory is
likewise invisible.

## Why this matters now

The default layout is `{id}`, so a default library cannot drift: nothing about the path
depends on a field that changes. The problem exists only for the layouts a user chooses —
`{key}`, `{year}-{key}` — and those are exactly the ones whose paths a person can read.
Supporting them "at least as well as JabRef, Calibre and Papis" is the requirement that
makes this a design question rather than a cleanup.

## The design space

| Option | Shape | Cost | Risk |
|---|---|---|---|
| **A. Grow `reconcile`** | a fifth bucket, `misplaced`, next to `missing`/`changed` | one field on an existing report | the command now answers two questions; a caller who only wants drift gets convention checks too |
| **B. Separate `check()`** | `check()` reports, `organize()` repairs, `reconcile()` stays about drift | one more method on the façade | another name to learn; the difference between `check` and `reconcile` needs stating in one sentence or it will be confused forever |
| **C. Flag on `reconcile`** | `reconcile(check_layout=True)` | no new name | a boolean that changes what the caller must read; easy to call and miss half the answer |
| **D. Let the Layout report** | `Layout.problems(reference) -> list[Finding]`; both commands consult it | puts conformance knowledge where the rule lives | a layout that answers questions about files needs filesystem access, which `Layout` has refused so far |

## Criteria for the decision

1. **One command, one question.** A caller should be able to predict what a report contains
   from the method name.
2. **The rule lives with the rule.** Whatever checks conformance should not re-derive the
   pattern — it must ask the same `Layout` that places the file.
3. **No silent repairs.** Every repair must be visible before it happens
   (`dry_run`) and reported after it (`OrganizeReport`).
4. **Nothing is deleted.** A file the library does not manage is never touched, whatever a
   check finds.
5. **A user must discover it.** Whichever shape wins, `reconcile`'s docstring must point at
   it — the failure mode is a user who runs the familiar command and concludes the library
   is fine.
6. **Cheap for the common case.** A default `{id}` library should not pay for conformance
   checking it cannot fail.

## Investigations — what the three actually do

### JabRef: five separate cleanup jobs

`CleanupWorker` dispatches one job per concern, and the concerns are deliberately kept apart:

| Job | Concern |
|---|---|
| `FIX_FILE_LINKS` (`FileLinksCleanup`) | only normalises the *format* of the `file` field — it does not check existence |
| `MOVE_PDF` (`MoveFilesCleanup`) | "Moves the file into the default file directory. Does *not* rename the file." |
| `RENAME_PDF` / `RENAME_PDF_ONLY_RELATIVE_PATHS` (`RenamePdfCleanup`) | renames to the name the configured pattern suggests |
| `MAKE_PATHS_RELATIVE` (`RelativePathsCleanup`) | absolute → relative |
| `CLEAN_UP_DELETED_LINKED_FILES` (`RemoveLinksToNotExistentFiles`) | a link to a missing file is **removed** |

Two conclusions: moving and renaming are separate jobs (D4 has an answer in practice), and a
missing file costs the *link*, never the entry.

### Calibre: a taxonomy with two permissions per category

`check_library.CHECKS` lists twelve categories, each with "can be deleted" and "can be
fixed":

```python
('missing_formats', _('Missing book formats'), False, True),
('extra_files',     _('Unknown files in books'),  True,  False),
('malformed_paths', _('Malformed book paths'),    False, True),
```

So Calibre distinguishes *unknown files* (deletable) from *missing formats* and *malformed
paths* (fixable, never deleted), and lets the user tick the categories in a dialog
(`gui2/dialogs/check_library.py`).

### Papis: fifteen checks, none of them about paths

`doctor` registers checks for files, missing keys, duplicated keys and values, BibTeX and
BibLaTeX types, `refs`, HTML codes and tags, field types, empty fields and string cleaning.
`files_check` is explicit: "Check whether the files of a document actually exist in the
filesystem", one error per missing file, with a fixer that removes the missing file from the
document.

**Nothing checks that a folder's name matches its `ref`.** Papis accepts the drift and leaves
the repair to `papis mv`.

### What that settles

| Case | JabRef | Calibre | Papis | → worth detecting here |
|---|---|---|---|---|
| missing file | yes (drops link) | yes | yes | **yes** |
| file in wrong directory | yes (move) | yes (malformed path) | no | **yes** |
| name not matching the pattern | yes (rename job) | yes | no | **yes** |
| foreign file in the library | no | yes (`extra_files`) | no | **yes**, reported only |
| folder name vs. metadata | n/a (key is identity) | yes | **no** | only for key-derived layouts |

One case no project repairs: two records claiming the same identity. It stays a finding, not
a repair.

## Decisions still to make

- **D1** Which shape (A, B, C or D), and what the word for it is: *check*, *verify*,
  *conform*, *doctor*. A good name states the question; `doctor` states the metaphor.
- **D2** The finding vocabulary. `misplaced`? Or reuse `changed` with a reason? The glossary
  grows either way and the term must earn its place.
- **D3** Scope of the check: record directory, record name (fixed), attachment names,
  attachment location, managed-file ownership, foreign files inside a record directory,
  empty directories, duplicate identities.
- **D4** Does `organize()` gain the power to rename attachments, or is renaming a separate
  repair? JabRef splits them (`MoveFilesCleanup` explicitly *does not* rename).
- **D5** What happens to foreign files inside a record directory: reported, moved aside,
  ignored with a note?

## Investigation before deciding

Facts still to gather, each from a primary source:

- **JabRef** — what `FileLinksCleanup` considers a broken link, and whether any cleanup job
  renames files to match a changed pattern.
- **Calibre** — what `check_library` classifies as an error versus a warning, and how a user
  triggers the repair.
- **Papis** — what `doctor`'s default checks cover (`keys-missing`, folder/ref mismatch?),
  and whether `mv --all` is the repair or a separate step.

The point is not to copy their shape but to know which of D3's cases they consider worth
detecting — a case nobody detects is likely not worth detecting.

## Sequence

1. ~~Gather the three investigations~~ — done, above.
2. Decide D1–D2 with the criteria, write an ADR (the shape is hard to reverse: it becomes
   the command users learn).
3. Settle D3–D5 as a spec paragraph plus a ticket with acceptance criteria, including the
   two reproduced failures as regression cases.
4. Implement; `organize(dry_run=True)` and the attachment dimension already exist as the
   repair half.

## Acceptance scenarios

The design is right when all of these hold:

- A library under `{id}` reports a clean check without touching the filesystem beyond a
  `stat` per record.
- An attachment whose name no longer matches the pattern is reported, and `organize()` gives
  it the name the current pattern produces.
- A foreign file inside a record directory is reported, and survives `organize()` untouched.
- A record moved by hand into the wrong directory is reported, and `organize()` puts it back
  without changing its content hash.
- Nothing in any of these paths deletes a file.

## Non-goals

- Validating records against the CSL schema (a different question, different command).
- Repairing attachments the library does not manage.
- Making a `{key}`-based layout as stable as `{id}` — the churn is the price of readable
  paths, and the documentation states it.
