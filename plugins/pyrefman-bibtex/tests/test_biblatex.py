"""BibLaTeX files import through the same plugin as BibTeX, with no flag."""

from __future__ import annotations

from pathlib import Path

from pyrefman import ReferenceManager


def write(tmp_path: Path, body: str, name: str = "in.bib") -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def test_biblatex_field_spellings_land_in_csl_slots(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(
        write(
            tmp_path,
            """@book{bertram2009,
  author    = {Bertram, Anne},
  title     = {Cocoa and Health},
  subtitle  = {A Review},
  shorttitle= {Cocoa},
  journaltitle = {Circulation},
  location  = {Berlin},
  institution = {University of Berlin},
  date      = {2009-03},
  urldate   = {2020-05-01},
  version   = {2.1},
  pagetotal = {350}
}
""",
        )
    )

    reference = manager.find("bertram2009")[0]
    assert reference.fields["title"] == "Cocoa and Health: A Review"
    assert reference.fields["title-short"] == "Cocoa"
    assert reference.fields["container-title"] == "Circulation"
    assert reference.fields["publisher-place"] == "Berlin"
    assert reference.fields["publisher"] == "University of Berlin"
    assert reference.fields["issued"] == {"date-parts": [[2009, 3]]}
    assert reference.fields["accessed"] == {"date-parts": [[2020, 5, 1]]}
    assert reference.fields["version"] == "2.1"
    assert reference.fields["number-of-pages"] == "350"


def test_an_arxiv_eprint_becomes_an_abs_url_and_a_note(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(
        write(
            tmp_path,
            """@article{chen2023,
  title     = {A Preprint},
  eprint    = {2301.00001},
  eprinttype = {arxiv}
}
""",
        )
    )

    reference = manager.find("chen2023")[0]
    assert reference.fields["URL"] == "https://arxiv.org/abs/2301.00001"
    assert "arXiv" in reference.fields["note"]
    assert "2301.00001" in reference.fields["note"]


def test_another_eprint_type_is_named_in_the_note(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(
        write(
            tmp_path,
            """@article{lee2021,
  title     = {A Paper},
  eprint    = {123456},
  eprinttype = {pubmed}
}
""",
        )
    )

    reference = manager.find("lee2021")[0]
    assert "URL" not in reference.fields
    assert reference.fields["note"] == "pubmed eprint: 123456"


def test_biblatex_only_types_keep_their_meaning(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(
        write(
            tmp_path,
            """@online{web2020, title = {A Page}}
@software{tool2021, title = {A Tool}}
@report{report2022, title = {A Report}}
@thesis{thesis2023, title = {A Thesis}}
""",
        )
    )

    types = {reference.citation_key: reference.type for reference in manager.find("")}
    assert types == {
        "web2020": "webpage",
        "tool2021": "software",
        "report2022": "report",
        "thesis2023": "thesis",
    }


def test_a_mixed_bibtex_and_biblatex_file_imports_in_one_pass(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    report = manager.import_from(
        write(
            tmp_path,
            """@article{bibtex2020,
  title   = {Written in BibTeX},
  journal = {Journal of Widgets},
  year    = {2020}
}

@online{biblatex2021,
  title        = {Written in BibLaTeX},
  journaltitle = {The Web},
  date         = {2021-06-15}
}
""",
        )
    )

    assert not report.warnings
    references = {reference.citation_key: reference for reference in manager.find("")}
    assert references["bibtex2020"].type == "article-journal"
    assert references["bibtex2020"].fields["container-title"] == "Journal of Widgets"
    assert references["bibtex2020"].year == "2020"
    assert references["biblatex2021"].type == "webpage"
    assert references["biblatex2021"].fields["container-title"] == "The Web"
    assert references["biblatex2021"].fields["issued"] == {"date-parts": [[2021, 6, 15]]}


def test_a_year_only_date_keeps_its_year(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(write(tmp_path, "@book{k2009, title = {X}, date = {2009}}\n"))

    reference = manager.find("k2009")[0]
    assert reference.fields["issued"] == {"date-parts": [[2009]]}
    assert reference.year == "2009"


def test_an_unknown_field_is_still_dropped(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(
        write(tmp_path, "@article{k2020, title = {X}, year = {2020}, nonsense = {Y}}\n")
    )

    reference = manager.find("k2020")[0]
    assert "nonsense" not in reference.fields
    assert "Y" not in reference.fields.values()
