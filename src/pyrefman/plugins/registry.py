"""Finding plugins that were installed as their own distributions."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

#: Entry-point groups a plugin can claim, one per contract (ADR-0003).
GROUPS = {
    "importers": "pyrefman.importers",
    "exporters": "pyrefman.exporters",
    "resolvers": "pyrefman.resolvers",
    "enrichers": "pyrefman.enrichers",
    "layouts": "pyrefman.layouts",
    "repositories": "pyrefman.repositories",
    "renderers": "pyrefman.renderers",
    "identifiers": "pyrefman.identifiers",
}


@dataclass
class Registry:
    """What the library can actually do, assembled at startup.

    A plugin is anything that satisfies one of the ports and advertises itself under
    the matching entry-point group. The registry is the one place that knows which
    names are taken, so the core can ask for a resolver by scheme without knowing
    which package provided it.

    Attributes
    ----------
    plugins : dict
        Kind to ``{name: instance}``, with an entry for every kind in :data:`GROUPS`
        even when it is empty. An identifier kind answers to the scheme it owns, so
        that mapping is keyed by scheme rather than by the entry point's name.
    warnings : list of str
        Plugins that could not be loaded, and identifier schemes that were already
        owned. Startup continues; the caller is told.
    """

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

        Parameters
        ----------
        kind : str
            One of the keys of :data:`GROUPS`.
        plugin : Any
            The instance. Its ``name`` is the name it will answer to, so a second
            registration under that name replaces the first. An identifier kind
            answers to its ``scheme`` instead, and a second kind for that scheme is
            refused with a warning: the first owner keeps the scheme (ADR-0012).

        Raises
        ------
        ValueError
            If the kind is not one of :data:`GROUPS`. Named in the message, because a
            typo here would otherwise register a plugin nobody could find.
        """
        if kind not in GROUPS:
            raise ValueError(f"unknown plugin kind {kind!r}: try one of {', '.join(GROUPS)}")
        name = plugin.scheme if kind == "identifiers" else plugin.name
        self._add(kind, name, plugin)

    def _add(self, kind: str, name: str, plugin: Any) -> None:
        """Store one plugin, refusing a second owner of an identifier scheme."""
        if kind == "identifiers" and name in self.plugins[kind]:
            taken = self.plugins[kind][name]
            self.warnings.append(
                f"{GROUPS[kind]}:{name} is already owned by {type(taken).__name__}; "
                f"ignored the second registration from {type(plugin).__name__}"
            )
            return
        self.plugins[kind][name] = plugin

    def of(self, kind: str) -> dict[str, Any]:
        """The plugins of one kind.

        Parameters
        ----------
        kind : str
            One of the keys of :data:`GROUPS`.

        Returns
        -------
        dict
            Name to instance. The live dict, not a copy, so a caller can inspect what
            was discovered.

        Raises
        ------
        ValueError
            If the kind is not one of :data:`GROUPS`.
        """
        if kind not in GROUPS:
            raise ValueError(f"unknown plugin kind {kind!r}: try one of {', '.join(GROUPS)}")
        return self.plugins[kind]

    # --- convenience views ----------------------------------------------------
    @property
    def importers(self) -> dict[str, Any]:
        """The importers, keyed by the name each answers to.

        Returns
        -------
        dict
            The live mapping for the ``importers`` kind.
        """
        return self.plugins["importers"]

    @property
    def identifiers(self) -> dict[str, Any]:
        """The identifier kinds, keyed by the scheme each one owns.

        Returns
        -------
        dict
            The live mapping for the ``identifiers`` kind.
        """
        return self.plugins["identifiers"]

    @property
    def renderers(self) -> dict[str, Any]:
        """The renderers, keyed by the name each answers to.

        Returns
        -------
        dict
            The live mapping for the ``renderers`` kind.
        """
        return self.plugins["renderers"]

    # --- startup health -------------------------------------------------------
    def problems(self) -> list[str]:
        """Everything about this registry that will not work as installed.

        A resolver whose schemes no installed kind owns can never be reached: nothing
        recognises the value it would look up. A kind no resolver claims recognises
        values that cannot be looked up. Both are reported here, alongside the load
        failures already in :attr:`warnings`.

        Returns
        -------
        list of str
            One message per load failure, per resolver scheme without a kind, and per
            kind without a resolver. Computed fresh on each call, so reading it twice
            reports each problem once.
        """
        problems = list(self.warnings)
        kinds = self.plugins["identifiers"]
        resolvers = self.plugins["resolvers"]
        for name, resolver in resolvers.items():
            for scheme in dict.fromkeys(resolver.schemes):
                if scheme not in kinds:
                    problems.append(
                        f"{GROUPS['resolvers']}:{name} claims scheme {scheme!r} "
                        "with no installed identifier kind"
                    )
        for scheme in kinds:
            if not any(scheme in resolver.schemes for resolver in resolvers.values()):
                problems.append(
                    f"{GROUPS['identifiers']}:{scheme} has no installed resolver; "
                    "values of that scheme cannot be looked up"
                )
        return problems

    # --- discovery ------------------------------------------------------------
    def discover(self, loader: Callable[[str], Any] | None = None) -> Registry:
        """Add every plugin the installed distributions advertise.

        Parameters
        ----------
        loader : callable, optional
            Takes an entry-point group name and returns its entries. Injectable so a
            test can supply entry points without installing anything; defaults to
            ``importlib.metadata.entry_points``.

        Returns
        -------
        Registry
            This registry, so discovery can be chained onto construction.

        Notes
        -----
        A plugin that raises while loading is recorded in :attr:`warnings` and skipped:
        one broken package must not keep the library from starting.
        """
        from importlib.metadata import entry_points

        load = loader or (lambda group: entry_points(group=group))
        for kind, group in GROUPS.items():
            for entry in load(group):
                try:
                    instance = entry.load()()
                    name = instance.scheme if kind == "identifiers" else entry.name
                except Exception as error:  # noqa: BLE001 - a plugin must not break startup
                    self.warnings.append(f"{group}:{entry.name} failed to load ({error})")
                    continue
                self._add(kind, name, instance)
        return self
