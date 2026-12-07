"""CSL YAML in both directions: the layout JabRef writes, and the other YAML dialect.

Both CSL YAML and Hayagriva use ``.yaml``, so the file's content decides which importer
reads it. These tests hold one plugin at the façade and, where detection is the subject, a
stub for the other dialect — the real Hayagriva plugin has its own tests.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest
import yaml
from csl_support import manager_at, write
from pyrefman_csl import CslYamlImporter

from pyrefman import ReferenceManager
from pyrefman.core.selection import Signature
from pyrefman.plugins import Registry

JABREF = """\
---
references:
- id: test
  type: article
  author:
  - literal: "Test Author"
  title: "Test Title"
  issued: 2020-10-14
  url: http://example.com
"""


def test_a_jabref_yaml_file_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.yaml", JABREF))

    assert len(report.added) == 1, report.warnings
    reference = manager.find("Test Title")[0]
    assert reference.citation_key == "test"
    assert reference.type == "article"
    assert reference.fields["author"] == [{"literal": "Test Author"}]
    assert reference.fields["issued"] == {"date-parts": [[2020, 10, 14]]}, (
        "JabRef's scalar date becomes CSL date-parts, with integer parts"
    )
    assert reference.fields["URL"] == "http://example.com"


def test_the_document_marker_is_optional(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.yaml", JABREF.removeprefix("---\n")))

    assert len(report.added) == 1, report.warnings


def test_an_item_without_a_type_is_skipped_and_named(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
references:
- id: untyped
  title: No type here
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert report.added == []
    assert any("no type" in warning for warning in report.warnings)


def test_model_owned_custom_keys_are_not_taken_from_a_file(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
references:
- id: test
  type: article
  title: Test Title
  custom:
    refman:
      aliases: [old2020]
      attachments: []
      identifiers:
        arxiv: "2101.00001"
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    reference = manager.find("Test Title")[0]
    assert reference.aliases == [], "a file may not make a record answer to other keys"
    assert reference.refman_extra["identifiers"] == {"arxiv": "2101.00001"}
    assert any("aliases" in warning and "attachments" in warning for warning in report.warnings)


def test_export_writes_a_references_root_with_csl_items(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "Über Widgets",
            "author": [{"family": "Müller", "given": "Jana"}],
            "issued": {"date-parts": [[2020, 5, 1]]},
            "DOI": "10.1234/widgets",
            "URL": "https://example.com/widgets",
        },
        type="article-journal",
        key="muller2020",
    )

    written = manager.export_to(tmp_path / "out.yaml", fmt="csl-yaml")

    text = written.read_text(encoding="utf-8")
    assert text.startswith("---\nreferences:\n"), "the layout JabRef's begin layout writes"
    document = yaml.safe_load(text)
    item = document["references"][0]
    assert item["id"] == "muller2020", "the citation key is the item's id"
    assert item["type"] == "article-journal"
    assert item["title"] == "Über Widgets", "unicode stays readable"
    assert item["doi"] == "10.1234/widgets", "the layout spells doi in lower case"
    assert item["url"] == "https://example.com/widgets", "the layout spells url in lower case"
    assert item["author"] == [{"family": "Müller", "given": "Jana"}], (
        "CSL name objects, unlike JabRef's literal-only form"
    )
    assert item["issued"] == date(2020, 5, 1), (
        "JabRef's scalar date shape, which the importer reads back"
    )
    assert "DOI" not in item and "URL" not in item


def test_export_writes_scalar_dates_at_the_record_precision(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "Year", "issued": {"date-parts": [[2020]]}}, key="year")
    manager.add({"title": "Month", "issued": {"date-parts": [[2020, 5]]}}, key="month")
    manager.add({"title": "Day", "issued": {"date-parts": [[2020, 5, 1]]}}, key="day")

    written = manager.export_to(tmp_path / "out.yaml", fmt="csl-yaml")

    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    items = {item["id"]: item for item in document["references"]}
    assert items["year"]["issued"] == 2020
    assert items["month"]["issued"] == "2020-05"
    assert items["day"]["issued"] == date(2020, 5, 1)
    assert "issued: 2020-05-01" in written.read_text(encoding="utf-8"), (
        "a full date is a YAML date, unquoted, as JabRef writes it"
    )


def test_every_date_field_is_written_as_a_scalar(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "Dates",
            "issued": {"date-parts": [[2020, 5, 1]]},
            "accessed": {"date-parts": [[2021, 6, 2]]},
            "event-date": {"date-parts": [[2019]]},
        },
        key="dates",
    )

    written = manager.export_to(tmp_path / "out.yaml", fmt="csl-yaml")

    item = yaml.safe_load(written.read_text(encoding="utf-8"))["references"][0]
    assert item["issued"] == date(2020, 5, 1)
    assert item["accessed"] == date(2021, 6, 2)
    assert item["event-date"] == 2019


def test_a_library_survives_a_round_trip(tmp_path: Path) -> None:
    source = manager_at(tmp_path / "source")
    source.add(
        {
            "title": "On Widgets",
            "author": [{"family": "Smith", "given": "Jane"}],
            "issued": {"date-parts": [[2020]]},
            "DOI": "10.1234/widgets",
        },
        type="article-journal",
        key="smith2020",
    )
    exported = source.export_to(tmp_path / "out.yaml", fmt="csl-yaml")

    target = manager_at(tmp_path / "target")
    report = target.import_from(exported)

    assert report.warnings == [], "our own output imports without a refusal line"
    reference = target.find("widgets")[0]
    assert reference.citation_key == "smith2020"
    assert reference.type == "article-journal"
    assert reference.fields["author"] == [{"family": "Smith", "given": "Jane"}]
    assert reference.fields["issued"] == {"date-parts": [[2020]]}
    assert reference.fields["DOI"] == "10.1234/widgets"


def test_the_importer_declares_the_agreed_signature_and_priority() -> None:
    importer = CslYamlImporter()

    (signature,) = importer.signatures
    assert signature.kind == "regex"
    assert importer.priority == 0, "the agreed priority; Hayagriva takes the lower one"
    for head in (
        "references:\n- id: test\n",
        "---\nreferences:\n- id: test\n",
        "# a comment\n\n---\nreferences:\n- id: test\n",
        "---\n\n# a comment\nreferences:\n- id: test\n",
    ):
        assert re.match(signature.value, head), "the marker is optional and comments may lead"
    assert re.match(signature.value, "zygos:\n  type: Article\n") is None, (
        "a Hayagriva entry must not match the CSL YAML signature"
    )
    assert re.match(signature.value, "# a comment\n---\nzygos:\n  type: Article\n") is None, (
        "leading comments and a marker do not make a Hayagriva entry CSL YAML"
    )
    assert re.match(signature.value, "intro\nreferences:\n- id: test\n") is None, (
        "anchored at the start: a later line does not count"
    )


@pytest.mark.parametrize(
    ("scalar", "parts"),
    [("2020", [2020]), (2020, [2020]), ("2020-10", [2020, 10]), ("2020/10/14", [2020, 10, 14])],
)
def test_a_partial_or_slash_separated_date_keeps_its_parts(
    tmp_path: Path, scalar: str | int, parts: list[int]
) -> None:
    manager = manager_at(tmp_path / "library")
    body = f"references:\n- id: test\n  type: article\n  title: Test Title\n  issued: {scalar}\n"

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert report.warnings == []
    assert manager.find("Test Title")[0].fields["issued"] == {"date-parts": [parts]}


def test_a_scalar_that_is_not_a_date_is_reported_and_left_out(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = "references:\n- id: test\n  type: article\n  title: Test Title\n  issued: someday\n"

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert len(report.added) == 1, "one bad field does not cost the record"
    assert "issued" not in manager.find("Test Title")[0].fields
    assert any("issued is not a date" in warning for warning in report.warnings)


def test_an_open_ended_date_parts_list_is_kept_without_a_warning(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
references:
- id: test
  type: article
  title: Test Title
  issued:
    date-parts: []
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert report.warnings == []
    assert manager.find("Test Title")[0].fields["issued"] == {"date-parts": []}


def test_a_utf16_file_imports(tmp_path: Path) -> None:
    path = tmp_path / "in.yaml"
    path.write_bytes(JABREF.encode("utf-16"))
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert manager.find("Test Title")[0].citation_key == "test"


def test_a_windows_1252_file_imports(tmp_path: Path) -> None:
    path = tmp_path / "in.yaml"
    path.write_bytes(JABREF.replace("Test Title", "Über Titel").encode("cp1252"))
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert manager.find("Über Titel")[0].fields["title"] == "Über Titel"


def test_a_hayagriva_file_is_named_and_yields_no_records(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
zygos:
    type: Article
    author:
        - Prekas, George
    title: "ZygOS: Achieving Low Tail Latency"
    date: 2017
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert report.added == [] and report.skipped
    assert any("Hayagriva" in warning for warning in report.warnings)


def test_an_unwrapped_hayagriva_entry_is_named_too(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
author:
- given-name: A. M.
  name: Turing
doi: 10.1112/plms/s2-42.1.230
title: On Computable Numbers
type: Article
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert report.added == [] and report.skipped
    assert any("Hayagriva" in warning for warning in report.warnings)


def test_a_yaml_that_is_neither_dialect_is_reported_not_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.yaml", "title: just a mapping\n"))

    assert report.added == [] and report.skipped
    (warning,) = [line for line in report.warnings if "in.yaml" in line]
    assert "CSL YAML" in warning and "Hayagriva" in warning, (
        "the report names both dialects instead of raising"
    )


def test_a_file_that_is_not_yaml_at_all_is_reported_not_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.yaml", "{neither: [yaml nor csl\n"))

    assert report.added == [] and report.skipped
    assert any("in.yaml" in warning for warning in report.warnings)


class HayagrivaLikeImporter:
    """A stand-in for ticket #30's plugin: a signature and a claim, no parser."""

    name = "hayagriva"
    extensions = (".yaml",)
    signatures = (Signature(kind="regex", value=r"(?m)^[A-Za-z0-9_.-]+:\s*$\n[ \t]+type:\s*\S+"),)
    priority = -1

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        from pyrefman.core.importing import ImportedEntry

        return [ImportedEntry(key="zygos", type="article", fields={"title": "ZygOS"})], []


def manager_with_both(root: Path) -> ReferenceManager:
    registry = Registry()
    registry.register("importers", CslYamlImporter())
    registry.register("importers", HayagrivaLikeImporter())
    return ReferenceManager(root, registry=registry)


def test_a_csl_yaml_file_selects_the_csl_yaml_importer(tmp_path: Path) -> None:
    manager = manager_with_both(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.yaml", JABREF))

    assert report.added
    assert manager.find("Test Title"), "the CSL YAML importer read the file"


def test_a_comment_and_a_marker_before_the_root_still_select_csl_yaml(
    tmp_path: Path,
) -> None:
    hayagriva = pytest.importorskip("pyrefman_hayagriva")
    registry = Registry()
    registry.register("importers", CslYamlImporter())
    registry.register("importers", hayagriva.HayagrivaImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    body = "# a comment\n\n---\nreferences:\n- id: test\n  type: article\n  title: Test Title\n"

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert len(report.added) == 1, report.warnings
    assert manager.find("Test Title")[0].citation_key == "test"


def test_a_real_hayagriva_file_still_selects_hayagriva(
    tmp_path: Path,
) -> None:
    hayagriva = pytest.importorskip("pyrefman_hayagriva")
    registry = Registry()
    registry.register("importers", CslYamlImporter())
    registry.register("importers", hayagriva.HayagrivaImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    body = 'zygos:\n    type: Article\n    title: "ZygOS"\n'

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert len(report.added) == 1, report.warnings
    assert manager.find("ZygOS")[0].citation_key == "zygos"


def test_a_hayagriva_signature_beats_the_yaml_mapping_fallback(tmp_path: Path) -> None:
    manager = manager_with_both(tmp_path / "library")
    body = """\
zygos:
    type: Article
    title: "ZygOS"
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert report.warnings == [], "a signature decided; no heuristic ran"
    assert manager.find("ZygOS"), "the Hayagriva signature claimed its own file"


def test_the_mapping_fallback_claims_a_file_neither_signature_matched(tmp_path: Path) -> None:
    manager = manager_with_both(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.yaml", "title: just a mapping\n"))

    assert report.added == [] and report.skipped
    assert any("CSL YAML" in warning and "Hayagriva" in warning for warning in report.warnings), (
        "the fallback reports rather than letting choose() raise"
    )


def test_the_sniff_refuses_bytes_that_are_not_a_yaml_mapping() -> None:
    importer = CslYamlImporter()

    assert importer.sniff("title: a mapping\n") is True
    assert importer.sniff("---\ntitle: a mapping\n") is True
    assert importer.sniff("# a comment\n\n---\nreferences:\n- id: test\n") is True, (
        "comments and blank lines may precede the marker and the root"
    )
    assert importer.sniff("") is False
    assert importer.sniff("- just\n- a list\n") is False
    assert importer.sniff("TY  - JOUR\nTI  - A record\n") is False


def test_an_unknown_export_format_names_what_is_missing(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    with pytest.raises(ValueError, match="no exporter for 'ris'"):
        manager.export_to(tmp_path / "out.ris", fmt="ris")
