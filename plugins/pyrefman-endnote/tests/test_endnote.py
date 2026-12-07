"""EndNote XML import at the façade: what a real export puts in the library.

The files are lifted from JabRef's EndNote XML test pairs and cut down to the fields this
importer maps. Every value below is the one the export carries, so the expectations do not
restate the importer's own rules.
"""

from __future__ import annotations

from pathlib import Path

from endnote_support import manager_at, write

ARTICLE = """\
<?xml version="1.0" encoding="UTF-8"?>
<xml>
    <records>
        <record>
            <database name="Library1.bdb" path="/Users/user/Documents/Bookends/Library1.bdb">Library1.bdb</database>
            <source-app name="Bookends" version="13.0.5">Bookends</source-app>
            <rec-number>2954</rec-number>
            <ref-type name="Journal Article">17</ref-type>
            <contributors>
                <authors>
                    <author>
                        <style face="normal" size="100%">Ahmad, AS</style>
                    </author>
                    <author>
                        <style face="normal" size="100%">Ormiston-Smith, N</style>
                    </author>
                    <author>
                        <style face="normal" size="100%">Sasieni, PD</style>
                    </author>
                </authors>
            </contributors>
            <auth-address>
                <style face="normal" size="100%">Queen Mary University of London, Centre for Cancer Prevention, Wolfson
                    Institute of Preventive Medicine, Charterhouse Square, London EC1M 6BQ, UK.&#xA;Cancer Research UK,
                    Head of Statistical Information, Angel Building, 407 St John Street, London EC1V 4AD, UK.
                </style>
            </auth-address>
            <titles>
                <title>
                    <style face="normal" size="100%">Trends in the lifetime risk of developing cancer in Great Britain:
                        comparison of risk for those born from 1930 to 1960
                    </style>
                </title>
                <secondary-title>
                    <style face="normal" size="100%">Br J Cancer</style>
                </secondary-title>
            </titles>
            <pages>
                <style face="normal" size="100%">943-7</style>
            </pages>
            <number>
                <style face="normal" size="100%">5</style>
            </number>
            <volume>
                <style face="normal" size="100%">112</style>
            </volume>
            <dates>
                <year>
                    <style face="normal" size="100%">2015</style>
                </year>
                <pub-dates>
                    <date>
                        <style face="normal" size="100%">Mar 3</style>
                    </date>
                </pub-dates>
            </dates>
            <keywords>
                <keyword>
                    <style face="normal" size="100%">Age Factors</style>
                </keyword>
                <keyword>
                    <style face="normal" size="100%">Aged</style>
                </keyword>
                <keyword>
                    <style face="normal" size="100%">Female</style>
                </keyword>
                <keyword>
                    <style face="normal" size="100%">Risk Assessment</style>
                </keyword>
            </keywords>
            <abstract>
                <style face="normal" size="100%">test abstract
                </style>
            </abstract>
            <urls>
                <related-urls>
                    <url>
                        <style face="normal" size="100%">http://www.ncbi.nlm.nih.gov/pubmed/25647015</style>
                    </url>
                </related-urls>
                <pdf-urls>
                    <url>
                        <style face="normal" size="100%">
                            file://localhost/Users/user/Documents/Bookends/Attachments/Ahmad%20et%20al%202015.pdf
                        </style>
                    </url>
                </pdf-urls>
            </urls>
            <isbn>
                <style face="normal" size="100%">1532-1827 (Electronic)&#xD;0007-0920 (Linking)</style>
            </isbn>
            <electronic-resource-num>
                <style face="normal" size="100%">10.1038/bjc.2014.606</style>
            </electronic-resource-num>
            <accession-num>
                <style face="normal" size="100%">25647015</style>
            </accession-num>
        </record>
    </records>
</xml>
"""

MULTI = """\
<?xml version="1.0" encoding="UTF-8"?>
<xml>
    <records>
        <record>
            <ref-type name="Journal Article">17</ref-type>
            <contributors>
                <authors>
                    <author>
                        <style face="normal" font="default" size="100%">Chapman, A. G.</style>
                    </author>
                </authors>
            </contributors>
            <titles>
                <title>
                    <style face="normal" font="default" size="100%">An ecological basis for reforestation of submariginal lands in the Central Hardwood Region</style>
                </title>
                <secondary-title>
                    <style face="normal" font="default" size="100%">Ecology</style>
                </secondary-title>
                <alt-title>
                    <style face="normal" font="default" size="100%">Ecology</style>
                </alt-title>
            </titles>
            <pages>
                <style face="normal" font="default" size="100%">93-105</style>
            </pages>
            <volume>
                <style face="normal" font="default" size="100%">18</style>
            </volume>
            <number>
                <style face="normal" font="default" size="100%">1</style>
            </number>
            <dates>
                <year>
                    <style face="normal" font="default" size="100%">1937</style>
                </year>
                <pub-dates>
                    <date>
                        <style face="normal" font="default" size="100%">Jan</style>
                    </date>
                </pub-dates>
            </dates>
        </record>
        <record>
            <ref-type name="Book">6</ref-type>
            <contributors>
                <authors>
                    <author>
                        <style face="normal" font="default" size="100%">Strohecker, H. F.</style>
                    </author>
                </authors>
            </contributors>
            <titles>
                <title>
                    <style face="normal" font="default" size="100%">A survey of soil temperatures in the Chicago area</style>
                </title>
                <secondary-title>
                    <style face="normal" font="default" size="100%">Ecology</style>
                </secondary-title>
            </titles>
            <pages>
                <style face="normal" font="default" size="100%">162-168</style>
            </pages>
            <volume>
                <style face="normal" font="default" size="100%">18</style>
            </volume>
            <number>
                <style face="normal" font="default" size="100%">1</style>
            </number>
            <dates>
                <year>
                    <style face="normal" font="default" size="100%">1937</style>
                </year>
            </dates>
        </record>
        <record>
            <ref-type name="Journal Article">17</ref-type>
            <contributors>
                <authors>
                    <author>
                        <style face="normal" font="default" size="100%">Ainley, D.G.</style>
                    </author>
                    <author>
                        <style face="normal" font="default" size="100%">Ribic, C.A.</style>
                    </author>
                    <author>
                        <style face="normal" font="default" size="100%">Wodd, R.C.</style>
                    </author>
                </authors>
            </contributors>
            <titles>
                <title>
                    <style face="normal" font="default" size="100%">A demographic study of the south polar skua</style>
                    <style face="italic" font="default" size="100%"> Catharacta maccormicki</style>
                    <style face="normal" font="default" size="100%"> at Cape Crozier</style>
                </title>
                <secondary-title>
                    <style face="normal" font="default" size="100%">Journal of Animal Ecology</style>
                </secondary-title>
            </titles>
            <pages>
                <style face="normal" font="default" size="100%">1-20</style>
            </pages>
            <volume>
                <style face="normal" font="default" size="100%">59</style>
            </volume>
            <dates>
                <year>
                    <style face="normal" font="default" size="100%">1990</style>
                </year>
            </dates>
            <label>
                <style face="normal" font="default" size="100%">B4</style>
            </label>
            <urls />
        </record>
    </records>
</xml>
"""

EXPORT = """\
<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<xml>
    <records>
        <record>
            <ref-type name="Book">2</ref-type>
            <contributors>
                <secondary-authors>
                    <author>Bhattacharyya, R.</author>
                    <author>McCormick, M. E.</author>
                </secondary-authors>
            </contributors>
            <titles>
                <title>Wave Energy Conversion</title>
            </titles>
            <keywords>
                <keyword>waves</keyword>
                <keyword>agua</keyword>
            </keywords>
            <dates>
                <year>2013</year>
            </dates>
            <publisher>Elsevier Science</publisher>
            <pub-location>Amsterdam</pub-location>
            <isbn>9780080442129</isbn>
        </record>
    </records>
</xml>
"""


def test_a_real_export_imports_the_record_it_contains(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.xml", ARTICLE))

    assert len(report.added) == 1, report.warnings
    assert [reference.type for reference in manager.find("lifetime risk")] == ["article-journal"]


def test_the_record_keeps_its_bibliographic_fields(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.xml", ARTICLE))

    reference = manager.find("Trends in the lifetime risk")[0]
    assert reference.fields["title"] == (
        "Trends in the lifetime risk of developing cancer in Great Britain: "
        "comparison of risk for those born from 1930 to 1960"
    )
    assert reference.fields["author"] == [
        {"family": "Ahmad", "given": "AS"},
        {"family": "Ormiston-Smith", "given": "N"},
        {"family": "Sasieni", "given": "PD"},
    ]
    assert reference.fields["container-title"] == "Br J Cancer"
    assert reference.fields["volume"] == "112"
    assert reference.fields["issue"] == "5"
    assert reference.fields["page"] == "943-7"
    assert reference.fields["issued"] == {"date-parts": [[2015]]}
    assert reference.fields["DOI"] == "10.1038/bjc.2014.606"
    assert reference.fields["URL"] == "http://www.ncbi.nlm.nih.gov/pubmed/25647015"
    assert reference.fields["abstract"] == "test abstract"
    assert reference.fields["keyword"] == "Age Factors, Aged, Female, Risk Assessment"
    assert reference.fields["ISBN"] == "1532-1827 (Electronic) 0007-0920 (Linking)"


def test_a_pub_date_is_kept_beside_the_year(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.xml", ARTICLE))

    reference = manager.find("Trends in the lifetime risk")[0]
    assert reference.fields["issued"] == {"date-parts": [[2015]]}
    assert reference.refman_extra["date"] == "Mar 3"


def test_every_record_of_a_multi_record_export_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.xml", MULTI))

    assert len(report.added) == 3, report.warnings
    assert [reference.type for reference in manager.find("reforestation")] == ["article-journal"]
    assert [reference.type for reference in manager.find("soil temperatures")] == ["book"]
    assert [reference.type for reference in manager.find("south polar skua")] == ["article-journal"]


def test_a_second_record_and_its_label_come_through(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.xml", MULTI))

    skua = manager.find("south polar skua")[0]
    assert skua.citation_key == "B4"
    assert skua.fields["title"] == (
        "A demographic study of the south polar skua Catharacta maccormicki at Cape Crozier"
    )
    assert skua.fields["container-title"] == "Journal of Animal Ecology"
    assert skua.fields["issued"] == {"date-parts": [[1990]]}


def test_a_book_keeps_its_editor_publisher_and_isbn(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.xml", EXPORT))

    book = manager.find("Wave Energy Conversion")[0]
    assert book.type == "book"
    assert book.fields["editor"] == [
        {"family": "Bhattacharyya", "given": "R."},
        {"family": "McCormick", "given": "M. E."},
    ]
    assert book.fields["publisher"] == "Elsevier Science"
    assert book.fields["publisher-place"] == "Amsterdam"
    assert book.fields["ISBN"] == "9780080442129"
    assert book.fields["keyword"] == "waves, agua"
    assert book.fields["issued"] == {"date-parts": [[2013]]}
