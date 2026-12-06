Plugins
=======

These ship as separate distributions from this repository, so each one keeps its own source
tree under ``plugins/`` and its own README. Their reference lives on the :doc:`api` page,
next to the ports they implement.

.. list-table::
   :header-rows: 1

   * - Package
     - What it does
     - Reference
   * - ``pyrefman-crossref``
     - resolves a DOI through the Crossref API
     - :class:`pyrefman_crossref.CrossrefResolver`
   * - ``pyrefman-arxiv``
     - resolves an arXiv id
     - :class:`pyrefman_arxiv.ArxivResolver`
   * - ``pyrefman-pdf``
     - reads a PDF's XMP and DocInfo metadata
     - :class:`pyrefman_pdf.PdfImporter`

The notes each package ships with
---------------------------------

.. toctree::
   :maxdepth: 1

   plugin-crossref
   plugin-arxiv
   plugin-pdf
