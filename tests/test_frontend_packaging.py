"""Every frontend distribution carries the files, docs and wiring it needs.

Frontends are not plugins: they declare console scripts rather than entry points, they keep
their own documentation page in the guide, and the workspace setup installs them after the
core and the plugins. This turns that checklist into a test over ``frontends/*``.
"""

from __future__ import annotations

import importlib
import importlib.metadata
import importlib.util
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def frontend_projects() -> list[tuple[Path, dict[str, object]]]:
    """Every frontend directory with the ``[project]`` table of its ``pyproject.toml``."""
    found: list[tuple[Path, dict[str, object]]] = []
    for directory in sorted((ROOT / "frontends").glob("pyrefman-*")):
        config = tomllib.loads((directory / "pyproject.toml").read_text(encoding="utf-8"))
        found.append((directory, config["project"]))
    return found


FRONTENDS = frontend_projects()
FRONTEND_SOURCES = sorted((ROOT / "frontends").glob("*/src"))


def test_the_frontend_tree_is_not_empty() -> None:
    assert FRONTENDS, "the tests below would pass vacuously"
    assert FRONTEND_SOURCES, "the tests below would pass vacuously"


@pytest.mark.parametrize("frontend", FRONTENDS, ids=lambda frontend: frontend[0].name)
def test_a_frontend_ships_its_code_tests_and_documentation(
    frontend: tuple[Path, dict[str, object]],
) -> None:
    directory, project = frontend
    name = str(project["name"])
    version = str(project["version"])
    suffix = directory.name.removeprefix("pyrefman-")
    module = f"pyrefman_{suffix.replace('-', '_')}"

    for required in ("README.md", "LICENSE"):
        assert (directory / required).is_file(), f"{name} has no {required}"
    assert (directory / "tests").is_dir(), f"{name} has no tests"
    assert (directory / "src" / module).is_dir(), f"{name} has no src/{module} package"

    scripts = project.get("scripts")
    assert isinstance(scripts, dict) and scripts, f"{name} declares no console script"
    for target in scripts.values():
        assert str(target).split(":")[0] == module, f"{name} script points outside {module}"
    assert not project.get("entry-points"), f"{name} is a frontend, not a plugin"

    readme = (directory / "README.md").read_text(encoding="utf-8")
    assert "**Status: alpha.**" in readme, f"{name} README says no status"

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    mentions = [line for line in changelog.splitlines() if name in line]
    assert mentions, f"{name} is never mentioned in CHANGELOG.md"
    assert any(version in line for line in mentions), (
        f"{name} {version} is never named together in CHANGELOG.md"
    )


def cli_project() -> dict[str, object]:
    """The ``[project]`` table of ``frontends/pyrefman-cli/pyproject.toml``."""
    return tomllib.loads(
        (ROOT / "frontends" / "pyrefman-cli" / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]


def test_the_cli_package_declares_its_contract() -> None:
    project = cli_project()

    assert project["name"] == "pyrefman-cli"
    assert project["version"] == "0.1.0a1"
    assert project["requires-python"] == ">=3.11"
    assert project["license"] == "MIT"
    assert project["dependencies"] == ["pyrefman>=0.1.0a11"]
    assert project["scripts"] == {"pyrefman": "pyrefman_cli:main"}


def test_the_cli_version_constant_matches_its_project_table() -> None:
    module = importlib.import_module("pyrefman_cli")
    assert module.__version__ == str(cli_project()["version"])


@pytest.mark.parametrize("frontend", FRONTENDS, ids=lambda frontend: frontend[0].name)
def test_each_frontend_is_installed_with_the_scripts_it_declares(
    frontend: tuple[Path, dict[str, object]],
) -> None:
    _directory, project = frontend
    name = str(project["name"])
    try:
        installed = importlib.metadata.distribution(name)
    except importlib.metadata.PackageNotFoundError:
        pytest.fail(f"{name} is not installed; run scripts/dev-setup.sh")

    assert installed.version == str(project["version"]), (
        f"{name} {installed.version} is installed; the tree has {project['version']}; "
        "run scripts/dev-setup.sh"
    )
    scripts = project.get("scripts")
    assert isinstance(scripts, dict)
    installed_points = {(entry.group, entry.name): entry.value for entry in installed.entry_points}
    for entry_name, target in scripts.items():
        assert installed_points.get(("console_scripts", entry_name)) == target, (
            f"{name} is installed without console script {entry_name}; run scripts/dev-setup.sh"
        )
    assert not [entry for entry in installed.entry_points if entry.group.startswith("pyrefman.")]


def test_the_cli_readme_is_the_cli_guide_and_is_linked() -> None:
    directory = ROOT / "frontends" / "pyrefman-cli"
    page = DOCS / "cli.md"
    assert page.is_symlink(), "docs/cli.md is missing or not a symlink"
    assert page.resolve() == (directory / "README.md").resolve(), (
        "docs/cli.md does not point at the CLI README"
    )

    user_guide = (DOCS / "user_guide.rst").read_text(encoding="utf-8")
    index = (DOCS / "index.rst").read_text(encoding="utf-8")
    assert ":doc:`cli`" in user_guide, "docs/user_guide.rst does not link docs/cli.md"
    assert ":doc:`cli`" in index, "docs/index.rst does not link docs/cli.md"


def test_the_cli_readme_documents_the_whole_contract() -> None:
    readme = (ROOT / "frontends" / "pyrefman-cli" / "README.md").read_text(encoding="utf-8")

    for command in (
        "find",
        "show",
        "add",
        "import",
        "export",
        "cite",
        "rename",
        "merge",
        "attach",
        "organize",
        "update",
        "reconcile",
        "check",
        "plugins",
    ):
        assert f"### `{command}" in readme, f"README does not document the {command} command"

    for option in (
        "--library",
        "--json",
        "--version",
        "--title",
        "--author",
        "--year",
        "--type",
        "--key",
        "--field",
        "--clear-field",
        "--new-key",
        "--refresh-key",
        "--collection",
        "--origin",
        "--identifier",
        "--fmt",
        "--enrich",
        "--no-enrich",
        "--source",
        "--collections",
        "--style",
        "--yes",
        "--apply",
    ):
        assert f"`{option}" in readme, f"README does not document {option}"
    assert "`PYREFMAN_LIBRARY`" in readme
    assert "python -m pyrefman_cli" in readme

    for group in (
        "importers",
        "sources",
        "exporters",
        "resolvers",
        "layouts",
        "repositories",
        "identifiers",
    ):
        assert group in readme, f"README does not name the {group} plugin group"

    for code in ("0", "1", "2", "3"):
        assert f"`{code}`" in readme, f"README does not document exit code {code}"
    for error_code in ("usage", "not_found", "failed", "library"):
        assert f"`{error_code}`" in readme, f"README does not document the {error_code} code"

    assert "**Origin**" in readme and "**Source**" in readme
    assert "CSL field" in readme and "`--origin`" in readme and "`--source`" in readme
    assert "Without `--apply`" in readme and "Without `--yes`" in readme
    assert "interactive" in readme


def test_the_cli_is_wired_into_setup_check_mypy_and_docs() -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    checked = {
        path.resolve() for pattern in config["tool"]["mypy"]["files"] for path in ROOT.glob(pattern)
    }
    missing = [str(path) for path in FRONTEND_SOURCES if path.resolve() not in checked]
    assert missing == [], f"mypy does not check: {', '.join(missing)}"

    setup = (ROOT / "scripts" / "dev-setup.sh").read_text(encoding="utf-8")
    assert "frontends/pyrefman-cli" in setup, "setup does not install the CLI editable"
    assert setup.index("frontends/pyrefman-cli") > setup.index("plugins/*/"), (
        "the CLI must be installed after the core and plugins"
    )

    check = (ROOT / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "uv run pytest -q frontends/pyrefman-cli/tests" in check, (
        "check does not run the CLI suite"
    )
    assert "plugins/*/tests" in check, "check no longer runs every plugin suite"

    conf = (DOCS / "conf.py").read_text(encoding="utf-8")
    assert 'ROOT / "frontends"' in conf, "docs/conf.py does not discover frontend sources"
    assert 'glob("*/src")' in conf, "docs must discover frontend source trees by glob"


def test_importing_the_docs_config_puts_every_frontend_on_the_path() -> None:
    spec = importlib.util.spec_from_file_location(
        "docs_conf_frontend_under_test", ROOT / "docs" / "conf.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    before = list(sys.path)
    try:
        spec.loader.exec_module(module)
        on_path = {Path(entry).resolve() for entry in sys.path if entry}
    finally:
        sys.path[:] = before

    missing = [str(path) for path in FRONTEND_SOURCES if path.resolve() not in on_path]
    assert missing == [], f"the docs build cannot import: {', '.join(missing)}"


def test_the_pre_commit_allow_list_covers_frontends() -> None:
    hook = (ROOT / ".githooks" / "pre-commit").read_text(encoding="utf-8")
    allowed_line = next(line for line in hook.splitlines() if line.startswith("allowed="))
    assert "frontends/" in allowed_line
