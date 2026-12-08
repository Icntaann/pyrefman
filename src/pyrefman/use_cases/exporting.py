"""Writing the library out in a format a plugin provides."""

from __future__ import annotations

from pathlib import Path

from ..ports import Exporter
from .context import LibraryContext


class Exporting:
    """Handing every stored reference to the exporter registered for a format.

    The registry is read from the context on every call, so a plugin registered after
    construction still counts.

    Parameters
    ----------
    context : LibraryContext
        The live state the manager shares with its use cases.
    """

    def __init__(self, context: LibraryContext) -> None:
        self._context = context

    def export_to(self, path: str | Path, fmt: str = "bibtex") -> Path:
        """Write the library in a format a plugin provides.

        Parameters
        ----------
        path : str or pathlib.Path
            Destination file; its suffix picks the exporter.
        fmt : str, optional
            Format name when the suffix does not say it. Default ``"bibtex"``.

        Returns
        -------
        pathlib.Path
            The file written.

        Raises
        ------
        ValueError
            If no installed plugin exports that format. The message names what is
            available, because the answer is usually an install.
        """
        exporters = self._context.registry.of("exporters")
        exporter: Exporter | None = exporters.get(fmt)
        if exporter is None:
            known = ", ".join(sorted(exporters)) or "none installed"
            raise ValueError(
                f"no exporter for {fmt!r}: {known}. "
                f"Install a plugin that provides it, such as pyrefman-bibtex."
            )
        return exporter.write(self._context.repository.all(), Path(path))
