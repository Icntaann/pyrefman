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

Ports
-----

The protocols a plugin implements. A plugin depends on these, never on an adapter.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.ports.Importer
   pyrefman.ports.Resolver
   pyrefman.ports.Layout
   pyrefman.ports.AttachmentLayout
   pyrefman.ports.Repository
   pyrefman.ports.Organizer

Reports
-------

What every call returns instead of raising: the shape of an import, a merge, a reconcile, a
conformance check, an organize run.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.core.importing.ImportReport
   pyrefman.core.importing.ImportedEntry
   pyrefman.core.merge.MergeReport
   pyrefman.core.reconcile.ReconcileReport
   pyrefman.core.reconcile.Finding
   pyrefman.core.conformance.ConformanceReport
   pyrefman.core.conformance.Misplaced
   pyrefman.core.organize.OrganizeReport
   pyrefman.core.patterns.PatternError

Adapters
--------

The built-in implementations: a library on the filesystem, one in SQLite, and the layout that
names records.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.adapters.DefaultLayout
   pyrefman.adapters.DirectoryRepository
   pyrefman.adapters.sqlite.SqliteRepository

Plugins
-------

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman.plugins.Registry

Bundled plugins
---------------

The three plugins that ship from this repository, each as its own distribution. A resolver
answers a scheme; an importer answers a file extension. Installing one is all it takes for
:class:`ReferenceManager <pyrefman.ReferenceManager>` to use it — see :doc:`plugins` for
installation and for what each package writes about itself.

.. autosummary::
   :toctree: generated
   :nosignatures:

   pyrefman_crossref.CrossrefResolver
   pyrefman_arxiv.ArxivResolver
   pyrefman_pdf.PdfImporter
