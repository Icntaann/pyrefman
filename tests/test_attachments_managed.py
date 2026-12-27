"""Attachments are the library's files: copied in, moved with the record, removed with it."""

from __future__ import annotations

from pathlib import Path

import pytest
from support import paper

from pyrefman import ReferenceManager
from pyrefman.adapters import RECORD_NAME, DefaultLayout
from pyrefman.core.patterns import PatternError

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def test_a_renamed_key_takes_the_attachment_along(tmp_path: Path) -> None:
    # A key-derived layout must move the files when the key changes; the default layout
    # derives from the identity and has nothing to move.
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    attachment = manager.attach("smith2020", paper(tmp_path))

    manager.rename("smith2020", "smith-widgets-2020")

    moved = manager.find("smith-widgets-2020")[0].attachments[0]
    assert moved.path == "2020-smith-widgets-2020/widgets.pdf", "name follows the pattern"
    assert (tmp_path / moved.path).exists(), "the file moved with the record"
    assert not (tmp_path / attachment.path).exists()


def test_deleting_a_reference_in_merge_removes_its_file(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(
        {"title": "Widgets, extended", "DOI": "10.1234/widgets"},
        type="article-journal",
        key="smith-extended",
    )
    manager.attach("smith-extended", paper(tmp_path))
    doomed = tmp_path / "2020-smith-extended"

    manager.merge("smith2020", "smith-extended")

    assert not doomed.exists(), "the folded record's directory is gone"


def test_a_file_named_like_the_record_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}", rename_attachments=False)
    )
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    impostor = tmp_path / "refman.csl.yaml"
    impostor.write_bytes(b"not a record")

    with pytest.raises(ValueError, match="library's own file"):
        manager.attach("smith2020", impostor)


def test_two_files_with_one_name_get_a_hash_suffix(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    first = manager.attach("smith2020", paper(tmp_path / "one", "paper.pdf", b"first"))
    second = manager.attach("smith2020", paper(tmp_path / "two", "paper.pdf", b"second"))

    assert first.path != second.path
    assert second.path.endswith(".pdf")
    assert "-" in Path(second.path).stem, "collision broken by the hash"
    assert (tmp_path / first.path).read_bytes() == b"first"
    assert (tmp_path / second.path).read_bytes() == b"second"


def test_the_original_name_can_be_kept(tmp_path: Path) -> None:
    manager = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}", rename_attachments=False)
    )
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    attachment = manager.attach("smith2020", paper(tmp_path))

    assert attachment.path == "2020-smith2020/widgets.pdf"


def test_the_attachment_pattern_may_be_a_callable(tmp_path: Path) -> None:
    layout = DefaultLayout(
        tmp_path,
        "{year}-{key}",
        attachment_pattern=lambda key, original, ext, **_: f"{key}-{original}{ext}",
    )
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    attachment = manager.attach("smith2020", paper(tmp_path))

    assert attachment.path == "2020-smith2020/smith2020-widgets.pdf"


def test_the_directory_pattern_may_be_a_callable(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, pattern=lambda key, **_: f"by-key/{key}")
    manager = ReferenceManager(tmp_path, layout=layout)

    manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert (tmp_path / "by-key" / "smith2020" / "refman.csl.yaml").exists()


def test_fields_for_exposes_the_shared_raw_fields(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path)
    manager = ReferenceManager(tmp_path, layout=layout)
    reference = manager.add(
        {
            "title": "On Widgets",
            "author": [{"literal": "ACME Corp"}],
            "issued": {"date-parts": [[2020]]},
        },
        type="report",
        key="acme2020",
    )

    assert layout.fields_for(reference) == {
        "id": reference.id.replace("-", "")[:16],
        "given": "",
        "family": "ACME Corp",
        "year": "2020",
        "key": "acme2020",
        "type": "report",
    }


def test_a_directory_pattern_reads_raw_fields_across_nested_segments(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, "{given} {family}/{year}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(
        {
            "title": "On Widgets",
            "author": [{"family": "van der Berg", "given": "Mary Jane"}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="berg2020",
    )

    assert (tmp_path / "Mary_Jane_van_der_Berg" / "2020" / RECORD_NAME).exists()


def test_a_directory_pattern_allows_dots_in_safe_segments(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, pattern="{family}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(
        {
            "title": "On Widgets",
            "author": [{"family": "Smith.Jr"}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="smith2020",
    )

    assert (tmp_path / "Smith.Jr" / RECORD_NAME).exists()


def test_a_directory_pattern_guards_a_dot_only_segment(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, pattern="{family}/{year}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(
        {
            "title": "On Widgets",
            "author": [{"family": ".."}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="anon2020",
    )

    assert (tmp_path / "2020" / RECORD_NAME).exists()
    assert not (tmp_path.parent / RECORD_NAME).exists()


def test_a_directory_pattern_trims_dots_at_segment_edges(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, pattern="{family}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(
        {
            "title": "On Widgets",
            "author": [{"family": ".Report."}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="report2020",
    )

    assert (tmp_path / "Report" / RECORD_NAME).exists()


def test_an_attachment_pattern_trims_dots_at_the_edges(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{original}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    attachment = manager.attach("smith2020", paper(tmp_path, ".report.pdf"))

    assert attachment.path == "2020-smith2020/report.pdf"


def test_an_attachment_pattern_trims_a_trailing_dot(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{original}.")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    attachment = manager.attach("smith2020", paper(tmp_path))

    assert attachment.path == "2020-smith2020/widgets"


def test_a_directory_pattern_with_no_usable_segment_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="///"))

    with pytest.raises(PatternError, match="no usable"):
        manager.add(WIDGETS, type="article-journal", key="smith2020")


def test_a_directory_pattern_unknown_field_lists_available_fields(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{surname}"))

    with pytest.raises(PatternError, match="available: family, given, id, key, type, year"):
        manager.add(WIDGETS, type="article-journal", key="smith2020")


def test_missing_raw_fields_stay_empty_in_a_directory_pattern(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, pattern="{id}_{given}_{family}_{year}")
    manager = ReferenceManager(tmp_path, layout=layout)

    reference = manager.add({"title": "Anonymous"}, type="document", key="anon")

    expected = reference.id.replace("-", "")[:16]
    assert (tmp_path / expected / RECORD_NAME).exists()


def test_an_attachment_pattern_never_nests_with_a_slash(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="sub/{original}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    attachment = manager.attach("smith2020", paper(tmp_path))

    assert attachment.path == "2020-smith2020/sub_widgets.pdf"
    assert not (tmp_path / "2020-smith2020" / "sub").exists()


def test_an_attachment_pattern_with_no_usable_name_is_refused(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="...")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(PatternError, match="no usable"):
        manager.attach("smith2020", paper(tmp_path))


def test_an_attachment_pattern_unknown_field_lists_available_fields(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{surname}{ext}")
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(
        PatternError,
        match="available: ext, family, given, id, key, original, type, year",
    ):
        manager.attach("smith2020", paper(tmp_path))


def test_a_directory_callable_receives_raw_fields_without_renormalizing(
    tmp_path: Path,
) -> None:
    layout = DefaultLayout(
        tmp_path,
        pattern=lambda given, family, year, **_: f"{given} {family}/{year}",
    )
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(
        {
            "title": "On Widgets",
            "author": [{"family": "van der Berg", "given": "Mary Jane"}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="berg2020",
    )

    assert (tmp_path / "Mary Jane van der Berg" / "2020" / RECORD_NAME).exists()


def test_an_attachment_callable_receives_raw_fields_without_renormalizing(
    tmp_path: Path,
) -> None:
    layout = DefaultLayout(
        tmp_path,
        "{year}-{key}",
        attachment_pattern=lambda family, original, ext, **_: f"{family} {original}{ext}",
    )
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(
        {
            "title": "On Widgets",
            "author": [{"family": "van der Berg", "given": "Mary Jane"}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="berg2020",
    )

    attachment = manager.attach("berg2020", paper(tmp_path))

    assert attachment.path == "2020-berg2020/van der Berg widgets.pdf"


@pytest.mark.parametrize(
    "result",
    ["/tmp/escaped", "../escaped", "by-key/../../escaped", "..", "."],
)
def test_a_directory_callable_cannot_escape_the_library_root(tmp_path: Path, result: str) -> None:
    layout = DefaultLayout(tmp_path, pattern=lambda **_: result)
    manager = ReferenceManager(tmp_path, layout=layout)

    with pytest.raises(PatternError):
        manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert not (tmp_path.parent / "escaped").exists()
    assert not (tmp_path / "escaped").exists()


@pytest.mark.parametrize(
    "result",
    ["../escaped.pdf", "sub/escaped.pdf", "/tmp/escaped.pdf", ".."],
)
def test_an_attachment_callable_cannot_leave_the_record_directory(
    tmp_path: Path, result: str
) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern=lambda **_: result)
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(PatternError):
        manager.attach("smith2020", paper(tmp_path))

    record_dir = tmp_path / "2020-smith2020"
    assert not (tmp_path / "escaped.pdf").exists()
    assert not (record_dir / "sub").exists()


def test_an_attachment_callable_naming_the_record_file_is_refused(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern=lambda **_: RECORD_NAME)
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(ValueError, match="library's own file"):
        manager.attach("smith2020", paper(tmp_path))


def test_a_key_pattern_string_is_accepted(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="{family}{year}")

    reference = manager.add(WIDGETS, type="article-journal")

    assert reference is not None
    assert reference.citation_key == "smith2020"


def test_a_pattern_with_an_unknown_field_says_so(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="{surname}{year}")

    with pytest.raises(
        PatternError, match="uses 'surname'; available: family, given, id, type, year"
    ):
        manager.add(WIDGETS, type="article-journal")


def test_merging_takes_the_folded_attachments_along(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(
        {"title": "Widgets, extended", "DOI": "10.1234/widgets"},
        type="article-journal",
        key="smith-extended",
    )
    manager.attach("smith-extended", paper(tmp_path))

    manager.merge("smith2020", "smith-extended")

    survivor = manager.find("widgets")[0]
    (attachment,) = survivor.attachments
    assert attachment.managed is True
    assert (tmp_path / attachment.path).exists(), "the file survived the fold"
    assert attachment.path.startswith("2020-smith2020/")
