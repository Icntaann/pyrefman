"""Finding plugins that were installed as their own distributions."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

#: Entry-point groups a plugin can claim, one per contract (ADR-0003).
GROUPS = {
    "importers": "pyrefman.importers",
    "resolvers": "pyrefman.resolvers",
    "enrichers": "pyrefman.enrichers",
    "layouts": "pyrefman.layouts",
    "repositories": "pyrefman.repositories",
    "renderers": "pyrefman.renderers",
}


@dataclass
class Registry:
    """What the library can actually do, assembled at startup."""

    plugins: dict[str, dict[str, Any]] = field(
        default_factory=lambda: {kind: {} for kind in GROUPS}
    )
    #: Plugins that could not be loaded. Startup continues; the caller is told.
    warnings: list[str] = field(default_factory=list)

    # --- registration ---------------------------------------------------------
    def register(self, kind: str, plugin: Any) -> None:
        """Add a plugin of a known kind.

        Registered explicitly rather than discovered: the path a test takes when
        nothing is installed, and the path a caller takes who wants no discovery.
        """
        if kind not in GROUPS:
            raise ValueError(f"unknown plugin kind {kind!r}: try one of {', '.join(GROUPS)}")
        self.plugins[kind][plugin.name] = plugin

    def of(self, kind: str) -> dict[str, Any]:
        """The plugins of one kind, keyed by the name they answer to."""
        if kind not in GROUPS:
            raise ValueError(f"unknown plugin kind {kind!r}: try one of {', '.join(GROUPS)}")
        return self.plugins[kind]

    # --- convenience views ----------------------------------------------------
    @property
    def importers(self) -> dict[str, Any]:
        return self.plugins["importers"]

    @property
    def renderers(self) -> dict[str, Any]:
        return self.plugins["renderers"]

    # --- discovery ------------------------------------------------------------
    def discover(self, loader: Callable[[str], Any] | None = None) -> Registry:
        """Add every plugin the installed distributions advertise.

        ``loader`` is injectable so a test can supply entry points without installing
        anything. A plugin that raises while loading is recorded and skipped: one
        broken package must not keep the library from starting.
        """
        from importlib.metadata import entry_points

        load = loader or (lambda group: entry_points(group=group))
        for kind, group in GROUPS.items():
            for entry in load(group):
                try:
                    instance = entry.load()()
                except Exception as error:  # noqa: BLE001 - a plugin must not break startup
                    self.warnings.append(f"{group}:{entry.name} failed to load ({error})")
                    continue
                self.plugins[kind][entry.name] = instance
        return self
