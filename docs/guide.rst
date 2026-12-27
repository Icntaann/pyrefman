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
an explicit ``key=`` in ``add()``, ``new_key=`` in ``update()`` or ``rename()`` stays an
override.

An identifier is enough when an installed kind recognises it and a resolver claims its scheme
(the DOI value below needs `pyrefman-doi` and `pyrefman-crossref`):

.. code:: python

   manager.add(identifier="10.1038/nphys1170")  # Crossref
   manager.add(identifier="arXiv:2101.00001")  # arXiv

Two records of the same work fold into one: by identifier first, by normalised title second.

Change a work
-------------

.. code:: python

   report = manager.update("smith2020", {"title": "On Widgets, revised"}, origin="manual")
   print(report.reference.fields["title"])  # On Widgets, revised
   print(report.moves, report.renames)  # record and managed attachment path changes
   manager.update("smith2020", {"note": None})  # remove a field and its provenance
   manager.update("smith2020", type="book")  # type belongs in its own parameter
   manager.update("smith2020", new_key="smith-widgets-2020")  # explicit key change
   manager.update("smith2020", refresh_key=True)  # derive through key_pattern

``update()`` patches only the fields it names. A changed value receives the requested
``origin`` and the current timestamp, an equal value keeps its existing provenance, and a
``None`` value removes the field and its provenance. Model-owned names such as ``id``,
``type``, ``citation-key``, ``custom``, ``aliases``, ``attachments``, ``collections`` and
``provenance`` are refused with ``ValueError``; a changed identifier or normalised title
that belongs to another reference is refused the same way and leaves the library
unchanged. A call with no actual change writes nothing and returns an empty
``UpdateReport``.

``new_key`` follows the same rules as ``rename()``: it is validated, a key or alias held
by another reference raises ``ValueError``, an alias is promoted when named, and the
previous key stays as an alias. ``refresh_key=True`` derives the key from the updated
reference through the active ``key_pattern``, excluding the reference's own key and
aliases from the taken set. A refreshed collision is suffixed like in ``add()`` and
reported as ``(requested, used)`` in ``last_collision``; with ``unique_keys=False`` the
derived key is kept after validation. ``new_key`` and ``refresh_key=True`` cannot be
combined. ``last_collision`` resets to ``None`` at the start of every update and is set
only after a successful key refresh changes the key.

The save recomputes the layout target and moves the record and managed attachments,
including an attachment name changed by the attachment pattern while the record
directory stays the same, resolving a name collision with a suffix rather than
overwriting another file. Unmanaged attachments stay where they are. The report lists the
saved reference and the actual record moves and attachment renames; a pathless store such
as SQLite returns empty lists. ``update()`` does not call ``reconcile()``, ``check()`` or
``organize()``: external edits still use ``reconcile()`` then ``organize()``.

The terminal command ``pyrefman update KEY`` exposes the same field, type and key changes:
``--title``, repeatable ``--author "Family, Given"``, ``--year YYYY``, ``--type`` (no
default), repeatable ``--field NAME=VALUE``, repeatable ``--clear-field NAME``,
``--new-key NEW``, ``--refresh-key`` and ``--origin`` (default ``manual``). ``--new-key``
sets an explicit key with the same rules as ``rename()``, and ``--refresh-key`` derives one
through the active ``key_pattern`` using the configured ``unique_keys`` collision policy;
giving both or giving no action is a usage error. Only supplied flags change anything; the
plain-text output prints the updated reference in the ``show`` format followed by the
``moved``, ``moves`` and ``renames`` sections of the report, and ``--json`` writes one
document with ``reference``, ``moves`` and ``renames``. See :doc:`cli`.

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
   manager.organize(key="smith2020")  # repair one record and its managed attachments

The default layout includes the author and year, so correcting them or changing the layout
can leave a record off its path. ``update()`` repairs the changed record and its managed
attachments through the save, while ``check()`` and ``organize()`` report and repair drift
from a layout change or an external edit. ``organize(key=...)`` takes a citation key or
alias and repairs only that record and its managed attachments, raising ``KeyError`` for an
unknown selector; without a selector it repairs the whole library. A directory library
reads its records when the manager opens, so a targeted run narrows planning and repair
rather than that initial load. A key rename leaves the
default directory where it is; a layout or attachment pattern is a format string over the
record's raw fields, or a callable taking them as keywords; format strings are normalized
for their destination, while a callable returns the finished name and is checked at the
boundary.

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
