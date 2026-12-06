Detection is a signature, not code
==================================

A library may install two importers that claim ``.xml`` — MODS and EndNote XML, say. Until
now ``import_from`` took the first importer whose ``extensions`` contained the suffix, so the
plugin that ran depended on registry order. The user had no way to say which one they meant,
and the wrong choice usually surfaced as a report full of garbled warnings rather than an
error.

**Decision: an importer declares signatures, and the library selects on them.** A signature
is a frozen value with a kind and a value. There are exactly three kinds: ``prefix`` (a
literal at the start of the decoded head), ``regex`` (a pattern matched at the start, with
``(?m)`` for line starts) and ``xml-root`` (the first element's name after byte-order mark,
XML declaration and comments, with any namespace prefix stripped; DOCTYPE is skipped as
prolog noise beside them). Matching runs on decoded text, so the same signature matches a
UTF-16 file and its UTF-8 twin.

Signatures are optional capabilities, discovered structurally exactly as attachment-capable
layouts are: ``signatures`` and ``sniff(head) -> bool`` may be present, and a ``priority``
integer may break ties, but ``Importer`` still requires only ``name``, ``extensions`` and
``load``. An importer that declares nothing keeps working exactly as before, and a unique
suffix is resolved without opening the file. The head is read once, at most 8 KiB, and only
when the suffix is contested.

**Ranking.** An XML root beats a literal prefix, a longer prefix beats a shorter one, and
both beat a regex; ties fall to ``priority`` (lower wins, the same direction as the merge
precedence table) and then to the importer's name. The order follows how much each claim says
about the bytes: an XML root names the format itself, a longer literal constrains more bytes
and so is less likely to be a coincidence, and a regex is the weakest declarative claim
because many files can be made to fit one. A plugin that wants to beat a regex therefore
states something more specific — a prefix or an XML root — while ``priority`` breaks ties
between equally specific claims. A regex is anchored at position 0 unless it carries
``(?m)``, which makes ``^`` a line start. First match wins. A second matching importer is
never silent: it becomes a note on the import report. The whole rule lives in one function,
``choose(importers, path)``, which needs no manager, repository or real plugin.

**Considered options:** a detection method on the plugin (``matches(path) -> bool``) would
run arbitrary plugin code during selection, could fail, and could not be ranked without
knowing what the answer meant; a hard-coded table of known formats in the core would make
the core learn a list of formats, which is exactly what ADR-0003 keeps out of it; an ordered
registry where the last registration wins would make the answer depend on installation order
and would still be invisible in the report.

**Consequences.** A fourth signature kind is a deliberate decision, not a small extension:
the DSL must not quietly become a parser. The encoding policy is a separate question, held
in one decoder shared by the head reader and any plugin that needs the same tolerance. An
unrecognised file is a call error naming the candidates that were tried, while anything that
goes wrong inside a chosen importer remains a report line. A plugin's malformed regex matches
nothing rather than failing the import. An empty file under a contested suffix is skipped
with a note, not treated as an unrecognised file, so a bulk import continues. Ambiguity never
resolves without a note, so a caller can always see that a second importer would also have
accepted the file.
