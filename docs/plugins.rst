Plugins
=======

These ship as separate distributions from this repository, so each one keeps its own source
tree under ``plugins/`` and its own README. Each is documented on the port page it belongs
to, so the contract and its implementations are read in one place: :doc:`api`.

Every group a plugin can claim maps to a port, and no group is declared without one
(ADR-0015). A missing half is reported at startup: constructing a
:class:`ReferenceManager <pyrefman.ReferenceManager>` raises one ``UserWarning`` per problem
and
:attr:`ReferenceManager.plugin_warnings <pyrefman.ReferenceManager.plugin_warnings>` lists
the same sentences — a resolver whose scheme no installed kind owns, or a kind no installed
resolver claims.

.. list-table::
   :header-rows: 1

   * - Group
     - Port
     - What it provides
   * - ``pyrefman.importers``
     - :class:`Importer <pyrefman.ports.Importer>`
     - reads a file format
   * - ``pyrefman.sources``
     - :class:`Source <pyrefman.ports.Source>`
     - reads a whole library: records, their files and their filing
   * - ``pyrefman.exporters``
     - :class:`Exporter <pyrefman.ports.Exporter>`
     - writes a file format
   * - ``pyrefman.resolvers``
     - :class:`Resolver <pyrefman.ports.Resolver>`
     - looks an identifier up
   * - ``pyrefman.identifiers``
     - :class:`IdentifierKind <pyrefman.core.resolution.IdentifierKind>`
     - recognises one identifier scheme
   * - ``pyrefman.layouts``
     - :class:`Layout <pyrefman.ports.Layout>`
     - places records and names their files
   * - ``pyrefman.repositories``
     - :class:`Repository <pyrefman.ports.Repository>`
     - stores records

.. list-table::
   :header-rows: 1

   * - Package
     - What it does
     - Reference
   * - ``pyrefman-bibtex``
     - reads BibTeX and BibLaTeX, writes BibLaTeX
     - :class:`pyrefman_bibtex.BibTeXImporter`, :class:`pyrefman_bibtex.BibTeXExporter`
   * - ``pyrefman-csl``
     - reads and writes CSL-JSON and CSL YAML
     - :class:`pyrefman_csl.CslJsonImporter`, :class:`pyrefman_csl.CslJsonExporter`,
       :class:`pyrefman_csl.CslYamlImporter`, :class:`pyrefman_csl.CslYamlExporter`
   * - ``pyrefman-csv``
     - writes a CSV table
     - :class:`pyrefman_csv.CsvExporter`
   * - ``pyrefman-doi``
     - owns the DOI kind and resolves any DOI through doi.org content negotiation
     - :func:`pyrefman_doi.doi_kind`, :class:`pyrefman_doi.DoiResolver`
   * - ``pyrefman-crossref``
     - resolves a DOI through the Crossref API
     - :class:`pyrefman_crossref.CrossrefResolver`
   * - ``pyrefman-dblp``
     - owns the ``dblp`` identifier and resolves a DBLP record key
     - :class:`pyrefman_dblp.DblpResolver`, :func:`pyrefman_dblp.dblp_kind`
   * - ``pyrefman-arxiv``
     - resolves an arXiv id
     - :class:`pyrefman_arxiv.ArxivResolver`
   * - ``pyrefman-pdf``
     - reads a PDF's XMP and DocInfo metadata
     - :class:`pyrefman_pdf.PdfImporter`
   * - ``pyrefman-ris``
     - reads and writes RIS exports from library catalogues
     - :class:`pyrefman_ris.RisImporter`, :class:`pyrefman_ris.RisExporter`
   * - ``pyrefman-openlibrary``
     - resolves an ISBN through Open Library, the first of the ISBN sources
     - :class:`pyrefman_openlibrary.OpenLibraryResolver`
   * - ``pyrefman-hayagriva``
     - reads and writes Hayagriva bibliographies for Typst
     - :class:`pyrefman_hayagriva.HayagrivaImporter`, :class:`pyrefman_hayagriva.HayagrivaExporter`
   * - ``pyrefman-isbn``
     - owns the ISBN kind; the three sources are packages of their own
     - :func:`pyrefman_isbn.isbn_kind`
   * - ``pyrefman-cff``
     - reads and writes Citation File Format files, one entry per file
     - :class:`pyrefman_cff.CffImporter`, :class:`pyrefman_cff.CffExporter`
   * - ``pyrefman-googlebooks``
     - resolves an ISBN through the Google Books API
     - :class:`pyrefman_googlebooks.GoogleBooksResolver`
   * - ``pyrefman-endnote``
     - reads EndNote XML and tagged ``.enw`` text, writes XML
     - :class:`pyrefman_endnote.EndnoteImporter`, :class:`pyrefman_endnote.EndnoteExporter`
   * - ``pyrefman-wikipedia``
     - resolves an ISBN through Wikidata and reports the English Wikipedia article
     - :class:`pyrefman_wikipedia.WikipediaResolver`
   * - ``pyrefman-medline``
     - imports PubMed ``.nbib`` exports and PubMed XML
     - :class:`pyrefman_medline.MedlineImporter`
   * - ``pyrefman-pubmed``
     - resolves a PMID through PubMed and owns the PMID kind
     - :class:`pyrefman_pubmed.PubmedResolver`, :class:`pyrefman_pubmed.PubmedKind`
   * - ``pyrefman-marc``
     - reads MARCXML from library catalogues
     - :class:`pyrefman_marc.MarcImporter`
   * - ``pyrefman-bibframe``
     - reads and writes BIBFRAME 2.0 RDF/XML, one record per Work
     - :class:`pyrefman_bibframe.BibframeImporter`, :class:`pyrefman_bibframe.BibframeExporter`
   * - ``pyrefman-mods``
     - reads and writes MODS records from repository exports
     - :class:`pyrefman_mods.ModsImporter`, :class:`pyrefman_mods.ModsExporter`
   * - ``pyrefman-tagged``
     - imports ISI / Web of Science, RefWorks, Refer / BibIX and Ovid tagged text
     - :class:`pyrefman_tagged.IsiImporter`, :class:`pyrefman_tagged.RefworksImporter`,
       :class:`pyrefman_tagged.ReferImporter`, :class:`pyrefman_tagged.OvidImporter`
   * - ``pyrefman-tei``
     - writes TEI P5 documents for scholarly editions
     - :class:`pyrefman_tei.TeiExporter`
   * - ``pyrefman-zotero``
     - reads a live Zotero library and its attachments as a Source, and reads and writes
       Zotero RDF/XML exports
     - :class:`pyrefman_zotero.ZoteroSource`, :class:`pyrefman_zotero.ZoteroRdfImporter`,
       :class:`pyrefman_zotero.ZoteroRdfExporter`

The notes each package ships with
---------------------------------

.. toctree::
   :maxdepth: 1

   plugin-bibtex
   plugin-csl
   plugin-csv
   plugin-doi
   plugin-crossref
   plugin-dblp
   plugin-arxiv
   plugin-pdf
   plugin-ris
   plugin-openlibrary
   plugin-hayagriva
   plugin-isbn
   plugin-cff
   plugin-googlebooks
   plugin-endnote
   plugin-wikipedia
   plugin-medline
   plugin-pubmed
   plugin-marc
   plugin-bibframe
   plugin-mods
   plugin-tagged
   plugin-tei
   plugin-zotero
