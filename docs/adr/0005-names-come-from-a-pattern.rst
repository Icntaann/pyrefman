Names come from a pattern: a format string or a callable
========================================================

Every place the library derives a name (the citation key, the record’s directory, an
attachment’s file name) uses one Pattern concept: a format string over raw fields, or a
callable when a template cannot express the rule. One concept in three places beats three
rules that differ in ways nobody remembers.

All sites read the same raw fields: ``id``, ``given``, ``family``, ``year``, ``key`` and
``type``. Attachment patterns add ``original`` and ``ext``. The key pattern does not expose
``key``, because the name it derives cannot depend on itself. Missing values are empty; a
key that remains empty after normalization becomes ``anon``. The destination normalizes the
rendered name: a key is transliterated to lowercase ASCII, reduced to the key character set
and validated; a directory is split on ``/`` and each segment is reduced to a safe path
segment; an attachment file name is reduced the same way. Shared raw fields make
``{family}`` mean the same thing everywhere; normalization belongs to the destination, not
to the field.

The format string is the common case and reads like the thing it produces; the callable is
the escape hatch for a rule that cannot be spelled as a template. A key callable keeps the
signature ``(reference, taken)``; layout and attachment callables receive the raw fields as
keywords. A callable returns the finished name and is checked only at the boundary, not
normalized a second time.

The public setting is ``key_pattern`` with the default ``"{family}{year}"``. ``Pattern`` is
the type alias ``str | Callable[..., str]`` in ``pyrefman.core.patterns``, beside
``render()`` and ``PatternError``. Explicit citation keys remain deliberate overrides in
``add``, ``rename`` and ``update``.

**Considered options:** site-specific field values (the old model made ``{family}`` mean
``muller`` in a key and ``Müller`` in a path, rejected because one name had two meanings);
normalizing field values before rendering (the same conflict moved earlier); callables only
(uniform, but every trivial case becomes a lambda); format strings only (no escape hatch
for a real rule); a class object for ``Pattern`` (more machinery than validation at render
time needs).

**Consequences:** a format string renders with a small documented field table and is
normalized for its destination; an unknown field raises instead of rendering empty, because
a silently empty name becomes a broken path. Callables own their result. Format strings are
rendered with ``str.format_map`` over a plain dict, never ``format(**globals())``, so a
template cannot reach attributes of enclosing objects.
