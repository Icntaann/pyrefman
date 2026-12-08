"""Every plugin distribution carries the files and documentation it needs.

A plugin is more than its source tree: it needs an entry point, a README, a documentation
symlink and rows in the two documentation indexes, a changelog section and its own tests.
Those were hand-maintained checklists until a review found one had drifted; this turns the
checklist into a test over ``plugins/*``.
"""

from __future__ import annotations

import ast
import re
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


#: The English word for a plugin count, because the prose on the API page spells it out.
_WORDS = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
)

#: The entry-point group of a plugin, and the port page its implementations are listed on.
_PORT_OF_GROUP = {
    "pyrefman.importers": "pyrefman.ports.Importer",
    "pyrefman.exporters": "pyrefman.ports.Exporter",
    "pyrefman.resolvers": "pyrefman.ports.Resolver",
}


def implementations() -> dict[str, list[str]]:
    """The ``IMPLEMENTATIONS`` map of ``docs/conf.py``, read without importing Sphinx."""
    tree = ast.parse((DOCS / "conf.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            getattr(target, "id", "") == "IMPLEMENTATIONS" for target in node.targets
        ):
            return ast.literal_eval(node.value)  # type: ignore[no-any-return]
    raise AssertionError("docs/conf.py no longer assigns IMPLEMENTATIONS")


def test_the_api_page_counts_every_plugin() -> None:
    """The prose names the number of packages, which drifts the moment one is added."""
    api_rst = (DOCS / "api.rst").read_text(encoding="utf-8")
    counted = re.search(r"The (\w+) plugins that ship from this repository", api_rst)

    assert counted is not None, "docs/api.rst no longer says how many plugins ship"
    assert counted.group(1) == _WORDS[len(PLUGINS)], (
        f"docs/api.rst says {counted.group(1)!r} plugins; the tree holds {len(PLUGINS)}"
    )


def test_each_plugin_gets_one_row_in_the_plugin_index() -> None:
    plugins_rst = (DOCS / "plugins.rst").read_text(encoding="utf-8")

    for directory, project in PLUGINS:
        name = str(project["name"])
        rows = plugins_rst.count(f"``{name}``")
        assert rows == 1, f"docs/plugins.rst names {name} {rows} times, not once"


def test_each_entry_point_gets_one_row_in_the_api_index() -> None:
    api_rst = (DOCS / "api.rst").read_text(encoding="utf-8")

    for directory, project in PLUGINS:
        name = str(project["name"])
        entry_points = project["entry-points"]
        expected = sum(len(entries) for entries in entry_points.values())
        rows = api_rst.count(f"``{name}``")
        assert rows == expected, (
            f"docs/api.rst names {name} {rows} times; it has {expected} entry point(s)"
        )


def test_every_entry_point_is_documented_on_its_port_page() -> None:
    documented = implementations()

    for directory, project in PLUGINS:
        module = f"pyrefman_{str(project['name']).removeprefix('pyrefman-').replace('-', '_')}"
        for group, entries in project["entry-points"].items():
            port = _PORT_OF_GROUP[group]
            for target in entries.values():
                qualified = f"{module}.{str(target).split(':')[1]}"
                assert qualified in documented.get(port, []), (
                    f"docs/conf.py does not list {qualified} under {port}"
                )


def test_the_port_pages_list_their_implementations_in_order() -> None:
    for port, entries in implementations().items():
        assert entries == sorted(entries), f"docs/conf.py lists {port} out of order"
