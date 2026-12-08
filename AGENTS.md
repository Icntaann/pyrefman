# pyrefman — agent notes

`pyrefman` is a Python library that exposes a reference library as an API. Records are
CSL-JSON serialised as YAML; the index is derived; importers, exporters, resolvers,
identifier kinds, layouts and repositories are plugins.

Read `GLOSSARY.md` and the ADRs in `docs/adr/` before touching the domain model.

## Working here

- First run `scripts/dev-setup.sh` in a checkout or worktree, then `scripts/check.sh`.
  The check runs ruff, mypy, the core suite, every plugin suite in one process and the
  warning-free docs build; it fails when that build changes tracked generated files. The
  pre-commit hook runs the four code checks only.
- With a PR open, `gh pr checks --watch` is the direct CI signal; after a plain push,
  `gh run list --limit 1`. CI has failed twice while the local loop looked green.
- Docs only: `scripts/check.sh --docs-only` after setup.
- Long files: write a skeleton under 40 lines, then extend it with `edit` in blocks under
  150. A single `write` carrying a few hundred lines fails at the provider and costs a turn.
- **Text with quotes or backticks goes into a file under `.tmp/`, not into `python3 -c`.** A
  single `'` in the payload ends the shell string; a backtick runs a command. Both have
  silently mangled a script here.
- **Install the core first, then the plugins.** `uv pip install -e .` and only then
  `uv pip install -e ./plugins/<name>`: with the editable core in place, a plugin's
  `pyrefman>=…` constraint is satisfied locally and nothing is fetched from PyPI. The other
  order pulls a released core (or fails outright when a plugin needs an unpublished version),
  and tests then run against a release. `tests/test_documentation_contract.py` fails if the
  imported package is not the tree.
- The pre-commit hook refuses files outside `src/`, `tests/`, `plugins/`, `docs/`,
  `scripts/`, `.github/`, `.githooks/` and the root documents. If a file genuinely belongs
  somewhere else, widen the pattern in `.githooks/pre-commit` rather than skipping the hook.
- Shared test helpers live in `tests/support.py`; a helper copied into a second test file
  breaks twice when the layout changes. A plugin's helper gets a package-specific name
  (`ris_support.py`, not `support.py`): all plugin suites run in one pytest process, and a
  shared module name silently imports the first one.
- Every mapping table is a contract and gets two tests: one that walks its rows through the
  parser or writer, and a frozen `test_<name>_table_contract.py` holding the mapping as
  literals. The row walk catches a row the code stops consulting; the frozen copy catches a
  row that changed, which is why a deliberate edit must fail there.
- Every public class, function and method carries NumPy-style documentation;
  `tests/test_docstring_contract.py` fails for a new one that has none, and for one whose
  docstring has no `Parameters`/`Returns`/`Attributes` section. Write what this
  implementation does, not a restatement of the port it satisfies.
- **Planning stays out of the repo and off GitHub.** Format surveys, roadmaps, comparisons
  and options are answers, not artefacts: they go in the reply or under `.tmp/` and are never
  committed or pushed. Only commit an analysis when the request names the file it belongs in.
  Design documents that *are* wanted belong in `docs/specs/` like any other decision.

## Publishing

`$HOME/.pypirc` holds a PyPI token. Never print it; hand it to a tool instead. `twine` is installed
as a tool (`uv tool install twine`, so it lives in `$HOME/.local/bin`) and reads the file directly:

```sh
twine upload dist/*                        # --skip-existing re-checks without uploading
```

`uv publish` does not read `.pypirc`, so it takes the token through the environment:

```sh
export UV_PUBLISH_TOKEN="$(python3 -c "import configparser,pathlib;c=configparser.ConfigParser();c.read(pathlib.Path.home()/'.pypirc');print(c['pypi']['password'])")"
uv publish
```

To cut a release: bump `version` in each package's `pyproject.toml`, add a `CHANGELOG.md` entry,
run `uv build` in each directory, then upload `dist/` and each `plugins/*/dist/`. A published
version is immutable — fix forward with a new version. Build every package first, then upload
the core before any plugin that requires it: a plugin pinned to an unpublished core cannot be
installed.

## Agent skills

### Format fixtures

Real RIS, CSL YAML, Hayagriva and BibLaTeX inputs in the workspace are listed in `docs/agents/fixtures.md`.

### Issue tracker

Issues and specs live as GitHub issues in `Icntaann/pyrefman`, driven through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles map one-to-one to label strings of the same name. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` at the root, ADRs in `docs/adr/`, specs in `docs/specs/`. See `docs/agents/domain.md`.
