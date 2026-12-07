"""Adding a plugin directory must be enough for every check to see it.

Three hand-written lists had already drifted: the type checker had forgotten
``pyrefman-csl``. These tests read the configuration files as data and fail when one of
them enumerates plugins instead of discovering them.
"""

from __future__ import annotations

import importlib.util
import sys
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_SOURCES = sorted((ROOT / "plugins").glob("*/src"))


def test_the_plugins_tree_is_not_empty() -> None:
    assert PLUGIN_SOURCES, "the tests below would pass vacuously"


def test_mypy_checks_every_plugin_source_tree() -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    checked = {
        path.resolve() for pattern in config["tool"]["mypy"]["files"] for path in ROOT.glob(pattern)
    }

    missing = [str(path) for path in PLUGIN_SOURCES if path.resolve() not in checked]
    assert missing == [], f"mypy does not check: {', '.join(missing)}"


def test_ci_installs_and_tests_plugins_from_a_glob() -> None:
    workflow = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    )
    steps = {
        step["name"]: step["run"] for step in workflow["jobs"]["check"]["steps"] if "run" in step
    }
    assert steps == {
        "Install": "scripts/dev-setup.sh --no-docs",
        "Check": "scripts/check.sh --no-docs",
    }, "the check job must use the shared setup and check scripts"

    setup = (ROOT / "scripts" / "dev-setup.sh").read_text(encoding="utf-8")
    assert "plugins/*/" in setup, "setup must find plugins by glob"
    assert "plugins/pyrefman-" not in setup, "setup still names a plugin"

    check = (ROOT / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "plugins/*/tests" in check, "the check must run every plugin suite"
    assert "plugins/pyrefman-" not in check, "check still names a plugin"


def test_docs_dependencies_are_a_declared_group() -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    docs = config["dependency-groups"]["docs"]
    names = {dependency.split(">=")[0].strip() for dependency in docs}

    assert {"sphinx", "numpydoc", "myst-parser", "pydata-sphinx-theme"} <= names, (
        "the docs build must be installable from one dependency group"
    )


def test_ci_builds_the_docs_from_that_group() -> None:
    workflow = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    )
    steps = {
        step["name"]: step["run"] for step in workflow["jobs"]["docs"]["steps"] if "run" in step
    }
    assert steps == {
        "Install": "scripts/dev-setup.sh",
        "Build docs": "scripts/check.sh --docs-only",
    }, "the docs job must use the shared setup and docs check"

    setup = (ROOT / "scripts" / "dev-setup.sh").read_text(encoding="utf-8")
    assert "--group docs" in setup, "setup must install the docs group by default"

    check = (ROOT / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "sphinx-build -W" in check, "docs warnings must fail the job"
    assert "docs/generated" in check, "the docs build must leave the tracked tree clean"


def test_the_docs_import_every_plugin_without_a_per_package_entry() -> None:
    conf = (ROOT / "docs" / "conf.py").read_text(encoding="utf-8")

    assert 'glob("*/src")' in conf, "docs must discover plugin source trees"
    assert "plugins/pyrefman-" not in conf, "docs still name a plugin package"


def test_importing_the_docs_config_puts_every_plugin_on_the_path() -> None:
    spec = importlib.util.spec_from_file_location("docs_conf_under_test", ROOT / "docs" / "conf.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    before = list(sys.path)
    try:
        spec.loader.exec_module(module)
        on_path = {Path(entry).resolve() for entry in sys.path if entry}
    finally:
        sys.path[:] = before

    missing = [str(path) for path in PLUGIN_SOURCES if path.resolve() not in on_path]
    assert missing == [], f"the docs build cannot import: {', '.join(missing)}"
