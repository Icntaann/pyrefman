The Record is CSL-JSON as YAML
==============================

``refman.csl.yaml`` follows the CSL data schema: ``id`` carries the UUID, ``citation-key`` the
BibTeX key, everything else the CSL fields. Attachments and provenance live under
``custom.refman``, because CSL explicitly reserves ``custom`` for application-specific data
(``additionalProperties: false`` applies only to the top level). The Record therefore
validates against the official schema and is still lossless.

**Considered options:** a schema of our own (free, but every third-party tool needs a
converter); CSL plus extra top-level fields (breaks validation); two files per entry (keeps
the schema pure, but must be kept in sync).

**Consequences:** CSL requires ``type``; BibTeX types map through a table, unknown types fall
back to ``article`` and produce a warning instead of aborting.
