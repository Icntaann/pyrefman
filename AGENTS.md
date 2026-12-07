# pyrefman — agent notes

`pyrefman` is a Python library that exposes a reference library as an API. Records are
CSL-JSON serialised as YAML; the index is derived; importers, resolvers, layouts,
repositories and renderers are plugins.

Read `GLOSSARY.md` and the ADRs in `docs/adr/` before touching the domain model.

## Working here

- Checks: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`,
  `uv run pytest`. The pre-commit hook runs the same four, so a commit that cannot pass CI
  cannot be made locally either.
- Docs: `uv sync --group docs`, then `uv run sphinx-build -W -b html docs .tmp/docs-build`.
  CI has a docs job that does the same; a warning fails it.
- **After every push, look at the result**: `gh run list --limit 1`. CI has failed twice while
  the local loop looked green, and nobody noticed until much later.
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
- The pre-commit hook refuses files outside `src/`, `tests/`, `docs/`, `.github/`,
  `.githooks/` and the root documents. If a file genuinely belongs somewhere else, widen the
  pattern in `.githooks/pre-commit` rather than skipping the hook.
- Shared test helpers live in `tests/support.py`; a helper copied into a second test file
  breaks twice when the layout changes.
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
version is immutable — fix forward with a new version. Build and upload plugins before the
core when a plugin requires the new core version.

## Agent skills

### Issue tracker

Issues and specs live as GitHub issues in `Icntaann/pyrefman`, driven through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles map one-to-one to label strings of the same name. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` at the root, ADRs in `docs/adr/`, specs in `docs/specs/`. See `docs/agents/domain.md`.
