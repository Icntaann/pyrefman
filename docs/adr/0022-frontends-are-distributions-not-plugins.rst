Frontends are distributions, not plugins
========================================

A command line, a terminal UI and a GUI all present a Library to a person. They could have
been written as plugins, but they implement no port, the core never discovers or calls them,
and each is an application of its own that only needs the façade. Keeping them among the
plugins in one tree would blur that: a reader would expect an entry point and a contract.

**Decision: a frontend is its own distribution built only on the library.** The frontends
live together under ``frontends/``, beside the core and the plugins. A frontend depends on
``pyrefman`` and never on another frontend or on a plugin distribution. Plugins stay at the
edge the core discovers; frontends sit on top of the façade and are started by a person.

*Considered options.* A plugin with entry points would let the core list frontends, but the
core has no use for them and would need a group no port backs. One repository per frontend
would match the spec's original "own project", but would spread one release and one test
runner over several repositories without a boundary to justify it. Shared frontend helpers
were left out until a second frontend proves the duplication.

*Consequences.* The spec's out-of-scope list keeps the user interface out of the core, but
a frontend is now a distribution inside this repository. Each frontend keeps its own
version, README, tests and changelog section, and is installed on its own; plugins remain
optional and are discovered at runtime.
