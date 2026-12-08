"""The ISBN source table as agreed.

Frozen once from the source, so a row that changes there fails here. That is the point:
a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_isbn.sources import SOURCES


def test_the_sources_are_the_agreed_mapping() -> None:
    assert dict(SOURCES) == {
        "open-library": ("isbn-openl", "Open Library"),
        "google-books": ("isbn-google", "Google Books"),
        "wikipedia": ("isbn-wikipedia", "Wikipedia"),
    }
