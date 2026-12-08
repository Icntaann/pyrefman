"""Citations, and plugins that announce themselves from their own distribution."""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from support import FakeEntryPoint, stub_kind

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry
from pyrefman.plugins import GROUPS, Registry
from pyrefman.ports import Importer

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def library(tmp_path: Path) -> ReferenceManager:
    manager = ReferenceManager(tmp_path / "library")
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    return manager


# --- citations ---------------------------------------------------------------


def test_one_author_renders_author_and_year(tmp_path: Path) -> None:
    assert library(tmp_path).cite("smith2020") == "Smith (2020)"


def test_two_authors_are_joined(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {
            "title": "Widgets Together",
            "author": [{"family": "Smith", "given": "J."}, {"family": "Doe", "given": "J."}],
            "issued": {"date-parts": [[2021]]},
        },
        type="article-journal",
        key="together2021",
    )

    assert manager.cite("together2021") == "Smith & Doe (2021)"


def test_three_authors_collapse_to_et_al(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {
            "title": "Widgets Everywhere",
            "author": [
                {"family": "Smith", "given": "J."},
                {"family": "Doe", "given": "J."},
                {"family": "Roe", "given": "M."},
            ],
            "issued": {"date-parts": [[2022]]},
        },
        type="article-journal",
        key="many2022",
    )

    assert manager.cite("many2022") == "Smith et al. (2022)"


def test_numeric_style_uses_the_library_order(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(WIDGETS | {"title": "Later"}, type="article-journal", key="zed2021")

    assert manager.cite("smith2020", style="numeric") == "[1]"
    assert manager.cite("zed2021", style="numeric") == "[2]"


def test_a_missing_year_is_marked(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add({"title": "Undated", "author": [{"family": "Smith"}]}, key="undated")

    assert manager.cite("undated") == "Smith (n.d.)"


def test_an_unknown_style_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown citation style"):
        library(tmp_path).cite("smith2020", style="chicago")


# --- discovery ---------------------------------------------------------------


@dataclass
class FakeImporter:
    name: str = "fake"
    extensions: tuple[str, ...] = (".fake",)
    entries: list[ImportedEntry] = field(default_factory=list)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        return self.entries, []


def test_the_installed_bibtex_plugin_is_discovered(tmp_path: Path) -> None:
    registry = Registry().discover()

    assert "bibtex" in registry.importers
    assert registry.importers["bibtex"].extensions == (".bib",)
    assert "bibtex" in registry.of("exporters"), "the same package exports as well"


def test_a_broken_plugin_is_reported_and_does_not_stop_the_rest() -> None:
    def loader(group: str) -> list[FakeEntryPoint]:
        if group != "pyrefman.importers":
            return []
        return [
            FakeEntryPoint("broken", error=ImportError("missing dependency")),
            FakeEntryPoint("fake", factory=FakeImporter),
        ]

    registry = Registry().discover(loader=loader)

    assert list(registry.importers) == ["fake"]
    assert any(
        "broken" in warning and "missing dependency" in warning for warning in registry.warnings
    )


def test_explicit_registration_works_without_anything_installed() -> None:
    registry = Registry()
    registry.register("importers", FakeImporter())

    assert list(registry.importers) == ["fake"]


def test_a_managers_importers_come_from_its_registry(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", FakeImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert [importer.name for importer in manager.importers] == ["fake"]


def test_an_importer_registered_after_construction_is_used(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library", registry=Registry())
    assert manager.importers == []

    manager.registry.register("importers", FakeImporter())

    assert [importer.name for importer in manager.importers] == ["fake"]


def test_the_fake_importer_satisfies_the_protocol() -> None:
    assert isinstance(FakeImporter(), Importer)


def test_plugin_failures_reach_the_caller(tmp_path: Path) -> None:
    def loader(group: str) -> list[FakeEntryPoint]:
        if group != GROUPS["importers"]:
            return []
        return [FakeEntryPoint("broken", error=ImportError("missing"))]

    registry = Registry().discover(loader=loader)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert any("broken" in warning for warning in manager.plugin_warnings)


class FakeResolver:
    """A resolver that claims one scheme."""

    def __init__(self, name: str = "widgets", schemes: tuple[str, ...] = ("widget",)) -> None:
        self.name = name
        self.schemes = schemes

    def resolve(self, identifier: str) -> tuple[dict[str, object] | None, str | None]:
        return None, "not found"


def test_a_resolver_without_an_installed_kind_is_reported(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("resolvers", FakeResolver())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert manager.plugin_warnings == [
        "pyrefman.resolvers:widgets claims scheme 'widget' with no installed identifier kind"
    ]


def test_a_kind_without_an_installed_resolver_is_reported(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", stub_kind("arxiv"))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert manager.plugin_warnings == [
        (
            "pyrefman.identifiers:arxiv has no installed resolver; "
            "values of that scheme cannot be looked up"
        )
    ]


def test_a_healthy_kind_and_resolver_pair_is_silent(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", stub_kind("doi"))
    registry.register("resolvers", FakeResolver(name="doi", schemes=("doi",)))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert manager.plugin_warnings == []


def test_the_installed_plugins_pair_every_kind_with_a_resolver() -> None:
    assert Registry().discover().problems() == []


def test_reading_the_warnings_twice_reports_each_problem_once(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("resolvers", FakeResolver())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    expected = [
        "pyrefman.resolvers:widgets claims scheme 'widget' with no installed identifier kind"
    ]

    assert manager.plugin_warnings == expected
    assert manager.plugin_warnings == expected


def test_an_unknown_plugin_kind_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown plugin kind"):
        Registry().register("wizards", FakeImporter())


def test_a_resolver_without_a_kind_warns_when_the_library_opens(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("resolvers", FakeResolver())

    with pytest.warns(
        UserWarning,
        match="pyrefman.resolvers:widgets claims scheme 'widget' with no installed identifier kind",
    ):
        ReferenceManager(tmp_path / "library", registry=registry)


def test_a_kind_without_a_resolver_warns_when_the_library_opens(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", stub_kind("arxiv"))

    with pytest.warns(UserWarning, match="pyrefman.identifiers:arxiv has no installed resolver"):
        ReferenceManager(tmp_path / "library", registry=registry)


def test_a_healthy_stub_registry_opens_without_a_warning(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", stub_kind("doi"))
    registry.register("resolvers", FakeResolver(name="doi", schemes=("doi",)))

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        ReferenceManager(tmp_path / "library", registry=registry)


def test_the_installed_plugins_open_without_a_warning(tmp_path: Path) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        ReferenceManager(tmp_path / "library")


def test_a_problem_listed_twice_is_warned_about_once(tmp_path: Path) -> None:
    registry = Registry()
    registry.warnings.extend(["pyrefman.importers:broken failed to load (missing)"] * 2)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        ReferenceManager(tmp_path / "library", registry=registry)

    assert [str(warning.message) for warning in caught] == [
        "pyrefman.importers:broken failed to load (missing)"
    ]


class FakeExporter:
    """Stands in for a format the core knows nothing about."""

    name = "txt"
    extensions: tuple[str, ...] = (".txt",)

    def write(self, references: list, path: Path) -> Path:
        path.write_text(f"{len(references)} reference(s)", encoding="utf-8")
        return path


def test_export_goes_through_a_registered_exporter(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("exporters", FakeExporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    written = manager.export_to(tmp_path / "out.txt", fmt="txt")

    assert written.read_text(encoding="utf-8") == "1 reference(s)"


def test_export_says_what_is_missing_when_no_exporter_is_installed(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library", registry=Registry())

    with pytest.raises(ValueError, match="no exporter for 'bibtex'"):
        manager.export_to(tmp_path / "out.bib")
