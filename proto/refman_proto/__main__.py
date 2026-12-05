"""PROTOTYPE — a guided walk through the cases that are hard to settle on paper.

Run from the repository root:

    PYTHONPATH=proto .venv/bin/python -m refman_proto

The demo creates a throwaway library under proto/.demo-library/ and wipes it on start.
None of this is meant for production.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from .api import ReferenceManager
from .importers import BibTeXImporter, CslJsonImporter, DemoDoiResolver
from .plugins import Registry
from .store import DefaultLayout

HERE = Path(__file__).parent.parent
LIB = HERE / ".demo-library"
LIB2 = HERE / ".demo-library-custom"

BIB = """@article{smith2020,
  title = {On Widgets},
  author = {Smith, Jane},
  journal = {Journal of Widgets},
  year = {2020},
  doi = {10.1234/widgets}
}

@inproceedings{doe2021,
  title = {Widgets at Scale},
  author = {Doe, John and Roe, Mary},
  booktitle = {Proc. WidgetConf},
  year = {2021}
}
"""


def show(manager: ReferenceManager, title: str) -> None:
    print(f"\n{'-' * 78}\n{title}\n{'-' * 78}")
    refs = sorted(manager.repo.all(), key=lambda r: r.citation_key)
    print(f"Holdings: {len(refs)} reference(s)")
    for ref in refs:
        print(ref.describe())
        print()
    if manager.notes:
        print("Notes:")
        for note in manager.notes:
            print(f"  - {note}")
        manager.notes.clear()


def show_report(ref) -> None:
    report = getattr(ref, "last_report", None)
    if not report:
        return
    print("  Merge report:")
    for name, outcome, source in report["fields"]:
        print(f"    {name:<16} {outcome}  (from: {source})")
    if report["aliases"]:
        print(f"    aliases          {', '.join(report['aliases'])}")


def main() -> None:
    if LIB.exists():
        shutil.rmtree(LIB)
    if LIB2.exists():
        shutil.rmtree(LIB2)
    LIB.mkdir(parents=True)

    registry = Registry()
    registry.register_importer(BibTeXImporter())
    registry.register_importer(CslJsonImporter())
    registry.register_resolver(DemoDoiResolver())

    manager = ReferenceManager(LIB, registry=registry)

    print(__doc__)
    print(f"Library: {LIB}")

    # --- 1. three sources, one work ----------------------------------------
    path = LIB / "inbox.bib"
    path.write_text(BIB, encoding="utf-8")
    manager.import_from(path)
    show(manager, "1. Import from BibTeX")

    doi = "10.1234/widgets"
    fields, error = DemoDoiResolver().resolve(doi)
    print(f"\nResolver {doi}: {error or 'resolved'}")
    ref = manager.add(fields or {}, type="article-journal", key="smithWidgets", source="doi")
    print(f"-> add() returned {ref.citation_key} (duplicate recognised, no second entry)")
    show_report(ref)
    show(manager, "2. The same work again, this time via DOI")

    # --- 2. the same work from a PDF source --------------------------------
    pdf_fields = {
        "title": "On Widgets",
        "author": [{"family": "Smith", "given": "J."}],
        "issued": {"date-parts": [[2020]]},
        "container-title": "Journal of Widgets",
    }
    pdf = manager.add(pdf_fields, type="article-journal", source="pdf")
    show_report(pdf)
    show(manager, "3. A third time, from PDF metadata — manual work wins, the rest is filled in")

    # --- 3. key collision ---------------------------------------------------
    manager.add(
        {
            "title": "Widgets Revisited",
            "author": [{"family": "Smith", "given": "Jane"}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        source="manual",
    )
    show(manager, "4. A second work by Smith 2020 — the key is made unique")

    # --- 4. custom key function --------------------------------------------
    custom = ReferenceManager(
        LIB2,
        key_fn=lambda ref, taken: f"{ref.authors()[0] if ref.authors() else 'anon'}-{ref.year}-x",
        registry=registry,
    )
    custom.add(
        {
            "title": "An Essay",
            "author": [{"family": "Müller", "given": "Anna"}],
            "issued": {"date-parts": [[2019]]},
        },
        source="manual",
    )
    show(custom, "5. Custom key function (lambda): müller-2019-x")

    # --- 5. rename: identity survives --------------------------------------
    first = manager.find("On Widgets")[0]
    old_key, old_id = first.citation_key, first.id
    first.rename("smith-widgets-2020")
    manager.repo.save(first)
    manager.organize()
    again = manager.find("On Widgets")[0]
    print(
        f"\n6. Renamed: key {old_key} -> {again.citation_key}; "
        f"identity {'unchanged' if again.id == old_id else 'LOST'}; "
        f"old key kept as alias: {again.aliases}"
    )

    # --- 6. change the layout ----------------------------------------------
    reorganized = ReferenceManager(LIB, layout=DefaultLayout(LIB, pattern="{key}"), registry=registry)
    moves = reorganized.organize()
    print(f"\n7. Layout switched to '<key>/refman.csl.yaml': {len(moves)} record(s) moved")
    for old, new in moves:
        print(f"   - {Path(old).parent.name}/ -> {Path(new).parent.name}/")
    print(f"   holdings unchanged after the move: {len(reorganized.repo.all())} reference(s)")

    # --- 7. reconcile: a file disappears behind our back -------------------
    victim = reorganized.layout.record_for(again)
    victim.unlink()
    report = reorganized.reconcile()
    print(f"\n8. File deleted: {victim.relative_to(HERE)}")
    print(
        f"   reconcile(): missing={len(report['missing'])}, orphaned={len(report['orphaned'])}, "
        f"adopted={len(report['adopted'])}"
    )
    for note in reorganized.notes:
        print(f"   - {note}")
    reorganized.notes.clear()
    still = reorganized.repo.get(again.id)
    print(f"   reference still in holdings: {'yes' if still else 'no'} (nothing deleted silently)")

    # --- 8. export ----------------------------------------------------------
    out = manager.export_to(LIB / "export.bib")
    print(f"\n9. Export: {out.relative_to(HERE)} ({len(out.read_text(encoding='utf-8').splitlines())} lines)")

    print(f"\n{'-' * 78}\nPrototype finished. Throwaway library: {LIB.relative_to(HERE)}\n{'-' * 78}")


if __name__ == "__main__":
    main()
