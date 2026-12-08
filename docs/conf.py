"""Sphinx configuration for the pyrefman documentation."""

from __future__ import annotations

import inspect
import sys
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sphinx.application import Sphinx

ROOT = Path(__file__).resolve().parent.parent
# The core and every plugin ship from this repository; each keeps its own source tree.
# Globbing the plugins tree means a new directory is importable without an entry here.
SOURCES = [ROOT / "src", *sorted((ROOT / "plugins").glob("*/src"))]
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
}

# --- navigation: an implementation is documented on the port it implements ------------
# autosummary writes one flat page per object and offers no way to nest, so the port's own
# page carries its implementations: their docstrings are rendered there, under a section
# each. One map entry per implementation, under the port or kind page it belongs to.
IMPLEMENTATIONS = {
    "pyrefman.ports.Resolver": [
        "pyrefman_arxiv.ArxivResolver",
        "pyrefman_crossref.CrossrefResolver",
        "pyrefman_isbn.IsbnResolver",
    ],
    "pyrefman.core.resolution.IdentifierKind": [
        "pyrefman_isbn.isbn_kind",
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
        "pyrefman_zotero_rdf.ZoteroRdfImporter",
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
        "pyrefman_zotero_rdf.ZoteroRdfExporter",
    ],
}


def _place_implementations(app: Sphinx, _env: object, _docnames: list[str]) -> None:
    """Append the implementations of each port to that port's generated stub."""
    for port, plugins in IMPLEMENTATIONS.items():
        stub = Path(app.srcdir) / "generated" / f"{port}.rst"
        if not stub.exists():
            continue
        text = stub.read_text(encoding="utf-8")
        short = port.rpartition(".")[2]
        body = text.replace(f".. autoclass:: {short}", "")
        if ".. autoclass::" in body or ".. autofunction::" in body:
            continue  # autosummary kept the stub from the last run
        stub.write_text(text + "".join(_blocks(plugins)), encoding="utf-8")


def _blocks(plugins: list[str]) -> list[str]:
    """One section per plugin, because a name is resolved against ``currentmodule``."""
    by_module: dict[str, list[str]] = {}
    for name in plugins:
        module, _, short = name.rpartition(".")
        by_module.setdefault(module, []).append(short)
    return [
        f"\n.. currentmodule:: {module}\n" + "".join(_block(module, short) for short in shorts)
        for module, shorts in by_module.items()
    ]


def _block(module: str, short: str) -> str:
    """One implementation, as a class or a factory function."""
    try:
        implementation = getattr(import_module(module), short)
    except (ImportError, AttributeError):
        implementation = None
    if inspect.isfunction(implementation):
        return f"\n{short}\n{'-' * len(short)}\n\n.. autofunction:: {short}\n"
    return f"\n{short}\n{'-' * len(short)}\n\n.. autoclass:: {short}\n   :members:\n"


def setup(app: Sphinx) -> dict[str, object]:
    """Fill in the nesting before the sources are read, once autosummary has written them."""
    app.connect("env-before-read-docs", _place_implementations)
    return {"parallel_read_safe": True}
