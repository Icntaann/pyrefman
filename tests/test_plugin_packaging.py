"""Every plugin distribution carries the files and documentation it needs.

A plugin is more than its source tree: it needs an entry point, a README, a documentation
symlink and rows in the two documentation indexes, a changelog section and its own tests.
Those were hand-maintained checklists until a review found one had drifted; this turns the
checklist into a test over ``plugins/*``.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def plugin_projects() -> list[tuple[Path, dict[str, object]]]:
    """Every plugin directory with the ``[project]`` table of its ``pyproject.toml``."""
    found: list[tuple[Path, dict[str, object]]] = []
    for directory in sorted((ROOT / "plugins").glob("pyrefman-*")):
        config = tomllib.loads((directory / "pyproject.toml").read_text(encoding="utf-8"))
        found.append((directory, config["project"]))
    return found


PLUGINS = plugin_projects()


def test_the_plugin_tree_is_not_empty() -> None:
    assert PLUGINS, "the test below would pass vacuously"


@pytest.mark.parametrize("plugin", PLUGINS, ids=lambda plugin: plugin[0].name)
def test_a_plugin_ships_its_code_tests_and_documentation(
    plugin: tuple[Path, dict[str, object]],
) -> None:
    directory, project = plugin
    name = str(project["name"])
    version = str(project["version"])
    suffix = directory.name.removeprefix("pyrefman-")
    module = f"pyrefman_{suffix.replace('-', '_')}"

    for required in ("README.md", "LICENSE"):
        assert (directory / required).is_file(), f"{name} has no {required}"
    assert (directory / "tests").is_dir(), f"{name} has no tests"

    entry_points = project.get("entry-points")
    assert isinstance(entry_points, dict) and entry_points, f"{name} declares no entry point"
    for group, entries in entry_points.items():
        assert str(group).startswith("pyrefman."), f"{name} claims a foreign group {group}"
        assert isinstance(entries, dict) and entries, f"{name} has an empty {group} group"
        for target in entries.values():
            assert str(target).split(":")[0] == module, f"{name} points outside {module}"

    docs_page = DOCS / f"plugin-{suffix}.md"
    assert docs_page.is_symlink(), f"{name} has no docs/plugin-{suffix}.md symlink"
    assert docs_page.resolve() == (directory / "README.md").resolve(), (
        f"{name} docs point at the README"
    )

    plugins_rst = (DOCS / "plugins.rst").read_text(encoding="utf-8")
    assert name in plugins_rst, f"{name} is missing from docs/plugins.rst"
    assert f"plugin-{suffix}" in plugins_rst, f"plugin-{suffix} is missing from the toctree"

    api_rst = (DOCS / "api.rst").read_text(encoding="utf-8")
    assert name in api_rst, f"{name} is missing from docs/api.rst"

    conf = (DOCS / "conf.py").read_text(encoding="utf-8")
    assert module in conf, f"{module} is missing from docs/conf.py IMPLEMENTATIONS"

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    mentions = [line for line in changelog.splitlines() if name in line]
    assert mentions, f"{name} is never mentioned in CHANGELOG.md"
    assert any(version in line for line in mentions), (
        f"{name} {version} is never named together in CHANGELOG.md"
    )
