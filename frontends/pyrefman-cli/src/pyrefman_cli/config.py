"""Read the CLI's optional TOML configuration file."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .errors import CliError

#: The top-level keys this version of the CLI accepts in its configuration file.
KNOWN_KEYS: frozenset[str] = frozenset({"library"})


@dataclass(frozen=True)
class CliConfig:
    """The values read from the CLI configuration file.

    Attributes
    ----------
    library : str or None
        The configured default library path, or ``None`` when the key is absent.
    """

    library: str | None = None


def default_config_path() -> Path:
    """Return the default configuration path under the user's XDG configuration root.

    Returns
    -------
    pathlib.Path
        ``$XDG_CONFIG_HOME/pyrefman/config.toml`` when ``XDG_CONFIG_HOME`` is set and
        non-empty, otherwise ``~/.config/pyrefman/config.toml``.
    """
    configured = os.environ.get("XDG_CONFIG_HOME")
    base = Path(configured) if configured else Path.home() / ".config"
    return base / "pyrefman" / "config.toml"


def load_config() -> CliConfig:
    """Load the default configuration file when it exists.

    Returns
    -------
    CliConfig
        The parsed values, carrying defaults when the file is missing.

    Raises
    ------
    CliError
        With code ``usage`` when the existing file cannot be read or parsed, or holds
        an unknown key, a wrong type or an empty ``library``.
    """
    path = default_config_path()
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except FileNotFoundError:
        return CliConfig()
    except OSError as error:
        raise CliError("usage", f"cannot read configuration file {path}: {error}") from error
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise CliError("usage", f"cannot parse configuration file {path}: {error}") from error
    if not isinstance(data, dict):
        raise CliError("usage", f"invalid configuration file {path}: expected a top-level table")
    unknown = sorted(set(data) - KNOWN_KEYS)
    if unknown:
        raise CliError(
            "usage",
            f"invalid configuration file {path}: unknown key {unknown[0]!r}",
        )
    library = data.get("library")
    if library is not None:
        if not isinstance(library, str):
            raise CliError(
                "usage",
                f"invalid configuration file {path}: key 'library' must be a string",
            )
        if library == "":
            raise CliError(
                "usage",
                f"invalid configuration file {path}: key 'library' must not be empty",
            )
    return CliConfig(library=library)
