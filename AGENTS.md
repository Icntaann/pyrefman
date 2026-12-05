# pyrefman — agent notes

`pyrefman` is a Python library that exposes a reference library as an API. Records are
CSL-JSON serialised as YAML; the index is derived; importers, resolvers, layouts,
repositories and renderers are plugins.

Read `GLOSSARY.md` and the ADRs in `docs/adr/` before touching the domain model.

## Agent skills

### Issue tracker

Issues and specs live as GitHub issues in `Icntaann/pyrefman`, driven through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles map one-to-one to label strings of the same name. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` at the root, ADRs in `docs/adr/`, specs in `docs/specs/`. See `docs/agents/domain.md`.
