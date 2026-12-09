# Format fixtures in this workspace

The clones under `sources/` (workspace root, outside this repository) contain real files
written by the tools a plugin must read. Paths below are relative to the workspace root.
Lift a small excerpt into a test; do not commit the source-tool files. If the workspace is
not present, synthesise the shape from the format's specification and say so in the test.

## RIS

`sources/jabref/jablib/src/test/resources/org/jabref/logic/importer/fileformat/`

- `RisImporterTestScopus.ris` — a real catalogue export and the best single sample.
- `RisImporterTest1.ris` — date and type torture, including UTF-8 BOM and `PY  - 2001/09/01/`.
- `RisImporterTestDate1.1.ris`, `RisImporterTestDate1.2.ris` — date variants.
- `RisImporterCorrupted.ris` — a deliberately broken block.
- `sources/zotero/test/tests/data/book_and_child_note.ris` — a minimal record.

## CSL YAML

No committed `.yaml` fixture exists. JabRef writes it from:

- `sources/jabref/jablib/src/main/resources/resource/layout/yaml.begin.layout`
- `sources/jabref/jablib/src/main/resources/resource/layout/yaml.end.layout`
- `sources/jabref/jablib/src/test/java/org/jabref/logic/exporter/YamlExporterTest.java`

Shape: `---`, a `references:` root, then one item per record with lower-case `doi`/`url`,
scalar `issued` and `- literal:` names.

## Hayagriva

- `sources/jabref/jablib/src/test/resources/org/jabref/logic/importer/fileformat/basic.yml`
  — Hayagriva's own test data, 40+ entries, comment header, four-space indent.
- `sources/papis/tests/resources/hayagriva_1_out.yml` — an unwrapped single entry.
- `sources/jabref/jablib/src/test/java/org/jabref/logic/importer/fileformat/HayagrivaImporterTest.java`
  and `HayagrivaYamlExporterTest.java` — the shapes JabRef produces and accepts.

A keyed entry is a column-zero citation key followed by an indented `type:` mapping; a
`parent` block carries the periodical or book.

## BibLaTeX

- `sources/jabref/jablib/src/main/resources/Chocolate.bib` — genuine biblatex
  (`journaltitle`, `date`).
- `sources/jabref/jablib/src/test/resources/testbib/testjabref.bib` — mixed dialects.
- `sources/jabref/jablib/src/test/resources/testbib/complex.bib`,
  `special-fields.bib` — more field shapes.
- `sources/papis/tests/resources/bibtex/{1,2,3}.bib` — smaller mixed samples.

## CSV

No bibliographic CSV exists in the workspace. Synthesise from the column contract in the
plugin; the interesting cases are a comma, a quote and a newline inside a cell, a
semicolon-joined author list and a non-ASCII title.

## EndNote XML

`sources/jabref/jablib/src/test/resources/org/jabref/logic/importer/fileformat/`

- `EndnoteXmlImporterTestArticle.xml` + `.bib` — a Bookends export of one article; every
  value sits inside `<style face="normal" size="100%">`.
- `EndnoteXmlImporterTestLabelAndMultiTitle.xml` + `.bib` — three mixed records, `<alt-title>`
  beside `<secondary-title>` and both `<periodical>` and `<alt-periodical>`.
- `sources/jabref/jablib/src/test/resources/org/jabref/logic/exporter/EndnoteXmlExportTestSingleBookEntry.xml`
  — the shape JabRef writes, with no `<style>` wrappers at all.
- `sources/zotero-translators/Endnote XML.js` — which element names may appear, both ways.

Text must be collected recursively, because the `<style>` wrapper is optional and nested
differently per producer. `<dates><year>` and `<dates><pub-dates><date>` are separate
values, `<isbn>` doubles as the ISSN field, and `ref-type` carries a name *and* a number
that do not always agree.

## EndNote tagged text

- `Endnote.book.example.enw` — a real German export: umlauts, `%7`, `%@`, no final newline.
- `Endnote.entries.enw` — tag torture: `%0` repeated mid-file, `%R` twice, a backslash in `%O`.
- `Endnote.pattern.A.enw`, `Endnote.pattern.E.enw`, `Endnote.pattern.no_enw` — degenerate
  one-line files.

There is no record separator: a new `%0` starts the next record, and the last line may end
without a newline. Assertions live inline in `EndnoteImporterTest.java`; no `.bib` pairs.

## MODS

- `MODSImporterTestModsCollection.xml` + `.bib` — three records, namespaced, ISO-8859-1.
- `MODSImporterTestGenreMapping.xml` + `.bib` — `genre` alone decides the type.
- `MODSImporterTestAllFields.xml` + `.bib` — everything at once, four `originInfo` dates
  distinguished only by element name.
- `MODSImporterTestMinimal.xml` — an empty `<mods>` expects an empty `.bib`.
- `sources/zotero/test/tests/data/mods.xml` — Zotero's export shape.

The namespace is `http://www.loc.gov/mods/v3` in every file, sometimes bound to a prefix;
both `<mods>` and `<modsCollection>` are roots. `part/extent` uses `unit="pages"` as often
as `unit="page"`.

## CFF

- `CffImporterTestValid.cff` — the canonical minimal file: `name-particle`, `name-suffix`,
  an empty `identifiers`.
- `CffImporterTestMultilineAbstract.cff` — an `|` block over fifteen lines.
- `CffImporterPreferredCitation.cff` — a main entry plus the `preferred-citation` block.
- `sources/jabref/CITATION.cff` — a real `cffinit` 1.2.0 file with folded `>-` scalars.
- `CffImporterTestInvalid1.cff`, `CffImporterTestInvalid2.cff` — what is genuinely invalid;
  `CffImporterTestUnknownFields.cff` shows that an unknown key is not.

`cff-version` is a string, quoted or bare, and the schema pins it to `1.2.0`. Both `>`
folding and `|` literal blocks occur, and the abstract has to keep its newlines.

## MEDLINE

- `NbibImporterTest.nbib` + `.bib` — the best single sample: `FAU`/`AU` pairs, `LID` with
  `[doi]`, `PT`, `SI`, `CTI`, `VTI`.
- `MedlineImporterTestArticleID.xml` + `.bib` — PubMed XML with `ELocationID` and
  `ArticleIdList`.
- `MedlinePlainImporterTestCompleteEntry.txt` + `.bib` — the same tags through the plain
  reader.
- `MedlineImporterTestMalformedEntry.xml` — the error path.

A tag is four characters plus `- `, and a wrapped line is indented six spaces. `FAU` holds
the full name where `AU` holds the abbreviated one. The month of a `PubDate` is a number or
an abbreviation.

## MARCXML

- `MarcXmlParserTestBook.xml` + `.bib` — a DNB SRU answer with no namespace declaration at
  all: `zs:` prefixes and a bare `<record>` inside `zs:recordData`.
- `MarcXmlParserTestArticle.xml` + `.bib` — a chapter in a Festschrift; `773 $t` names the
  book. The JabRef fixture is itself truncated, so close it before parsing.
- `DnbMarcXmlParentJournalRecord.xml` — `773 $t` becomes a journal.
- `sources/jabref/jablib/src/test/resources/org/jabref/logic/importer/bibframe/article.marcxml`
  and `book.marcxml` — a bare `<record>` with `041`, `100`, `245`, `264` and `773`.
- `DnbMarcXmlIsbnOrderingRecord.xml`, `DnbMarcXmlFulltextRecord.xml`,
  `DnbMarcXmlContentDescriptionRecord.xml` — one field each, asserted in
  `MarcXmlParserTest.java`.

Two envelopes: a bare `<record>` and the SRU response wrapping it, with and without the
`marc:` prefix. Indicators carry meaning (`773 0,8`, `264 ind2=1` publishes, `ind2=4` does
not), the page range uses `--`, and `leader`/`008` are positional rather than named.

## Zotero database

`sources/zotero` is the application source, not an export: there is no sample `zotero.sqlite`
to lift, so a test builds a synthetic one from the schema.

- `sources/zotero/resource/schema/userdata.sql` — the user-data tables: `items`, `itemData`,
  `itemDataValues`, `creators`, `tags`, `collections`, `libraries`, `itemAttachments`,
  `itemNotes`, `deletedItems`, and the `*Combined` tables Zotero actually queries.
- `sources/zotero/resource/schema/system-107.sql` — the seed rows: item types, fields,
  creator types and `baseFieldMappings` (a `case` stores its title in `caseName`, not `title`).
- `sources/zotero/resource/schema/triggers.sql` — the constraints a reader relies on: a child
  item has no collection of its own, and a membership stays in its library.
- `sources/zotero/test/tests/data/test.sqlite` — real SQLite but a single `test` table; the
  Mendeley fixture beside it is encrypted, not a database. Neither is a usable fixture.

The data directory holds `zotero.sqlite` and `storage/<ITEMKEY>/<file>`. Zotero's profile is
elsewhere and holds `prefs.js`; `extensions.zotero.baseAttachmentPath` there is the only way
to resolve a linked file stored as `attachments:<rel>`. Link modes are 0 imported file,
1 imported URL snapshot, 2 linked file, 3 linked URL, 4 embedded image
(`sources/zotero/chrome/content/zotero/xpcom/attachments.js`). `resource/schema/global/` is an
empty submodule in this clone, so Zotero's authoritative CSL mapping is unavailable; use the
repo's own table.
