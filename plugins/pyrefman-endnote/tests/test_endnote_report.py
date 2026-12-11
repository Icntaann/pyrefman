"""EndNote XML import at the façade: the report, the second title slot and encodings."""

from __future__ import annotations

from pathlib import Path

from endnote_support import manager_at, write

NO_TITLE = """\
<?xml version="1.0" encoding="UTF-8"?>
<xml>
    <records>
        <record>
            <ref-type name="Journal Article">17</ref-type>
            <contributors>
                <authors><author>Anonymous, A.</author></authors>
            </contributors>
            <dates><year>2001</year></dates>
        </record>
        <record>
            <ref-type name="Journal Article">17</ref-type>
            <titles><title>A record that has a title</title></titles>
            <dates><year>2002</year></dates>
        </record>
    </records>
</xml>
"""

UNMAPPED = """\
<?xml version="1.0" encoding="UTF-8"?>
<xml>
    <records>
        <record>
            <ref-type name="Journal Article">17</ref-type>
            <titles><title>First record</title></titles>
            <call-num>QA 76</call-num>
            <notes>some notes</notes>
        </record>
        <record>
            <ref-type name="Journal Article">17</ref-type>
            <titles><title>Second record</title></titles>
            <custom7>PMC1234</custom7>
            <notes>other notes</notes>
        </record>
    </records>
</xml>
"""

ALT_TITLE = """\
<?xml version="1.0" encoding="UTF-8"?>
<xml>
    <records>
        <record>
            <ref-type name="Journal Article">17</ref-type>
            <titles>
                <title>An article with only an alternative container title</title>
                <alt-title>Ecology</alt-title>
            </titles>
        </record>
        <record>
            <ref-type name="Journal Article">17</ref-type>
            <titles><title>An article with only a periodical block</title></titles>
            <periodical><full-title>Journal of Ecology</full-title></periodical>
        </record>
    </records>
</xml>
"""

NUMBER_TYPED = """\
<?xml version="1.0" encoding="UTF-8"?>
<xml>
    <records>
        <record>
            <ref-type name="Zeitschriftenaufsatz">17</ref-type>
            <titles><title>A record whose type name this reader does not know</title></titles>
        </record>
    </records>
</xml>
"""

ENCODED = """\
<?xml version="1.0" encoding="UTF-8"?>
<xml>
    <records>
        <record>
            <ref-type name="Book">6</ref-type>
            <titles><title>Über die Größe der Dinge</title></titles>
            <publisher>Müller Verlag</publisher>
        </record>
    </records>
</xml>
"""


def test_a_record_without_a_title_is_reported_with_its_position(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.xml", NO_TITLE))

    assert len(report.added) == 1, report.warnings
    assert [reference.fields["title"] for reference in manager.find("title")] == [
        "A record that has a title"
    ]
    assert any("record 1" in line and "no title" in line for line in report.warnings), (
        report.warnings
    )


def test_unmapped_elements_are_named_once_across_the_file(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.xml", UNMAPPED))

    unmapped = [line for line in report.warnings if "unmapped element" in line]
    assert len(unmapped) == 1, report.warnings
    assert "call-num" in unmapped[0]
    assert "custom7" in unmapped[0]
    assert "notes" in unmapped[0]


def test_alternative_title_slots_fill_an_absent_secondary_title(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.xml", ALT_TITLE))

    alternative = manager.find("alternative container title")[0]
    assert alternative.fields["container-title"] == "Ecology"
    periodical = manager.find("only a periodical block")[0]
    assert periodical.fields["container-title"] == "Journal of Ecology"


def test_an_unknown_type_name_falls_back_to_its_number(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.xml", NUMBER_TYPED))

    # The title holds the word "not", which the grammar reserves for negation, so the
    # phrase that names the record is quoted to be searched as text.
    reference = manager.find('"type name this reader does not know"')[0]
    assert reference.type == "article-journal"
    assert any("Zeitschriftenaufsatz" in line for line in report.warnings), report.warnings


def test_an_xml_root_without_records_is_reported_not_read_as_an_empty_library(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.xml", "<xml><data/></xml>"))

    assert report.added == []
    assert any("no <records>" in line for line in report.warnings), report.warnings


def test_a_file_that_is_not_well_formed_xml_becomes_a_report_line(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.xml", "<xml><records>"))

    assert report.added == []
    assert any("unreadable XML" in line for line in report.warnings), report.warnings


def test_a_utf16_export_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "in.xml"
    path.write_bytes(ENCODED.encode("utf-16"))

    manager.import_from(path)

    reference = manager.find("Größe")[0]
    assert reference.fields["title"] == "Über die Größe der Dinge"
    assert reference.fields["publisher"] == "Müller Verlag"


def test_a_windows_1252_export_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = tmp_path / "in.xml"
    path.write_bytes(ENCODED.encode("cp1252"))

    manager.import_from(path)

    reference = manager.find("Größe")[0]
    assert reference.fields["title"] == "Über die Größe der Dinge"
    assert reference.fields["publisher"] == "Müller Verlag"
