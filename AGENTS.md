# pyrefman — agent notes

`pyrefman` is a Python library that exposes a reference library as an API. Records are
CSL-JSON serialised as YAML; the index is derived; importers, resolvers, layouts,
repositories and renderers are plugins.

Read `GLOSSARY.md` and the ADRs in `docs/adr/` before touching the domain model.

## Working here

- Checks: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`,
  `uv run pytest`. CI runs them for both distributions on every push; there is no reason to guess.
- Long files: write a skeleton under 40 lines, then extend it with `edit` in blocks under
  150. A single `write` carrying a few hundred lines fails at the provider and costs a turn.
- The pre-commit hook refuses files outside `src/`, `tests/`, `docs/`, `.github/`,
  `.githooks/` and the root documents. If a file genuinely belongs somewhere else, widen the
  pattern in `.githooks/pre-commit` rather than skipping the hook.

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
run `uv build` in each directory, then upload `dist/`, `pyrefman-crossref/dist/` and `pyrefman-arxiv/dist/`. A
published version is immutable — fix forward with a new version.

## Agent skills

### Issue tracker

Issues and specs live as GitHub issues in `Icntaann/pyrefman`, driven through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles map one-to-one to label strings of the same name. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` at the root, ADRs in `docs/adr/`, specs in `docs/specs/`. See `docs/agents/domain.md`.
