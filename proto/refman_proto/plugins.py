"""PROTOTYPE — plugin registry (ADR 0003, Q5, Q8).

Three protocols: Importer, Resolver, Layout. Discovered through entry points, and explicitly
registrable for the demo.
"""

from __future__ import annotations

from typing import Any, Protocol

from .model import Reference


class Importer(Protocol):
    name: str
    extensions: tuple[str, ...]

    def load(self, path: str) -> tuple[list[dict[str, Any]], list[str]]:
        """Return (raw reference data, warnings)."""


class Resolver(Protocol):
    name: str

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Return (CSL fields, error)."""


class Registry:
    def __init__(self) -> None:
        self.importers: dict[str, Importer] = {}
        self.resolvers: dict[str, Resolver] = {}
        self.warnings: list[str] = []

    # --- explicit registration (demo and tests) -----------------------------
    def register_importer(self, importer: Importer) -> None:
        self.importers[importer.name] = importer

    def register_resolver(self, resolver: Resolver) -> None:
        self.resolvers[resolver.name] = resolver

    # --- entry points (production path) -------------------------------------
    def load_entry_points(self) -> None:
        from importlib.metadata import entry_points

        for group, target in (
            ("pyrefman.importers", self.importers),
            ("pyrefman.resolvers", self.resolvers),
        ):
            for ep in entry_points(group=group):
                try:
                    instance = ep.load()()
                except Exception as exc:  # noqa: BLE001 - a plugin must not kill startup
                    self.warnings.append(f"{ep.name}: {exc}")
                    continue
                target[ep.name] = instance

    def importer_for(self, path: str) -> Importer | None:
        for imp in self.importers.values():
            if path.lower().endswith(tuple(imp.extensions)):
                return imp
        return None
