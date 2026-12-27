# Coding standards

What a reviewer checks that no linter can. `ruff`, `mypy --strict` and the test suite cover
the mechanical half; this file covers the judgement calls the reviews of the first nine
tickets kept finding.

## Tests

- **Assert values, not existence.** `assert manager.find("widgets")` passes for the wrong
  reference, the wrong count, and a library that returned everything. Name what you expect:
  `assert [reference.citation_key for reference in manager.find("widgets")] == ["smith2020"]`.
- **Go through the façade.** A test drives `ReferenceManager` and reads back return values
  or the state on disk. Reaching into `manager.repository`, a private attribute or the SQL
  schema couples the test to an implementation that is allowed to change. The exception is a
  test whose subject *is* the storage contract: say so in the test's name.
  `tests/test_facade_contract.py` enforces this and lists the storage-contract and
  collaborator modules allowed to read `repository`.
- **One behaviour per test, named after the behaviour.** A test called `test_renaming_…`
  that also asserts persistence is two tests waiting to fail for each other's reasons.
- **A failing test must fail for the reason it claims.** If you cannot make the test fail by
  breaking the code, it is not testing that code.
- **A detection test proves which importer ran.** Assert the record's provenance source or a
  stub's `loads`; a value both candidates would produce passes for the wrong reader.
- **A round trip asserts the value that could have changed.** A test that exports and
  re-imports asserts the type, title or key that a lossy path would drop, not that
  `import_from` added something; `assert report.added` passes for a record that came back
  wrong.
- **A refactor may not weaken an existing assertion.** An assertion that pins a behaviour
  stays exactly as it is while the code moves around it. If the behaviour genuinely
  changed, say so in the commit message and change that test there, on its own.
- **A frozen table copy is a contract, not duplicated code.** `AGENTS.md` requires every
  mapping table to have a `test_<name>_table_contract.py` holding the mapping as literals;
  that literal copy is intentional, so do not ask it to import the production constant.

## Reports, not exceptions

A domain-level failure (an unreadable record, an unresolvable identifier, a plugin that
will not load) is a `Report` in the result, not an exception. Exceptions are for a caller
who asked for something impossible: an unknown key, a bad argument, a refused rename.

## Public surface

- **Changing a method's signature or return type updates `docs/specs/` in the same commit.**
  The spec's API contract is the only place a caller can learn what `add()` accepts; a spec
  that describes last week's signature is worse than none.
- **A deviation from an ADR gets an ADR.** If the code contradicts a recorded decision, the
  decision is amended or superseded explicitly, never quietly outgrown.
- **A public dataclass a caller constructs is `kw_only`.** A positional field added later
  silently rebinds every earlier argument; `ImportReport`, `ImportedEntry`,
  `SourceRecord` and `SourceFile` are keyword-only for that reason, and a new one follows.

## Language

Names follow `GLOSSARY.md`. If the concept you need is missing there, that is a signal:
add the term or reconsider the concept rather than inventing a synonym in code.
