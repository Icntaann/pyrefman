# Publishing

When you cut a release of the core or of a plugin. This is a reference, not a step in every
session: only a release touches it.

`$HOME/.pypirc` holds a PyPI token. Never print it; hand it to a tool instead. `twine` is
installed as a tool (`uv tool install twine`, so it lives in `$HOME/.local/bin`) and reads
the file directly:

```sh
twine upload dist/*                        # --skip-existing re-checks without uploading
```

`uv publish` does not read `.pypirc`, so it takes the token through the environment:

```sh
export UV_PUBLISH_TOKEN="$(python3 -c "import configparser,pathlib;c=configparser.ConfigParser();c.read(pathlib.Path.home()/'.pypirc');print(c['pypi']['password'])")"
uv publish
```

To cut a release: bump `version` in each package's `pyproject.toml`, add a `CHANGELOG.md`
entry, run `uv build` in each directory, then upload `dist/` and each `plugins/*/dist/`. A
published version is immutable — fix forward with a new version. Build every package first,
then upload the core before any plugin that requires it: a plugin pinned to an unpublished
core cannot be installed.
