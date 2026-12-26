"""The installed console script starts without a library or user configuration."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from cli_support import isolated_environment
from pyrefman_cli import __version__


def test_the_installed_console_script_answers_version(tmp_path: Path) -> None:
    script = Path(sys.executable).with_name("pyrefman")
    assert script.is_file(), "the pyrefman console script is not installed; run dev-setup"

    completed = subprocess.run(
        [str(script), "--version"],
        cwd=tmp_path,
        env=isolated_environment(tmp_path),
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0
    assert __version__ in completed.stdout
    assert completed.stderr == ""
