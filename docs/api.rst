API reference
=============

Every public entry point, generated from the docstrings in ``src/pyrefman``. The docstrings
are written in the NumPy style, the one the SciPy project uses.

The façade
----------

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.ReferenceManager
   pyrefman.Reference
   pyrefman.Attachment

Query
-----

What ``find`` asks. A Query is a value, not an action: a bare term, a field query, the
query that matches everything, and the three ways to combine them: conjunction,
disjunction and negation (ADR-0019). The field register decides which names exist, what
kind of value each one holds and which operators it admits; a word whose head is not a
register name stays a term. ``parse`` reads the text form into a value and ``str`` writes it
back, so ``field:value`` with an operator after the colon names the same query
``Query.field(...)`` builds, ``and`` and adjacency conjoin, ``or`` disjoins, ``not`` and a
leading ``-`` negate, parentheses group, a quoted run holds spaces, and a value is quoted
wherever writing it bare would read as something else. ``Query.term(...)``,
``Query.field(...)`` and ``Query.collection(...)`` build the three leaves without text, the
last of them naming a collection path that nobody has to quote. A query can be built without
text as well: ``&``, ``|`` and ``~`` combine two values the way the text form does, and each
one leaves the node canonical: nested connectives flattened, a repeated child kept once, the
children in their canonical order, a single child standing for itself, and two negations
cancelled. Text that cannot be a query raises ``QuerySyntaxError``. Every text a query
touches goes through one fold, in the core, before anything is stored, compared or indexed
(ADR-0021); ``FOLD_VERSION`` names the rule, and the text a record contributes (its search
text) is built from it. A Searcher may narrow the candidates but never decides: ``matches``
and ``rank`` are the one answer every path shares (ADR-0020). The register and the search
text live in ``pyrefman.core.fields``, the fold in ``pyrefman.core.fold`` and the ranking in
``pyrefman.core.ranking``; ``pyrefman.core.query`` holds the algebra and the text form.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.core.query.Query
   pyrefman.core.query.QuerySyntaxError
   pyrefman.core.query.parse
   pyrefman.core.query.MatchAll
   pyrefman.core.query.MATCH_ALL
   pyrefman.core.query.Term
   pyrefman.core.query.FieldQuery
   pyrefman.core.query.And
   pyrefman.core.query.Or
   pyrefman.core.query.Not
   pyrefman.core.fold.fold
   pyrefman.core.fold.FOLD_VERSION
   pyrefman.core.fields.FieldSpec
   pyrefman.core.fields.FIELDS
   pyrefman.core.fields.field_spec
   pyrefman.core.fields.search_text
   pyrefman.core.fields.narrowing_needle
   pyrefman.core.ranking.matches
   pyrefman.core.ranking.rank
   pyrefman.core.ranking.matching

Ports
-----

The protocols a plugin implements. A plugin depends on these, never on an adapter.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.ports.Importer
   pyrefman.ports.Source
   pyrefman.ports.Exporter
   pyrefman.ports.Resolver
   pyrefman.ports.Layout
   pyrefman.ports.AttachmentLayout
   pyrefman.ports.Repository
   pyrefman.ports.Organizer
   pyrefman.ports.Searcher
   pyrefman.ports.SearchStatusProvider

Selection
---------

How ``import_from`` decides which importer reads a file: a Signature is what a plugin
claims, and ``choose`` applies the claims without running the plugin.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.core.selection.Signature
   pyrefman.core.selection.Selection
   pyrefman.core.selection.choose

Identifiers
-----------

What a value is depends on the kinds the installation provides. An identifier kind is a
value (a scheme, the patterns that find it and a validator that returns its canonical
form), and ``parse`` and ``find_identifiers`` consult only the registered kinds. ``resolve``
takes the installed resolvers and asks them, best priority first, when a value becomes a
record.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.core.resolution.Identifier
   pyrefman.core.resolution.IdentifierKind
   pyrefman.core.resolution.find_identifiers
   pyrefman.core.resolution.resolve

Head decoding
-------------

Selection matches signatures against decoded text, so the head of a file has to be decoded
whatever encoding wrote it. The whole-file reader applies the same policy for an importer,
which parses the text but does not guess its encoding.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.core.encoding.decode_head
   pyrefman.core.encoding.read_head
   pyrefman.core.encoding.read_text

Network
-------

A resolver answers by asking a source, and the sources differ only in what they call and in
how they word a failure. ``fetch`` makes the one request (with the caller's ``Accept``
header and timeout) and returns the status, the media type and an error sentence instead of
raising; ``fetch_json`` reads the JSON object out of an answer that carried one.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.core.http.Fetched
   pyrefman.core.http.fetch
   pyrefman.core.http.fetch_json

Reports
-------

What every call returns instead of raising: the shape of an import, a merge, a reconcile, a
conformance check, an organize run or a field update. ``OrganizeReport`` is the same shape
for a whole-Library run and for one Record selected by ``organize(dry_run=False, *,
key=None)``; a missing selector raises ``KeyError`` and a store without paths raises
``NotImplementedError`` before the selector is resolved. An import from a Source counts the
File records it created apart from the items it imported: ``added`` holds every record created, and
``file_records`` names the stand-alone attachments and notes among them. A warning about
one record follows the citation key the record was accepted under, and ``record_warnings``
indexes those lines by that key so a caller can answer for a single record without reading
the whole list; the flat ``warnings`` stays complete and ordered. A conformance report
carries the layout findings and, when the store can answer, a ``SearchStatus``: what
answers a query (the scan or the stored text) and whether what it reads is current. A
``Pattern`` is a format string over shared raw fields or a callable: a layout or
attachment callable takes the raw fields as keywords, while a ``key_pattern`` callable
takes ``(reference, taken)``. ``render()`` resolves a pattern against keyword fields and
``PatternError`` names what it could not. ``UpdateReport`` carries the saved reference
plus the actual record moves and managed attachment renames of a field, type or key
update; ``last_collision`` records the requested and used key when ``add()`` or an update
with ``refresh_key=True`` had to suffix a taken key.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.core.importing.ImportReport
   pyrefman.core.importing.ImportedEntry
   pyrefman.core.importing.SourceReading
   pyrefman.core.importing.SourceRecord
   pyrefman.core.importing.SourceFile
   pyrefman.core.merge.MergeReport
   pyrefman.core.reconcile.ReconcileReport
   pyrefman.core.reconcile.Finding
   pyrefman.core.conformance.ConformanceReport
   pyrefman.core.conformance.SearchStatus
   pyrefman.core.conformance.Misplaced
   pyrefman.core.organize.OrganizeReport
   pyrefman.core.organize.UpdateReport
   pyrefman.core.resolution.ResolutionReport
   pyrefman.core.patterns.Pattern
   pyrefman.core.patterns.PatternError
   pyrefman.core.patterns.render

Adapters
--------

The built-in implementations: a library on the filesystem, one in SQLite, and the layout that
names records.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.adapters.DefaultLayout
   pyrefman.adapters.DirectoryRepository
   pyrefman.adapters.free_path
   pyrefman.adapters.sqlite.SqliteRepository

Plugins
-------

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.plugins.Registry

Bundled plugins
---------------

The plugins that ship from this repository, each as its own distribution. A resolver
answers a scheme; an importer answers a file extension; a Source answers a library name; an
exporter answers a format name.
Installing one is all it takes for :class:`ReferenceManager <pyrefman.ReferenceManager>` to
use it. See :doc:`plugins` for installation and for what each package writes about itself.

Each plugin is documented on the page of the port it implements:
:doc:`generated/pyrefman.ports.Resolver` carries the resolvers,
:doc:`generated/pyrefman.ports.Importer` the importers,
:doc:`generated/pyrefman.ports.Source` the sources,
:doc:`generated/pyrefman.ports.Exporter` the exporter and
:doc:`generated/pyrefman.core.resolution.IdentifierKind` the identifier kinds, so the
contract and its implementations are read together.

.. list-table::
   :header-rows: 1

   * - Implementation
     - Package
     - Implements
   * - :class:`pyrefman_bibtex.BibTeXImporter`
     - ``pyrefman-bibtex``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.bib`` (BibTeX and BibLaTeX)
   * - :class:`pyrefman_bibtex.BibTeXExporter`
     - ``pyrefman-bibtex``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``bibtex`` (writes BibLaTeX)
   * - :class:`pyrefman_csl.CslJsonImporter`
     - ``pyrefman-csl``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.json``
   * - :class:`pyrefman_csl.CslJsonExporter`
     - ``pyrefman-csl``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``csl-json``
   * - :class:`pyrefman_csl.CslYamlImporter`
     - ``pyrefman-csl``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.yaml``
   * - :class:`pyrefman_csl.CslYamlExporter`
     - ``pyrefman-csl``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``csl-yaml``
   * - :class:`pyrefman_csv.CsvExporter`
     - ``pyrefman-csv``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``csv``
   * - :func:`pyrefman_doi.doi_kind`
     - ``pyrefman-doi``
     - :class:`IdentifierKind <pyrefman.core.resolution.IdentifierKind>`, scheme ``doi``
   * - :class:`pyrefman_doi.DoiResolver`
     - ``pyrefman-doi``
     - :class:`Resolver <pyrefman.ports.Resolver>`, scheme ``doi``
   * - :class:`pyrefman_googlebooks.GoogleBooksResolver`
     - ``pyrefman-googlebooks``
     - :class:`Resolver <pyrefman.ports.Resolver>`, scheme ``isbn``
   * - :class:`pyrefman_crossref.CrossrefResolver`
     - ``pyrefman-crossref``
     - :class:`Resolver <pyrefman.ports.Resolver>`, scheme ``doi``
   * - :class:`pyrefman_arxiv.ArxivResolver`
     - ``pyrefman-arxiv``
     - :class:`Resolver <pyrefman.ports.Resolver>`, scheme ``arxiv``
   * - :func:`pyrefman_arxiv.arxiv_kind`
     - ``pyrefman-arxiv``
     - :class:`IdentifierKind <pyrefman.core.resolution.IdentifierKind>`, scheme ``arxiv``
   * - :class:`pyrefman_dblp.DblpResolver`
     - ``pyrefman-dblp``
     - :class:`Resolver <pyrefman.ports.Resolver>`, scheme ``dblp``
   * - :class:`pyrefman_openlibrary.OpenLibraryResolver`
     - ``pyrefman-openlibrary``
     - :class:`Resolver <pyrefman.ports.Resolver>`, scheme ``isbn``
   * - :func:`pyrefman_dblp.dblp_kind`
     - ``pyrefman-dblp``
     - :class:`IdentifierKind <pyrefman.core.resolution.IdentifierKind>`, scheme ``dblp``
   * - :func:`pyrefman_isbn.isbn_kind`
     - ``pyrefman-isbn``
     - :class:`IdentifierKind <pyrefman.core.resolution.IdentifierKind>`, scheme ``isbn``
   * - :class:`pyrefman_pubmed.PubmedResolver`
     - ``pyrefman-pubmed``
     - :class:`Resolver <pyrefman.ports.Resolver>`, scheme ``pmid``
   * - :class:`pyrefman_wikipedia.WikipediaResolver`
     - ``pyrefman-wikipedia``
     - :class:`Resolver <pyrefman.ports.Resolver>`, scheme ``isbn``
   * - :class:`pyrefman_pubmed.PubmedKind`
     - ``pyrefman-pubmed``
     - :class:`IdentifierKind <pyrefman.core.resolution.IdentifierKind>`, scheme ``pmid``
   * - :class:`pyrefman_pdf.PdfImporter`
     - ``pyrefman-pdf``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.pdf``
   * - :class:`pyrefman_ris.RisImporter`
     - ``pyrefman-ris``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.ris``
   * - :class:`pyrefman_ris.RisExporter`
     - ``pyrefman-ris``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``ris``
   * - :class:`pyrefman_hayagriva.HayagrivaImporter`
     - ``pyrefman-hayagriva``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.yaml``
   * - :class:`pyrefman_hayagriva.HayagrivaExporter`
     - ``pyrefman-hayagriva``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``hayagriva``
   * - :class:`pyrefman_cff.CffImporter`
     - ``pyrefman-cff``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.cff``
   * - :class:`pyrefman_cff.CffExporter`
     - ``pyrefman-cff``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``cff``
   * - :class:`pyrefman_endnote.EndnoteImporter`
     - ``pyrefman-endnote``
     - :class:`Importer <pyrefman.ports.Importer>`, extensions ``.xml`` and ``.enw``
       (XML and tagged text)
   * - :class:`pyrefman_endnote.EndnoteExporter`
     - ``pyrefman-endnote``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``endnote`` (writes XML)
   * - :class:`pyrefman_medline.MedlineImporter`
     - ``pyrefman-medline``
     - :class:`Importer <pyrefman.ports.Importer>`, extensions ``.nbib`` and ``.xml``
       (tagged MEDLINE and PubMed XML)
   * - :class:`pyrefman_marc.MarcImporter`
     - ``pyrefman-marc``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.xml``
   * - :class:`pyrefman_bibframe.BibframeImporter`
     - ``pyrefman-bibframe``
     - :class:`Importer <pyrefman.ports.Importer>`, extensions ``.rdf`` and ``.xml``
   * - :class:`pyrefman_bibframe.BibframeExporter`
     - ``pyrefman-bibframe``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``bibframe``
   * - :class:`pyrefman_mods.ModsImporter`
     - ``pyrefman-mods``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.xml``
   * - :class:`pyrefman_mods.ModsExporter`
     - ``pyrefman-mods``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``mods``
   * - :class:`pyrefman_tagged.IsiImporter`
     - ``pyrefman-tagged``
     - :class:`Importer <pyrefman.ports.Importer>`, extensions ``.txt`` and ``.isi``
   * - :class:`pyrefman_tagged.RefworksImporter`
     - ``pyrefman-tagged``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.txt``
   * - :class:`pyrefman_tagged.ReferImporter`
     - ``pyrefman-tagged``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.txt``
   * - :class:`pyrefman_tagged.OvidImporter`
     - ``pyrefman-tagged``
     - :class:`Importer <pyrefman.ports.Importer>`, extension ``.txt``
   * - :class:`pyrefman_tei.TeiExporter`
     - ``pyrefman-tei``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``tei`` (writes TEI P5)
   * - :class:`pyrefman_zotero.ZoteroSource`
     - ``pyrefman-zotero``
     - :class:`Source <pyrefman.ports.Source>`, name ``zotero``, reads ``zotero.sqlite``
   * - :class:`pyrefman_zotero.ZoteroRdfImporter`
     - ``pyrefman-zotero``
     - :class:`Importer <pyrefman.ports.Importer>`, extensions ``.rdf`` and ``.xml``
   * - :class:`pyrefman_zotero.ZoteroRdfExporter`
     - ``pyrefman-zotero``
     - :class:`Exporter <pyrefman.ports.Exporter>`, format ``zotero-rdf``
