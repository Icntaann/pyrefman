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
