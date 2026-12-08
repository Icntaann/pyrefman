"""The DBLP publication-element table, exercised row by row.

A dblp record names its publication type with the child element of ``<dblp>``; there is
no type attribute. Every row says what that element means in CSL, and the cases go
through ``to_csl``, the seam the resolver uses.
"""

from __future__ import annotations

import pytest
from pyrefman_dblp import DEFAULT_TYPE, TYPE_MAP, to_csl


def record(element: str) -> str:
    """A small record whose only varying part is the publication element's name."""
    return f'<dblp><{element} key="conf/nips/X17"><title>A Paper.</title></{element}></dblp>'


@pytest.mark.parametrize("element", sorted(TYPE_MAP))
def test_every_publication_element_lands_on_its_csl_type(element: str) -> None:
    assert to_csl(record(element))["type"] == TYPE_MAP[element]


@pytest.mark.parametrize("element", ["weird-new-thing", "www"])
def test_an_unknown_publication_element_falls_back(element: str) -> None:
    assert to_csl(record(element))["type"] == DEFAULT_TYPE
