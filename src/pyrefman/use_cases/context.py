"""The live state one manager hands to every use case.

A use case never receives the façade. It receives this context, which is the seam the
façade owns: the ports in force, the settings that can change between calls, the index
that decides duplication and the account of the last call. A collaborator that received
the façade would make the cycle explicit in every test and invite the logic back.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..core.matching import normalise_title
from ..core.patterns import Pattern
from ..plugins import Registry
from ..ports import Importer, Layout, Repository, Searcher

if TYPE_CHECKING:
    from ..core.merge import MergeReport
    from ..core.model import Reference
    from ..core.resolution import ResolutionReport


class LibraryContext:
    """The live dependencies and bookkeeping one manager shares with its use cases.

    The façade keeps the only long-lived instance. Assigning to one of the public
    attributes changes what every collaborator sees on its next call, which is what
    lets a caller swap a layout or a repository after construction.

    Parameters
    ----------
    layout : Layout
        Where records and their files sit.
    key_pattern : Pattern
        Derives a citation key when the caller names none. A format string over raw
        fields or a callable taking the reference and the keys already taken.
    unique_keys : bool
        Whether a colliding key is renamed automatically.
    registry : Registry
        Where importers, exporters and resolvers come from.
    importers : list of Importer or None
        An explicit importer list, or ``None`` to read the registry live.
    repository : Repository
        The store in use.
    searcher : Searcher or None
        Narrows the candidates ``find`` evaluates, or ``None`` to scan every record.

    Attributes
    ----------
    layout : Layout
        The layout in force.
    key_pattern : Pattern
        The key pattern in force.
    unique_keys : bool
        Whether keys are kept unique.
    registry : Registry
        The plugin registry.
    repository : Repository
        The store in use.
    searcher : Searcher or None
        Narrows the candidates ``find`` evaluates, or ``None`` to scan every record.
    by_identifier : dict
        ``(scheme, value)`` to reference id, kept in step with the store.
    by_title : dict
        Normalised title to reference id, kept in step with the store.
    last_collision : tuple of (str, str) or None
        ``(requested, used)`` when the last ``add()`` or
        ``update(refresh_key=True)`` had to change a key.
    last_merge : MergeReport or None
        What the last fold into an existing record decided.
    last_resolution : ResolutionReport or None
        What the last identifier lookup produced, including its error.
    """

    def __init__(
        self,
        *,
        layout: Layout,
        key_pattern: Pattern,
        unique_keys: bool,
        registry: Registry,
        importers: list[Importer] | None,
        repository: Repository,
        searcher: Searcher | None = None,
    ) -> None:
        self.layout = layout
        self.key_pattern = key_pattern
        self.unique_keys = unique_keys
        self.registry = registry
        self._importers = importers
        self.repository = repository
        self.searcher = searcher
        self.by_identifier: dict[tuple[str, str], str] = {}
        self.by_title: dict[str, str] = {}
        self.last_collision: tuple[str, str] | None = None
        self.last_merge: MergeReport | None = None
        self.last_resolution: ResolutionReport | None = None

    @property
    def importers(self) -> list[Importer]:
        """The importers this library will use.

        Returns
        -------
        list of Importer
            Read live, so a plugin registered after construction still counts.
        """
        if self._importers is not None:
            return self._importers
        return list(self.registry.importers.values())

    def rebuild_lookups(self) -> None:
        """Index what decides duplication: identifiers and normalised titles.

        Returns
        -------
        None
            The index is rebuilt in place. Called after construction and whenever a
            stored identity or key moved, because a stale index makes ``add()`` create
            a duplicate.
        """
        self.by_identifier = {}
        self.by_title = {}
        for reference in self.repository.all():
            self.index(reference)

    def unindex(self, reference: Reference) -> None:
        """Forget the lookup entries a reference contributed to the duplication index.

        Parameters
        ----------
        reference : Reference
            The reference as it was before its identifiers or title changed. Only entries
            that still point at this reference are removed, so another record's entry is
            never dropped.

        Returns
        -------
        None
            The index is updated in place.
        """
        for identifier in reference.identifiers():
            if self.by_identifier.get(identifier) == reference.id:
                del self.by_identifier[identifier]
        title = normalise_title(reference.title)
        if title and self.by_title.get(title) == reference.id:
            del self.by_title[title]

    def index(self, reference: Reference) -> None:
        """Record one reference in the duplication index.

        Parameters
        ----------
        reference : Reference
            The stored reference. Its identifiers and normalised title become the keys
            a later ``add()`` asks about.
        """
        for identifier in reference.identifiers():
            self.by_identifier[identifier] = reference.id
        title = normalise_title(reference.title)
        if title:
            self.by_title[title] = reference.id
