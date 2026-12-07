"""Helpers the CFF tests share, so one change to the setup does not break two files."""

from __future__ import annotations

from pathlib import Path

from pyrefman_cff import CffExporter, CffImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def manager_at(root: Path) -> ReferenceManager:
    """A manager with the CFF importer and exporter registered."""
    registry = Registry()
    registry.register("importers", CffImporter())
    registry.register("exporters", CffExporter())
    return ReferenceManager(root, registry=registry)


def write(path: Path, body: str) -> Path:
    """Write text to a path and return it, for chaining into ``import_from``."""
    path.write_text(body, encoding="utf-8")
    return path


#: ``CffImporterTestValid.cff`` from JabRef's importer resources, trimmed to its fields.
VALID = """\
# YAML 1.2
---
abstract: "Test abstract."
authors:
  -
    family-names: Smith
    given-names: Joe
    name-particle: van
  -
    family-names: Jones
    given-names: Bob
    name-suffix: Jr.
cff-version: "1.1.0"
date-released: 2000-07-02
doi: "10.0000/TEST"
identifiers:
license: MIT
message: "Test entry."
title: Test
version: "1.0"
url: "www.google.com"
repository: "www.github.com"
...
"""

#: The head of JabRef's own ``CITATION.cff``, as ``cffinit`` wrote it, without the
#: preferred citation that follows it.
REAL = """\
# This CITATION.cff file was generated with cffinit.
# Visit https://bit.ly/cffinit to generate yours today!

cff-version: 1.2.0
title: JabRef
message: >-
  If you use this software, please cite it using the
  metadata from this file.
type: software
authors:
  - given-names: Oliver
    family-names: Kopp
    orcid: 'https://orcid.org/0000-0001-6962-4290'
  - given-names: Tobias
    family-names: Diez
    orcid: 'https://orcid.org/0000-0002-1407-7696'
repository-code: 'https://github.com/jabref/jabref/'
url: 'https://www.jabref.org'
abstract: >-
  JabRef is an open-source, cross-platform citation and
  reference management tool.
keywords:
  - reference manager
  - bibtex
  - biblatex
license: MIT
"""

#: ``CffImporterTestMultilineAbstract.cff``, a literal block over fifteen lines.
MULTILINE = """\
# YAML 1.2
---
abstract: |
    Lorem ipsum dolor sit amet, consectetur adipiscing elit.
    Morbi vel tortor sem. Suspendisse posuere nibh commodo nunc iaculis,
    sed eleifend justo malesuada. Curabitur sodales auctor cursus.
    Fusce non elit elit. Mauris sollicitudin lobortis pulvinar.
authors:
  -
    family-names: Smith
    given-names: Joe
cff-version: "1.1.0"
title: Multiline
...
"""

#: The ``preferred-citation`` block of JabRef's ``CITATION.cff``, a journal article.
PREFERRED = """\
cff-version: "1.2.0"
title: The software
message: Cite the paper, not the program.
type: software
authors:
  - family-names: Kopp
    given-names: Oliver
preferred-citation:
  type: article
  authors:
  - family-names: "Kopp"
    given-names: "Oliver"
    orcid: "https://orcid.org/0000-0001-6962-4290"
  - family-names: "Snethlage"
    given-names: "Carl Christian"
  doi: "10.47397/tb/44-3/tb138kopp-jabref"
  url: "https://doi.org/10.47397/tb/44-3/tb138kopp-jabref"
  title: "JabRef: BibTeX-based literature management software"
  year: 2023
"""
