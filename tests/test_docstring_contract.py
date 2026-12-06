"""Every public object documents itself in the house style.

The façade got NumPy-style docstrings first; the rest of the library followed much later,
one batch at a time. This turns "we will get to it" into a failing test: a new public
class, function or method must say what it takes and what it gives.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: Directories whose public objects must carry documentation sections.
PACKAGES = (
    ROOT / "src" / "pyrefman",
    ROOT / "plugins" / "pyrefman-bibtex" / "src" / "pyrefman_bibtex",
    ROOT / "plugins" / "pyrefman-csl" / "src" / "pyrefman_csl",
    ROOT / "plugins" / "pyrefman-crossref" / "src" / "pyrefman_crossref",
    ROOT / "plugins" / "pyrefman-arxiv" / "src" / "pyrefman_arxiv",
    ROOT / "plugins" / "pyrefman-pdf" / "src" / "pyrefman_pdf",
    ROOT / "plugins" / "pyrefman-hayagriva" / "src" / "pyrefman_hayagriva",
)

#: A docstring counts as written in the house style when it carries one of these.
SECTIONS = frozenset(
    {"Parameters", "Returns", "Yields", "Raises", "Attributes", "Warns", "Notes", "Examples"}
)


def sections_of(node: ast.AST) -> set[str]:
    body = ast.get_docstring(node, clean=False) or ""
    # A section underline sits right below its heading; requiring both keeps a word that
    # merely starts a line from passing as a section.
    lines = body.splitlines()
    found = set()
    for index, line in enumerate(lines[:-1]):
        heading = line.strip()
        underline = lines[index + 1].strip()
        if heading in SECTIONS and underline and set(underline) <= {"-"}:
            found.add(heading)
    return found


def public_objects() -> list[tuple[str, ast.AST]]:
    found: list[tuple[str, ast.AST]] = []
    for package in PACKAGES:
        for path in sorted(package.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in tree.body:
                if not isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if node.name.startswith("_"):
                    continue
                found.append((f"{path.relative_to(ROOT)}:{node.name}", node))
                if isinstance(node, ast.ClassDef):
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if item.name.startswith("_"):
                                continue
                            found.append(
                                (f"{path.relative_to(ROOT)}:{node.name}.{item.name}", item)
                            )
    return found


def test_every_public_object_has_a_documented_signature() -> None:
    undocumented = [
        where for where, node in public_objects() if not ast.get_docstring(node, clean=False)
    ]

    assert undocumented == [], f"no docstring at all: {', '.join(undocumented)}"

    styleless = [where for where, node in public_objects() if not sections_of(node)]

    assert styleless == [], (
        "documented, but without a Parameters/Returns/Attributes section: " + ", ".join(styleless)
    )
