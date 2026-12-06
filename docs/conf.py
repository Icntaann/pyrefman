"""Sphinx configuration for the pyrefman documentation."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The core and every plugin ship from this repository; each keeps its own source tree.
for package in (
    "src",
    "plugins/pyrefman-crossref/src",
    "plugins/pyrefman-arxiv/src",
    "plugins/pyrefman-pdf/src",
):
    sys.path.insert(0, str(ROOT / package))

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
