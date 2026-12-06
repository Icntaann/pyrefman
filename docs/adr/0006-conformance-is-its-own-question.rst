Conformance is a separate question from drift
=============================================

``reconcile()`` answers “what happened while nobody looked?” — a file disappeared, was edited,
arrived from elsewhere. It answers it by comparing the cached index with the disk, and its
vocabulary is made of events: ``missing``, ``changed``, ``adopted``, ``orphaned``.

Whether a library still follows its own layout is a different question with a different
trigger: nothing happened, the rule moved. A file sits in the wrong directory, or carries a
name the current pattern would no longer produce. Answering both from one method would make
every report require the reader to work out which question produced each line, and a library
named by identity — the default — would pay for a check it cannot fail.

So ``check()`` is its own call with its own report (``misplaced``, ``unknown``), and ``organize()``
is the repair for both: it moves records and renames managed attachments to what the layout
asks for. ``check()`` changes nothing; ``organize(dry_run=True)`` shows the plan before anything
moves.

**Considered options:** a fifth bucket on ``ReconcileReport`` (one command, but two questions
behind one name); a boolean flag on ``reconcile`` (a report whose content depends on an
argument, easy to read halfway); letting ``Layout`` report its own problems (put the
filesystem in a component that has so far only computed paths).

**Consequences:** a user who runs only ``reconcile()`` will not learn about layout drift from
it, so ``reconcile()``\ ’s docstring and the spec both point at ``check()``. JabRef, Calibre and
Papis all separate the two as well — cleanup jobs, ``check_library``, ``doctor`` — which is
reassuring rather than decisive: they also have the drift, because their paths follow
fields that change.
