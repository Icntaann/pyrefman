"""The attachments collaborator's own contract.

The subject is ``use_cases.attachments.Attachments`` driven through the context it is
given, not the façade: ``ReferenceManager.attach`` is covered by the façade suites and
would hide which half refuses a call.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from support import WIDGETS, context_at, paper

from pyrefman.use_cases.attachments import Attachments
from pyrefman.use_cases.context import LibraryContext
from pyrefman.use_cases.records import Records


def stored(context: LibraryContext, key: str = "smith2020") -> None:
    """Put one record in the store through the collaborator that stores records."""
    Records(context).add(WIDGETS, key=key)


class RecordsOnlyLayout:
    """A layout from before attachments were a capability: records, no files."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def directory_for(self, reference: object) -> Path:
        return self.root / str(getattr(reference, "citation_key", "record"))

    def record_for(self, reference: object) -> Path:
        return self.directory_for(reference) / "refman.csl.yaml"


class SharedFilesLayout:
    """A layout that keeps records and attachments in separate directories."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def directory_for(self, reference: object) -> Path:
        return self.root / "records" / str(getattr(reference, "citation_key", "record"))

    def record_for(self, reference: object) -> Path:
        return self.directory_for(reference) / "refman.csl.yaml"

    def attachment_for(self, reference: object, source: Path) -> Path:
        return self.root / "files" / source.name


def test_a_file_is_copied_into_the_records_directory_and_recorded(tmp_path: Path) -> None:
    context = context_at(tmp_path / "library")
    stored(context)

    attachment = Attachments(context).attach("smith2020", paper(tmp_path))

    assert (attachment.managed, attachment.origin) == (True, "manual")
    assert Path(context.layout.root, attachment.path).read_bytes() == b"%PDF widgets"
    assert context.repository.find_by_key("smith2020").attachments == [attachment]


def test_the_same_bytes_attached_twice_return_the_attachment_already_there(
    tmp_path: Path,
) -> None:
    context = context_at(tmp_path / "library")
    stored(context)
    attachments = Attachments(context)
    first = attachments.attach("smith2020", paper(tmp_path))

    second = attachments.attach("smith2020", paper(tmp_path, name="copy.pdf"))

    assert second == first
    assert len(context.repository.find_by_key("smith2020").attachments) == 1


def test_an_unknown_key_is_refused(tmp_path: Path) -> None:
    context = context_at(tmp_path / "library")

    with pytest.raises(KeyError, match="nobody"):
        Attachments(context).attach("nobody", paper(tmp_path))


def test_a_custom_layout_may_place_attachments_outside_the_record_directory(
    tmp_path: Path,
) -> None:
    root = tmp_path / "library"
    context = context_at(root, layout=SharedFilesLayout(root))
    stored(context)

    attachment = Attachments(context).attach("smith2020", paper(tmp_path))

    assert attachment.path == "files/widgets.pdf"
    assert (root / attachment.path).read_bytes() == b"%PDF widgets"


def test_a_custom_layout_attachment_outside_the_library_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "library"

    class EscapingLayout(SharedFilesLayout):
        def attachment_for(self, reference: object, source: Path) -> Path:
            return root.parent / "outside" / source.name

    context = context_at(root, layout=EscapingLayout(root))
    stored(context)

    with pytest.raises(ValueError, match="escapes the library"):
        Attachments(context).attach("smith2020", paper(tmp_path))


def test_a_layout_that_places_no_attachments_is_refused(tmp_path: Path) -> None:
    context = context_at(tmp_path / "library")
    stored(context)
    context.layout = RecordsOnlyLayout(tmp_path / "library")

    with pytest.raises(NotImplementedError, match="does not place attachments"):
        Attachments(context).attach("smith2020", paper(tmp_path))
