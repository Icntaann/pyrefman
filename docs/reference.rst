.. _pyrefman-api:

API reference
=============

The public surface is small on purpose. ``pyrefman`` exports the façade and the record
types; everything else --- importers, sources, resolvers, layouts, repositories --- arrives
through a plugin, and a plugin depends on a port, never on an adapter. Which formats your
installation can read is decided by what is installed, not by the import.

.. toctree::
   :caption: API reference
   :hidden:

   pyrefman <api>
   Plugins <plugins>

What lives where
----------------

+--------------------------------+-------------------+----------------------------------------------------------+
| Area                           | Page              | What it answers                                          |
+================================+===================+==========================================================+
| Façade and record types        | :doc:`api`        | The calls you make: add, find, attach, organize, import. |
+--------------------------------+-------------------+----------------------------------------------------------+
| Ports                          | :doc:`api`        | The protocols a plugin implements.                       |
+--------------------------------+-------------------+----------------------------------------------------------+
| Selection and identifiers      | :doc:`api`        | Which importer reads a file, and what an identifier is.  |
+--------------------------------+-------------------+----------------------------------------------------------+
| Reports and adapters           | :doc:`api`        | What a call decided, and the built-in store and layout.  |
+--------------------------------+-------------------+----------------------------------------------------------+
| Plugins                        | :doc:`plugins`    | The formats that ship, grouped by the port they fill.    |
+--------------------------------+-------------------+----------------------------------------------------------+

Each object gets its own page, generated from its docstring: the signature and parameters
at the top, then what it returns and what it raises, then the notes a reader needs to use it
correctly. Where an implementation belongs to a port --- an importer, a resolver, a layout
--- the page lives under the port it implements, so reading the contract and reading one
implementation are the same trip.

Design conventions behind the API are in :doc:`adr/index`; the vocabulary it uses is in
:doc:`glossary`.
