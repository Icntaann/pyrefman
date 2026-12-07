"""EndNote text parsing: the importer's work as a function, without a file.

A resolver that receives XML or tagged text over HTTP can reuse the parsing instead of
writing a temporary file; the function dispatches on the content like ``load()`` does.
"""

from __future__ import annotations

from pyrefman_endnote import entries_from_text

TAGGED = "%0 Book\n%T A record from tagged text\n"

XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<xml>
    <records>
        <record>
            <ref-type name="Book">6</ref-type>
            <titles><title>A record from XML text</title></titles>
        </record>
    </records>
</xml>
"""


def test_entries_from_text_reads_tagged_text() -> None:
    entries, warnings = entries_from_text(TAGGED)

    assert [entry.fields["title"] for entry in entries] == ["A record from tagged text"]
    assert warnings == []


def test_entries_from_text_reads_xml_text() -> None:
    entries, warnings = entries_from_text(XML)

    assert [entry.fields["title"] for entry in entries] == ["A record from XML text"]
    assert warnings == []
