"""Sphinx configuration for the pyrefman documentation."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sphinx.application import Sphinx

ROOT = Path(__file__).resolve().parent.parent
# The core, every plugin and every frontend ship from this repository; each keeps its own
# source tree. Globbing the plugins and frontends trees means a new directory is importable
# without an entry here.
SOURCES = [
    ROOT / "src",
    *sorted((ROOT / "plugins").glob("*/src")),
    *sorted((ROOT / "frontends").glob("*/src")),
]
sys.path[:0] = [str(source) for source in SOURCES]

project = "pyrefman"
author = "Icntaann"
copyright = "2026, Icntaann"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "numpydoc",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "sphinx_autodoc_typehints",
    "myst_parser",
]

autosummary_generate = True
# Members are documented where they belong: inside the class page, not in a summary table.
autodoc_default_options = {"members": True, "show-inheritance": True}
autodoc_member_order = "bysource"
autodoc_typehints = "description"

# Docstrings are written in the NumPy style, parsed by the extension SciPy itself uses.
numpydoc_show_class_members = True
numpydoc_class_members_toctree = False
numpydoc_validation_checks = set()

intersphinx_mapping = {"python": ("https://docs.python.org/3", None)}

myst_enable_extensions = ["colon_fence", "deflist"]
suppress_warnings = ["myst.xref_missing"]

templates_path = ["_templates"]  # autosummary templates, after SciPy
exclude_patterns = ["_build", "agents"]

html_theme = "pydata_sphinx_theme"
html_static_path = ["_static"]
html_title = "pyrefman"
html_theme_options = {
    "github_url": "https://github.com/Icntaann/pyrefman",
    "use_edit_page_button": False,
    "show_toc_level": 2,
    "navigation_with_keys": True,
    # The navigation lists pages, not every object: an autosummary page per class would
    # otherwise put dozens of entries beside every section. The object lists stay in the
    # page itself, where the reader is looking anyway.
    "navigation_depth": 1,
}

# --- navigation: an implementation is documented on the port it implements ------------
# autosummary writes one flat page per object and offers no way to nest, so the port's own
# page carries its implementations: their docstrings are rendered there, under a section
# each. One map entry per port page, nothing else to change. An identifier kind is not a
# port but a value, so its implementations hang off the ``IdentifierKind`` page.
IMPLEMENTATIONS = {
    "pyrefman.ports.Source": [
        "pyrefman_zotero.ZoteroSource",
    ],
    "pyrefman.ports.Resolver": [
        "pyrefman_arxiv.ArxivResolver",
        "pyrefman_crossref.CrossrefResolver",
        "pyrefman_dblp.DblpResolver",
        "pyrefman_doi.DoiResolver",
        "pyrefman_googlebooks.GoogleBooksResolver",
        "pyrefman_openlibrary.OpenLibraryResolver",
        "pyrefman_pubmed.PubmedResolver",
        "pyrefman_wikipedia.WikipediaResolver",
    ],
    "pyrefman.core.resolution.IdentifierKind": [
        "pyrefman_arxiv.arxiv_kind",
        "pyrefman_dblp.dblp_kind",
        "pyrefman_doi.doi_kind",
        "pyrefman_isbn.isbn_kind",
        "pyrefman_pubmed.PubmedKind",
    ],
    "pyrefman.ports.Importer": [
        "pyrefman_bibframe.BibframeImporter",
        "pyrefman_bibtex.BibTeXImporter",
        "pyrefman_cff.CffImporter",
        "pyrefman_csl.CslJsonImporter",
        "pyrefman_csl.CslYamlImporter",
        "pyrefman_endnote.EndnoteImporter",
        "pyrefman_hayagriva.HayagrivaImporter",
        "pyrefman_marc.MarcImporter",
        "pyrefman_medline.MedlineImporter",
        "pyrefman_mods.ModsImporter",
        "pyrefman_pdf.PdfImporter",
        "pyrefman_ris.RisImporter",
        "pyrefman_tagged.IsiImporter",
        "pyrefman_tagged.OvidImporter",
        "pyrefman_tagged.ReferImporter",
        "pyrefman_tagged.RefworksImporter",
        "pyrefman_zotero.ZoteroRdfImporter",
    ],
    "pyrefman.ports.Exporter": [
        "pyrefman_bibframe.BibframeExporter",
        "pyrefman_bibtex.BibTeXExporter",
        "pyrefman_cff.CffExporter",
        "pyrefman_csl.CslJsonExporter",
        "pyrefman_csl.CslYamlExporter",
        "pyrefman_csv.CsvExporter",
        "pyrefman_endnote.EndnoteExporter",
        "pyrefman_hayagriva.HayagrivaExporter",
        "pyrefman_mods.ModsExporter",
        "pyrefman_ris.RisExporter",
        "pyrefman_tei.TeiExporter",
        "pyrefman_zotero.ZoteroRdfExporter",
    ],
}


def _place_implementations(app: Sphinx, _env: object, _docnames: list[str]) -> None:
    """Append the implementations of each port to that port's generated stub."""
    for port, plugins in IMPLEMENTATIONS.items():
        stub = Path(app.srcdir) / "generated" / f"{port}.rst"
        if not stub.exists():
            continue
        text = stub.read_text(encoding="utf-8")
        own = f".. autoclass:: {port.rpartition('.')[2]}"
        if ".. autofunction::" in text or ".. autoclass::" in text.replace(own, ""):
            continue  # autosummary kept the stub from the last run
        stub.write_text(text + "".join(_blocks(plugins)), encoding="utf-8")


def _blocks(plugins: list[str]) -> list[str]:
    """One section per plugin, because a name is resolved against ``currentmodule``."""
    by_module: dict[str, list[str]] = {}
    for name in plugins:
        module, _, short = name.rpartition(".")
        by_module.setdefault(module, []).append(short)
    return [
        f"\n.. currentmodule:: {module}\n" + "".join(_block(short) for short in shorts)
        for module, shorts in by_module.items()
    ]


def _block(short: str) -> str:
    """One autodoc section: a factory is a function, a port implementation a class."""
    if short[:1].islower():
        return f"\n{short}\n{'-' * len(short)}\n\n.. autofunction:: {short}\n"
    return f"\n{short}\n{'-' * len(short)}\n\n.. autoclass:: {short}\n   :members:\n"


def setup(app: Sphinx) -> dict[str, object]:
    """Fill in the nesting before the sources are read, once autosummary has written them."""
    app.connect("env-before-read-docs", _place_implementations)
    return {"parallel_read_safe": True}
