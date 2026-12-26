"""Read the CLI's optional TOML configuration file."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .errors import CliError

#: The top-level keys this version of the CLI accepts in its configuration file.
KNOWN_KEYS: frozenset[str] = frozenset({"library", "unique_keys"})


@dataclass(frozen=True)
class CliConfig:
    """The values read from the CLI configuration file.

    Attributes
    ----------
    library : str or None
        The configured default library path, or ``None`` when the key is absent.
    unique_keys : bool
        Whether to rename colliding citation keys; ``True`` when the key is absent.
    """

    library: str | None = None
    unique_keys: bool = True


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


def _explicit_path(value: str) -> Path:
    """Expand ``~`` and resolve a relative path against the current directory."""
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def load_config(*, path_option: str | None = None, no_config: bool = False) -> CliConfig:
    """Load the selected configuration file when it exists.

    Parameters
    ----------
    path_option : str or None, optional
        The ``--config`` value, or ``None`` when the option is absent.
    no_config : bool, optional
        Whether ``--no-config`` was given; ignores the environment and default file.

    Returns
    -------
    CliConfig
        The parsed values, carrying defaults when the file is missing.

    Raises
    ------
    CliError
        With code ``usage`` when an explicit path is empty or cannot be read or
        parsed, or when the existing file holds an unknown key, a wrong type or an
        empty ``library``.
    """
    if no_config and path_option is not None:
        raise CliError("usage", "--no-config and --config cannot be combined")
    if no_config:
        return CliConfig()
    if path_option is not None:
        if path_option == "":
            raise CliError("usage", "--config requires a non-empty PATH")
        path = _explicit_path(path_option)
        required = True
    else:
        environment = os.environ.get("PYREFMAN_CONFIG")
        if environment:
            path = _explicit_path(environment)
            required = True
        else:
            path = default_config_path()
            required = False
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except FileNotFoundError as error:
        if required:
            raise CliError(
                "usage", f"cannot read configuration file {path}: file does not exist"
            ) from error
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
    unique_keys = data.get("unique_keys")
    if unique_keys is not None and not isinstance(unique_keys, bool):
        raise CliError(
            "usage",
            f"invalid configuration file {path}: key 'unique_keys' must be a boolean",
        )
    return CliConfig(
        library=library,
        unique_keys=True if unique_keys is None else unique_keys,
    )
