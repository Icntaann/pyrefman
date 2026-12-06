Names come from a pattern: a format string or a callable
========================================================

Every place the library derives a name — the citation key, the record’s directory, an attachment’s file name — accepts the same two shapes: a format string (``{family}{year}``, ``{year}-{key}``, ``{key}{ext}``) or a function. One rule in three places beats three rules that differ in ways nobody remembers.

The format string is the common case and reads like the thing it produces; the callable is the escape hatch for a rule that cannot be spelled as a template. Both are resolved by the same helper, so a new pattern site cannot quietly invent a third
convention. The callable’s *signature* still differs by site — a key rule takes
``(reference, taken)``, a layout rule takes the fields as keywords — because a key must be able
to see which keys are already taken and a path has no such need.

**Considered options:** callables only (uniform, but every trivial case becomes a lambda and the common case stops being visible in a config); format strings only (no place for the year-parsing or surname-normalising that a real rule needs).

**Consequences:** a format string is rendered with a small, documented field set (``family``, ``year``, ``key``, ``original``, ``ext`` — whichever the site has); a field that does not exist raises instead of rendering empty, because a silently empty name becomes a broken path. Security note: format strings are rendered with ``str.format_map`` over a plain dict, never ``format(**globals())``, so a template cannot reach attributes of enclosing objects.
