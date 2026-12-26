The command line reads one configuration file
=============================================

The library itself needs no settings file: a caller hands the façade a directory and the
options of one run. The command line still needs a place for a default library directory
and for the few choices that are not per-command flags. Building a core ``Settings`` value,
a ``ConfigLoader`` port and a ``pyrefman.configs`` plugin group now would add a contract
with no consumer, and would let each frontend and plugin invent its own way of finding a
file. The first step is therefore the CLI's own configuration.

**Decision: the CLI reads one optional TOML file, flat and read-only.** The default is
``$XDG_CONFIG_HOME/pyrefman/config.toml`` when ``XDG_CONFIG_HOME`` is set and non-empty,
otherwise ``~/.config/pyrefman/config.toml``, and it is read only when it exists.
``--config PATH`` beats ``PYREFMAN_CONFIG``, which beats that default; ``--no-config``
ignores all of them. An empty ``--config ""`` and combining ``--no-config`` with
``--config`` are usage errors (exit 2); an empty ``PYREFMAN_CONFIG`` is treated as unset.
The only top-level keys are ``library`` (a non-empty string) and ``unique_keys`` (a
boolean). Missing keys keep the existing behaviour: there is no default library, and
``unique_keys`` is ``true``. Unknown keys, wrong types, and an unreadable or malformed file
named explicitly or found at the default path exit 2 with ``usage``; a missing default
file is not an error. A configured ``library`` follows the rules of ``--library`` (``~``
is expanded, a relative path is resolved against the current directory, the path must
already be a directory, and nothing is created) and loses to ``--library`` and
``PYREFMAN_LIBRARY``. An explicitly empty ``--library`` value is a ``library`` error
(exit 3) instead of falling back to the configured library; a missing or empty
``PYREFMAN_LIBRARY`` is treated as unset. The file is read for every command that needs a
library, even when the flag or environment supplies it, so ``unique_keys`` does not
depend on how the path arrived; ``--version`` and ``--help`` do not read it. Nothing
writes the file; there are no includes, profiles, library-local files, live reload, or
secrets in it.

*Considered options.* A core ``Settings`` value with a ``ConfigLoader`` port and a
``pyrefman.configs`` group would let plugins contribute settings and give TUI and GUI the
same loader, but no plugin reads an option today, and the registry already addresses a
discovered plugin by its entry-point name while ``register()`` uses ``plugin.name``; fixing
that contract before a consumer exists would freeze a guess. YAML would match the record
format and reuse the existing PyYAML dependency, but TOML's parser rejects duplicate keys
and has no implicit ``yes`` or date types, which is safer for a two-key file. Loading a
file from the current directory or the library, as Papis and JabRef do, or writing one
implicitly, makes a command's behaviour depend on files the user did not name; the XDG
default is the one implicit path kept, and it can be disabled with ``--no-config``.

*Consequences.* Configuration stays a CLI concern and the core gains no public API. When a
second frontend or a plugin option needs the same file, the schema and precedence move to a
shared value and loader; the TOML shape and the one-file rule can survive that move. The
CLI README and its tests own the contract, and making the configuration writable or shared
needs a new decision.
