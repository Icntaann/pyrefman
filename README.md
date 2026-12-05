# pyrefman

Reference management as a Python library.

Records are CSL-JSON serialised as YAML, the index is derived and disposable, and everything
that talks to the outside world — importers, resolvers, enrichers, layouts, repositories,
renderers — is a plugin.

**Status:** early implementation. The first tracer bullet is in place — a package skeleton that
writes a CSL record to disk and reads it back. The remaining work is tracked as issues.

## Where to look

- `docs/specs/pyrefman-v1.md` — the specification and its user stories
- `docs/adr/` — the decisions behind it, with the rejected alternatives
- `GLOSSARY.md` — the vocabulary the spec and the code use
- `docs/agents/` — how the engineering skills operate in this repo
- branch `prototype/refman-proto` — the throwaway prototype that answered the open questions

## Issue tracker

Work is tracked as GitHub issues: the specification is #1, the implementation tickets hang
off it as sub-issues with native blocking edges.
