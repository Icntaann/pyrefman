"""MEDLINE import: a PubMed ``.nbib`` export and the PubMed XML variant.

The bodies below are lifted from JabRef's MEDLINE fixtures — the records a real PubMed
export carries, not a shape the format could allow. Both variants describe the same work,
so the same citation fields have to come out of them.
"""

from __future__ import annotations

import re
from pathlib import Path

from medline_support import manager_at, write
from pyrefman_medline import MedlineImporter, entries_from_text

NBIB = """\
PMID- 27169098
OWN - NLM
STAT- PubMed-not-MEDLINE
IS  - 2277-9175 (Electronic)
VI  - 5
IP  - 2
DP  - 2016 Apr 19
TI  - Proteomics: A new perspective for cancer.
PG  - 67
LID - 10.4103/2277-9175.180636 [doi]
AB  - some things will be described
FAU - Shruthi, Basavaradhya Sahukar
AU  - Shruthi BS
FAU - Selvamani
AU  - Selvamani
TA  - Adv Biomed Res
JT  - Advanced biomedical research
MH  - Humans
PT  - Journal Article

PMID- 20481061
OWN - NLM
STAT- MEDLINE
VI  - 20
IP  - 4
DP  - 2009
TI  - From danger and motherhood to health and beauty: health advice for the factory
      girl in early twentieth-century Britain.
PG  - 454-81
AB  - Lorem ipsum abstract
AU  - Long V
FAU - Long, Vicky
JT  - 20 century British history
TA  - 20 Century Br Hist
AID - doi:10.1016/j.cpr.2005.02.002
MH  - Female
PT  - Journal Article
"""

XML = """\
<PubmedArticleSet>
<PubmedArticle>
    <MedlineCitation Status="Publisher" Owner="NLM">
        <PMID Version="1">26711635</PMID>
        <Article PubModel="Print-Electronic">
            <Journal>
                <ISSN IssnType="Electronic">1879-0070</ISSN>
                <JournalIssue CitedMedium="Internet">
                    <Volume>38</Volume>
                    <Issue>2</Issue>
                    <PubDate>
                        <Year>2015</Year>
                        <Month>Dec</Month>
                        <Day>1</Day>
                    </PubDate>
                </JournalIssue>
                <Title>Diagnostic microbiology and infectious disease</Title>
                <ISOAbbreviation>Diagn. Microbiol. Infect. Dis.</ISOAbbreviation>
            </Journal>
            <ArticleTitle>Diagnostic performance of a multiplex PCR assay for meningitis.</ArticleTitle>
            <Pagination>
                <MedlinePgn>1234</MedlinePgn>
            </Pagination>
            <ELocationID EIdType="pii">S0732-8893(15)00432-0</ELocationID>
            <ELocationID EIdType="doi">10.1016/j.diagmicrobio.2015.11.017</ELocationID>
            <Abstract>
                <AbstractText NlmCategory="UNASSIGNED">This abstract is a dummy.</AbstractText>
            </Abstract>
            <AuthorList>
                <Author>
                    <LastName>Rhein</LastName>
                    <ForeName>Joshua</ForeName>
                    <Initials>J</Initials>
                </Author>
                <Author>
                    <CollectiveName>ASTRO-CM Team</CollectiveName>
                </Author>
            </AuthorList>
            <PublicationTypeList>
                <PublicationType UI="">JOURNAL ARTICLE</PublicationType>
            </PublicationTypeList>
        </Article>
        <MedlineJournalInfo>
            <MedlineTA>Diagn Microbiol Infect Dis</MedlineTA>
        </MedlineJournalInfo>
        <MeshHeadingList>
            <MeshHeading>
                <DescriptorName>Humans</DescriptorName>
            </MeshHeading>
        </MeshHeadingList>
    </MedlineCitation>
    <PubmedData>
        <ArticleIdList>
            <ArticleId IdType="pii">S0732-8893(15)00432-0</ArticleId>
            <ArticleId IdType="doi">10.1016/j.diagmicrobio.2015.11.017</ArticleId>
            <ArticleId IdType="pubmed">26711635</ArticleId>
        </ArticleIdList>
    </PubmedData>
</PubmedArticle>
<PubmedArticle>
    <MedlineCitation Status="MEDLINE" Owner="NLM">
        <PMID Version="2">32759406</PMID>
        <Article PubModel="Electronic">
            <Journal>
                <JournalIssue CitedMedium="Internet">
                    <Volume>17</Volume>
                    <Issue>2-3</Issue>
                    <PubDate>
                        <Year>2020</Year>
                        <Month>07</Month>
                    </PubDate>
                </JournalIssue>
                <Title>Journal of integrative bioinformatics</Title>
                <ISOAbbreviation>J Integr Bioinform</ISOAbbreviation>
            </Journal>
            <ArticleTitle>CellML 2.0.</ArticleTitle>
            <Pagination>
                <MedlinePgn>e20200021</MedlinePgn>
            </Pagination>
            <ELocationID EIdType="doi">10.1515/jib-2020-0021</ELocationID>
            <Abstract>
                <AbstractText Label="BACKGROUND">Following are examples.</AbstractText>
                <AbstractText Label="RESULTS">More examples.</AbstractText>
            </Abstract>
            <AuthorList>
                <Author>
                    <LastName>Clerx</LastName>
                    <ForeName>Michael</ForeName>
                </Author>
            </AuthorList>
            <PublicationTypeList>
                <PublicationType UI="">JOURNAL ARTICLE</PublicationType>
            </PublicationTypeList>
        </Article>
        <MedlineJournalInfo>
            <MedlineTA>J Integr Bioinform</MedlineTA>
        </MedlineJournalInfo>
        <MeshHeadingList>
            <MeshHeading>
                <DescriptorName>Models, Biological</DescriptorName>
            </MeshHeading>
        </MeshHeadingList>
    </MedlineCitation>
    <PubmedData>
        <ArticleIdList>
            <ArticleId IdType="pubmed">32759406</ArticleId>
        </ArticleIdList>
    </PubmedData>
</PubmedArticle>
</PubmedArticleSet>
"""


def test_a_nbib_file_with_several_records_imports_every_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.nbib", NBIB))

    assert len(report.added) == 2, report.warnings
    assert [reference.title for reference in manager.find("")] == [
        "Proteomics: A new perspective for cancer.",
        (
            "From danger and motherhood to health and beauty: health advice for the factory "
            "girl in early twentieth-century Britain."
        ),
    ]


def test_a_nbib_record_maps_the_citation_fields(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.nbib", NBIB))

    reference = manager.find("Proteomics")[0]
    assert reference.type == "article-journal"
    assert reference.fields["author"] == [
        {"family": "Shruthi", "given": "Basavaradhya Sahukar"},
        {"family": "Selvamani"},
    ], "FAU carries the full name and wins over the abbreviated AU"
    assert reference.fields["container-title"] == "Advanced biomedical research"
    assert reference.fields["container-title-short"] == "Adv Biomed Res"
    assert reference.fields["volume"] == "5"
    assert reference.fields["issue"] == "2"
    assert reference.fields["page"] == "67"
    assert reference.fields["issued"] == {"date-parts": [[2016, 4, 19]]}
    assert reference.fields["abstract"] == "some things will be described"
    assert reference.fields["DOI"] == "10.4103/2277-9175.180636"
    assert ("pmid", "27169098") in reference.identifiers()


def test_pubmed_xml_imports_through_the_same_package(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.xml", XML))

    assert len(report.added) == 2, report.warnings
    assert [reference.title for reference in manager.find("")] == [
        "Diagnostic performance of a multiplex PCR assay for meningitis.",
        "CellML 2.0.",
    ]


def test_a_pubmed_xml_record_maps_the_same_citation_fields(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.xml", XML))

    reference = manager.find("Diagnostic performance")[0]
    assert reference.type == "article-journal"
    assert reference.fields["author"] == [
        {"family": "Rhein", "given": "Joshua"},
        {"literal": "ASTRO-CM Team"},
    ]
    assert reference.fields["container-title"] == "Diagnostic microbiology and infectious disease"
    assert reference.fields["container-title-short"] == "Diagn Microbiol Infect Dis"
    assert reference.fields["volume"] == "38"
    assert reference.fields["issue"] == "2"
    assert reference.fields["page"] == "1234"
    assert reference.fields["issued"] == {"date-parts": [[2015, 12, 1]]}
    assert reference.fields["abstract"] == "This abstract is a dummy."
    assert reference.fields["DOI"] == "10.1016/j.diagmicrobio.2015.11.017"
    assert ("pmid", "26711635") in reference.identifiers()


def test_repeated_abstract_texts_and_a_numeric_month(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.xml", XML))

    reference = manager.find("CellML")[0]
    assert reference.fields["abstract"] == "Following are examples.\nMore examples."
    assert reference.fields["issued"] == {"date-parts": [[2020, 7]]}
    assert reference.fields["page"] == "e20200021"


def test_the_signatures_claim_nbib_by_line_and_pubmed_xml_by_root() -> None:
    importer = MedlineImporter()

    assert importer.name == "medline"
    assert importer.extensions == (".nbib", ".xml")
    signatures = {signature.kind: signature.value for signature in importer.signatures}
    assert signatures["xml-root"] == "PubmedArticleSet"
    assert re.search(signatures["regex"], "PMID- 27169098\nTI  - A title\n") is not None
    assert re.search(signatures["regex"], "PMID-27169098\n") is not None, (
        "the parser also reads a tag line with no space after the dash"
    )
    assert re.search(signatures["regex"], "XPMID- 27169098\n") is None, (
        "the signature still anchors at the line start"
    )


def test_a_tagged_record_without_a_title_is_reported_and_not_imported(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
PMID- 111
TI-
AB  - an abstract without a title

PMID- 222
TI  - The record that survives
"""

    report = manager.import_from(write(tmp_path / "export.nbib", body))

    assert [reference.title for reference in manager.find("")] == ["The record that survives"]
    assert len(report.added) == 1
    assert any("no title" in warning and "111" in warning for warning in report.warnings)


def test_a_pubmed_xml_record_without_a_title_is_reported_and_not_imported(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
<PubmedArticleSet>
<PubmedArticle>
    <MedlineCitation><PMID>111</PMID><Article></Article></MedlineCitation>
</PubmedArticle>
<PubmedArticle>
    <MedlineCitation>
        <PMID>222</PMID>
        <Article><ArticleTitle>The record that survives</ArticleTitle></Article>
    </MedlineCitation>
</PubmedArticle>
</PubmedArticleSet>
"""

    report = manager.import_from(write(tmp_path / "export.xml", body))

    assert [reference.title for reference in manager.find("")] == ["The record that survives"]
    assert any("no title" in warning and "111" in warning for warning in report.warnings)


def test_dp_and_so_are_known_tags_and_do_not_produce_a_report_line(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
PMID- 27169098
TI  - A titled record
DP  - 2016 Apr 19
SO  - Adv Biomed Res. 2016;5:67.
"""

    report = manager.import_from(write(tmp_path / "export.nbib", body))

    assert len(report.added) == 1
    assert report.warnings == [], "DP fills issued and SO repeats fields their own tags carry"
    assert manager.find("titled record")[0].fields["issued"] == {"date-parts": [[2016, 4, 19]]}


def test_an_unknown_tag_is_named_without_claiming_it_is_clinical_metadata(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
PMID- 111
TI  - A titled record
MH  - Humans
"""

    report = manager.import_from(write(tmp_path / "export.nbib", body))

    assert report.warnings == ["export.nbib: unmapped MEDLINE tag(s) not imported: MH"]


def test_unmapped_clinical_metadata_is_reported_once_per_tagged_file(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
PMID- 111
TI  - The first record
MH  - Humans
RN  - 123456789

PMID- 222
TI  - The second record
MH  - Female
RN  - 987654321
"""

    report = manager.import_from(write(tmp_path / "export.nbib", body))

    assert len(report.added) == 2
    mentions = [warning for warning in report.warnings if "MH" in warning]
    assert len(mentions) == 1, "once per file, not once per record"
    assert "RN" in mentions[0], "every unmapped tag is named, not only the first"


def test_unmapped_clinical_metadata_is_reported_once_per_xml_file(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
<PubmedArticleSet>
<PubmedArticle><MedlineCitation><PMID>111</PMID>
<Article><ArticleTitle>The first record</ArticleTitle></Article>
<MeshHeadingList><MeshHeading><DescriptorName>Humans</DescriptorName></MeshHeading></MeshHeadingList>
</MedlineCitation></PubmedArticle>
<PubmedArticle><MedlineCitation><PMID>222</PMID>
<Article><ArticleTitle>The second record</ArticleTitle></Article>
<MeshHeadingList><MeshHeading><DescriptorName>Female</DescriptorName></MeshHeading></MeshHeadingList>
</MedlineCitation></PubmedArticle>
</PubmedArticleSet>
"""

    report = manager.import_from(write(tmp_path / "export.xml", body))

    assert len(report.added) == 2
    mentions = [warning for warning in report.warnings if "MeshHeadingList" in warning]
    assert len(mentions) == 1, "once per file, not once per record"


def test_an_unknown_xml_element_is_reported_once_per_file(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
<PubmedArticleSet>
<PubmedArticle><MedlineCitation><PMID>111</PMID>
<Article><ArticleTitle>The first record</ArticleTitle><OddElement>one</OddElement></Article>
</MedlineCitation></PubmedArticle>
<PubmedArticle><MedlineCitation><PMID>222</PMID>
<Article><ArticleTitle>The second record</ArticleTitle><OddElement>two</OddElement></Article>
</MedlineCitation></PubmedArticle>
</PubmedArticleSet>
"""

    report = manager.import_from(write(tmp_path / "export.xml", body))

    assert len(report.added) == 2
    assert report.warnings == [
        "export.xml: unmapped PubMed XML element(s) not imported: OddElement"
    ], "once per file, not once per record"


def test_an_article_date_is_the_date_when_the_issue_carries_no_pub_date(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
<PubmedArticleSet>
<PubmedArticle><MedlineCitation><PMID>444</PMID>
<Article><ArticleTitle>With an article date</ArticleTitle>
<ArticleDate DateType="Electronic"><Year>2021</Year><Month>03</Month><Day>14</Day></ArticleDate>
</Article>
</MedlineCitation></PubmedArticle>
</PubmedArticleSet>
"""

    manager.import_from(write(tmp_path / "export.xml", body))

    reference = manager.find("With an article date")[0]
    assert reference.fields["issued"] == {"date-parts": [[2021, 3, 14]]}


def test_entries_from_text_parses_the_same_records_as_load(tmp_path: Path) -> None:
    body = """\
PMID- 111
TI  - From text
DP  - 2020
MH  - Humans
"""
    path = write(tmp_path / "export.nbib", body)

    entries, warnings = entries_from_text(body)
    loaded, load_warnings = MedlineImporter().load(path)

    assert entries == loaded, "the text function is the same parse as load()"
    assert warnings == ["unmapped MEDLINE tag(s) not imported: MH"]
    assert load_warnings == [f"{path.name}: {warnings[0]}"], (
        "load() adds the file name; the text function does not"
    )


def test_a_malformed_pubmed_xml_file_is_reported_not_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(
        write(tmp_path / "export.xml", "<PubmedArticleSet><PubmedArticle>\n")
    )

    assert report.added == [] and report.skipped
    assert any("cannot parse PubMed XML" in warning for warning in report.warnings)


def test_a_utf16_tagged_file_imports(tmp_path: Path) -> None:
    path = tmp_path / "export.nbib"
    path.write_bytes(NBIB.encode("utf-16"))
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(path)

    assert len(report.added) == 2, report.warnings
    assert manager.find("Proteomics")[0].fields["abstract"] == "some things will be described"


def test_a_windows_1252_xml_file_imports(tmp_path: Path) -> None:
    path = tmp_path / "export.xml"
    body = XML.replace("CellML 2.0.", "Großes Zellmodell für Bücher.")
    path.write_bytes(body.encode("cp1252"))
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(path)

    assert len(report.added) == 2, report.warnings
    assert manager.find("Großes Zellmodell")[0].title == "Großes Zellmodell für Bücher."


def test_fmt_selects_the_importer_for_a_misnamed_file(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", NBIB), fmt="medline")

    assert len(report.added) == 2, report.warnings
    assert [reference.title for reference in manager.find("Proteomics")] == [
        "Proteomics: A new perspective for cancer."
    ]


def test_load_decides_from_the_content_not_the_extension(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    xml_named_nbib = write(tmp_path / "actually.xml.nbib", XML)
    nbib_named_xml = write(tmp_path / "actually.nbib.xml", NBIB)

    xml_report = manager.import_from(xml_named_nbib, fmt="medline")
    nbib_report = manager.import_from(nbib_named_xml, fmt="medline")

    assert len(xml_report.added) == 2, xml_report.warnings
    assert len(nbib_report.added) == 2, nbib_report.warnings


def test_a_namespaced_pubmed_xml_file_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
<PubmedArticleSet xmlns="https://pubmed.ncbi.nlm.nih.gov/">
<PubmedArticle><MedlineCitation><PMID>333</PMID>
<Article><ArticleTitle>A namespaced title</ArticleTitle></Article>
</MedlineCitation></PubmedArticle>
</PubmedArticleSet>
"""

    report = manager.import_from(write(tmp_path / "export.xml", body))

    assert len(report.added) == 1, report.warnings
    assert [reference.title for reference in manager.find("namespaced")] == ["A namespaced title"]


def test_the_doi_also_comes_from_the_xml_article_id_list(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
<PubmedArticleSet>
<PubmedArticle>
  <MedlineCitation><PMID>444</PMID>
    <Article><ArticleTitle>With an article-id DOI</ArticleTitle></Article>
  </MedlineCitation>
  <PubmedData><ArticleIdList>
    <ArticleId IdType="doi">10.1000/from-the-id-list</ArticleId>
    <ArticleId IdType="pubmed">444</ArticleId>
  </ArticleIdList></PubmedData>
</PubmedArticle>
</PubmedArticleSet>
"""

    manager.import_from(write(tmp_path / "export.xml", body))

    reference = manager.find("With an article-id DOI")[0]
    assert reference.fields["DOI"] == "10.1000/from-the-id-list"
