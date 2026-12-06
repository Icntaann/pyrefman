# pyrefman

Reference management as a Python library.

Records are CSL-JSON serialised as YAML, the index is derived and disposable, and everything
that talks to the outside world — importers, exporters, resolvers, enrichers, layouts,
repositories, renderers — is a plugin.

**Status: alpha.** The v1 ticket set is implemented, but the API can still change between
alpha releases and nothing is promised about data migration. Use it, expect to re-read the
release notes.

**What works today:**

- create references and find them again; records land on disk as `refman.csl.yaml`
- import BibTeX and BibLaTeX and export BibLaTeX through the `pyrefman-bibtex` plugin,
  folding duplicates instead of adding them twice
- merge two references with per-field precedence and a report of every disagreement
- attach files, change the filing layout, move the library onto it
- report drift between records and index without deleting anything
- create a reference from a DOI or arXiv identifier through a resolver plugin
- render author-year and numeric citations
- discover plugins through entry points, or register them directly
- swap the file store for SQLite when the properties of files are not wanted

`docs/specs/pyrefman-v1.rst` records what was built and where it deliberately stops. The
five plugins — BibTeX, CSL-JSON, Crossref, arXiv, PDF — ship from this repository, each as
its own package under `plugins/`. The core installs and works without any of them; install
the ones you need, e.g. `pip install pyrefman pyrefman-bibtex`.

## License

MIT. See [LICENSE](LICENSE).

## Where to look

- `docs/specs/pyrefman-v1.rst` — the specification and its user stories
- `docs/adr/` — the decisions behind it, with the rejected alternatives
- `plugins/` — the Crossref, arXiv and PDF packages, each installable on its own
- `GLOSSARY.md` — the vocabulary the spec and the code use
- `docs/agents/` — how the engineering skills operate in this repo
- branch `prototype/refman-proto` — the throwaway prototype that answered the open questions

## Issue tracker

Work is tracked as GitHub issues: the specification is #1, the implementation tickets hang
off it as sub-issues with native blocking edges.
