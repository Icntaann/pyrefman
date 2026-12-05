"""Finding plugins that were installed as their own distributions."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

#: Entry-point groups a plugin can claim. One group per kind, because each plugin
#: kind has its own contract and its own failures.
GROUPS = {
    "importers": "pyrefman.importers",
    "resolvers": "pyrefman.resolvers",
    "renderers": "pyrefman.renderers",
}


@dataclass
class Registry:
    """What the library can actually do, assembled at startup."""

    importers: dict[str, Any] = field(default_factory=dict)
    resolvers: dict[str, Any] = field(default_factory=dict)
    renderers: dict[str, Any] = field(default_factory=dict)
    #: Plugins that could not be loaded. Startup continues; the user is told.
    warnings: list[str] = field(default_factory=list)

    # --- explicit registration (tests, and a caller who wants no discovery) ----
    def register_importer(self, importer: Any) -> None:
        self.importers[importer.name] = importer

    def register_resolver(self, resolver: Any) -> None:
        self.resolvers[resolver.name] = resolver

    def register_renderer(self, renderer: Any) -> None:
        self.renderers[renderer.name] = renderer

    # --- discovery ------------------------------------------------------------
    def discover(self, loader: Callable[[str], Any] | None = None) -> Registry:
        """Add every plugin the installed distributions advertise.

        ``loader`` is injectable so a test can supply entry points without installing
        anything. A plugin that raises while loading is recorded and skipped: one
        broken package must not keep the library from starting.
        """
        from importlib.metadata import entry_points

        load = loader or (lambda group: entry_points(group=group))
        for attribute, group in GROUPS.items():
            target: dict[str, Any] = getattr(self, attribute)
            for entry in load(group):
                try:
                    instance = entry.load()()
                except Exception as error:  # noqa: BLE001 - a plugin must not break startup
                    self.warnings.append(f"{group}:{entry.name} failed to load ({error})")
                    continue
                target[entry.name] = instance
        return self
