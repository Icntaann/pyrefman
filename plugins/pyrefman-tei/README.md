# pyrefman-tei

Exports a [pyrefman](https://github.com/Icntaann/pyrefman) library as
[TEI P5](https://www.tei-c.org/release/doc/tei-p5-doc/en/html/), the XML encoding the Text
Encoding Initiative defines for scholarly editions: a `pyrefman.exporters` entry point named
`tei`. Export only, because TEI describes an edition to be read, not a format to be read
back into the library.

```sh
pip install pyrefman pyrefman-tei
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
manager.export_to("library.xml", fmt="tei")
```

## One document, one record per reference

The exporter writes a single document. Its root is `<TEI>` in the namespace
`http://www.tei-c.org/ns/1.0`, it carries one `<teiHeader>`, and the body holds a
`<listBibl>` with one `<biblStruct>` per reference, in library order:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader>
    <fileDesc>
      <titleStmt><title>pyrefman library export</title></titleStmt>
      <publicationStmt><p>unpublished</p></publicationStmt>
      <sourceDesc><p>Generated from a pyrefman library</p></sourceDesc>
    </fileDesc>
  </teiHeader>
  <text>
    <body>
      <listBibl>
        <biblStruct type="article-journal">
          <analytic>
            <title level="a">Benthic response to ice-edge-induced particle flux</title>
            <author>
              <persName><forename>Ingo</forename><surname>Schewe</surname></persName>
            </author>
            <idno type="DOI">10.1007/s00300-003-0526-8</idno>
          </analytic>
          <monogr>
            <title level="j">Polar Biology</title>
            <imprint>
              <biblScope unit="volume">26</biblScope>
              <biblScope unit="issue">9</biblScope>
              <biblScope unit="page">610-620</biblScope>
              <date>2003</date>
            </imprint>
          </monogr>
          <ptr target="https://doi.org/10.1007/s00300-003-0526-8"/>
        </biblStruct>
      </listBibl>
    </body>
  </text>
</TEI>
```

## Where each field goes

A CSL type that describes part of a larger work — a journal article, a chapter, a
conference paper, a webpage — is **analytic**. Its own title, authors and DOI sit in
`<analytic>`, and the journal or book it belongs to sits in `<monogr>`. Every other type,
such as a book or a thesis, is **monographic**: title, authors and DOI sit in `<monogr>`
and no `<analytic>` is written.

| CSL | TEI |
|---|---|
| `title` | `analytic/title[@level="a"]` for an analytic type, else `monogr/title[@level="m"]` |
| `container-title` | `monogr/title[@level="j"]` for a periodical, else `[@level="m"]` |
| `author` | `author/persName` (`forename`, `surname`) or `author/name` for a literal |
| `editor` | `editor/persName` or `editor/name`, in `monogr` |
| `issued` | `monogr/imprint/date`, written as its year (`2019-05-17` → `2019`) |
| `publisher` | `monogr/imprint/publisher` |
| `publisher-place` | `monogr/imprint/pubPlace` |
| `volume`, `issue`, `page` | `monogr/imprint/biblScope` with `unit="volume"`, `"issue"`, `"page"` |
| `DOI` | `idno[@type="DOI"]` beside the work it identifies |
| `URL` | `ptr[@target]`, a direct child of `biblStruct` |

A title is written as-is; XML escaping is left to the serializer, so `&`, `<` and a quote
survive. A reference without authors or without a year still exports: the missing element
is simply absent, and the document stays well-formed. A reference with neither a
`container-title` nor a monographic type still gets a `<monogr>`, because `biblStruct`
expects one, even when it carries only an `<imprint>`.

**Status: alpha.**
