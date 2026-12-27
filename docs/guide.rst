Guide
=====

A library is a directory
------------------------

.. code:: python

   from pyrefman import ReferenceManager

   manager = ReferenceManager("~/Library")

Nothing is created until the first record. A record is one file, ``refman.csl.yaml``, inside a
directory named after its identity, first author and year (``{id}_{given}_{family}_{year}``),
so the path stays readable while the identity keeps the record recognizable. Directory names
are normalized into safe path segments: ``Müller`` stays readable and spaces become
underscores.

Add a work
----------

.. code:: python

   reference = manager.add(
       {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
       type="article-journal",
   )
   print(reference.citation_key)  # smith2020: derived, unique, an alias
   print(reference.id)  # the identity, which never changes

Every field records its provenance ``origin``, ``"manual"`` for a caller unless the call
names another with ``origin="bibtex"``.

The citation key comes from the key Pattern, ``"{family}{year}"`` by default: a format
string over the raw fields ``id``, ``given``, ``family``, ``year`` and ``type`` (not
``key``), normalized to lowercase ASCII key characters, or a callable taking the reference
and the keys already taken. Configure it with ``ReferenceManager(..., key_pattern=...)``;
an explicit ``key=`` in ``add()`` or ``rename()`` stays an override.

An identifier is enough when an installed kind recognises it and a resolver claims its scheme
(the DOI value below needs `pyrefman-doi` and `pyrefman-crossref`):

.. code:: python

   manager.add(identifier="10.1038/nphys1170")  # Crossref
   manager.add(identifier="arXiv:2101.00001")  # arXiv

Two records of the same work fold into one: by identifier first, by normalised title second.

Files belong to the record
--------------------------

.. code:: python

   attachment = manager.attach(reference.citation_key, "/tmp/widgets.pdf", origin="download")
   print(attachment.path)  # <id>_Jane_Smith_2020/widgets.pdf, copied into the library
   print(attachment.managed)  # True: the library owns it now
   print(attachment.origin)  # download: what brought the file

The default attachment name is the original file name and extension (``{original}{ext}``),
normalized into one safe file name: ``my paper.pdf`` becomes ``my_paper.pdf``. An attached
file moves with its record and is removed with it. A path the library did not copy (one you
pointed at in an older version) stays ``managed=False`` and is never touched.

Import and export
-----------------

.. code:: python

   report = manager.import_from("references.bib")  # BibTeX
   report = manager.import_from("paper.pdf")  # XMP, then DocInfo
   print(report.added, report.merged, report.skipped, report.warnings)

   manager.export_to("references.bib")

A file with nothing usable inside is reported in ``skipped``, never turned into an empty record.

What happened while nobody looked?
----------------------------------

.. code:: python

   report = manager.reconcile()
   print(report.missing, report.changed, report.adopted, report.orphaned)

Nothing is repaired by guessing. ``reconcile()`` reports; the caller decides.

Does the library still follow its own layout?
---------------------------------------------

.. code:: python

   print(manager.check().misplaced)
   manager.organize(dry_run=True)  # what would move
   manager.organize()  # do it

The default layout includes the author and year, so correcting them or changing the layout
can leave a record off its path. A key rename leaves the default directory where it is;
``check()`` and ``organize()`` report and repair paths that drift. A layout or attachment
pattern is a format string over the record's raw fields, or a callable taking them as
keywords; format strings are normalized for their destination, while a callable returns the
finished name and is checked at the boundary.

Cite and discover
-----------------

.. code:: python

   print(manager.cite("smith2020"))  # Smith 2020
   print(manager.cite("smith2020", "numeric"))
   from pyrefman.plugins import Registry

   print(list(Registry().discover("resolvers")))

Plugins
-------

Everything external is a plugin, discovered through entry points:

.. list-table::
   :header-rows: 1

   * - group
     - what it does
     - shipped
   * - ``pyrefman.importers``
     - reads a file into records
     - ``pyrefman-bibtex``, ``pyrefman-csl``, ``pyrefman-pdf``
   * - ``pyrefman.sources``
     - reads a whole library: records, their files and their filing
     - ``pyrefman-zotero``
   * - ``pyrefman.exporters``
     - writes the library in a format
     - ``pyrefman-bibtex``, ``pyrefman-csl``
   * - ``pyrefman.resolvers``
     - turns an identifier into fields
     - ``pyrefman-crossref``, ``pyrefman-arxiv``
   * - ``pyrefman.identifiers``
     - says what an identifier of one scheme looks like
     - the owning packages of ADR-0012, as they register their kinds
   * - ``pyrefman.layouts``
     - decides where files live
     - built in
   * - ``pyrefman.repositories``
     - stores records
     - built in (files, SQLite)


A plugin registers a class; the library calls it and turns its failures into report lines.
