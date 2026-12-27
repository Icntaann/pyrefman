"""The commit-contract guard refuses a code change without its contract document."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_commit_contract.py"
API = "src/pyrefman/api.py"
CLI = "frontends/pyrefman-cli/src/pyrefman_cli/cli.py"
CLI_README = "frontends/pyrefman-cli/README.md"
SPEC = "docs/specs/sample.rst"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _write(repo: Path, path: str, text: str) -> None:
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    _git(repo, "add", path)


def _commit(repo: Path, message: str) -> None:
    _git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "commit",
        "-m",
        message,
    )


def _repository(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _write(
        repo,
        API,
        "class ReferenceManager:\n"
        "    def organize(self, dry_run: bool = False) -> list[str]:\n"
        "        return []\n",
    )
    _write(
        repo,
        CLI,
        "def _build_parser():\n"
        "    parser = object()\n"
        '    parser.add_argument("--json")\n'
        "    return parser\n",
    )
    _write(repo, CLI_README, "# CLI\n")
    _write(repo, SPEC, "spec\n")
    _commit(repo, "base")
    return repo


def _run_guard(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=repo,
        check=False,
        capture_output=True,
        text=True,
    )


def test_api_signature_change_requires_a_staged_spec(tmp_path: Path) -> None:
    repo = _repository(tmp_path)
    _write(
        repo,
        API,
        "class ReferenceManager:\n"
        "    def organize(self, dry_run: bool = False, *, key: str | None = None) "
        "-> list[str]:\n"
        "        return []\n",
    )

    missing = _run_guard(repo)

    assert missing.returncode == 1
    assert "ReferenceManager.organize" in missing.stderr
    assert "docs/specs/" in missing.stderr
    _write(repo, SPEC, "spec updated\n")
    assert _run_guard(repo).returncode == 0


def test_api_body_change_does_not_require_a_staged_spec(tmp_path: Path) -> None:
    repo = _repository(tmp_path)
    _write(
        repo,
        API,
        "class ReferenceManager:\n"
        "    def organize(self, dry_run: bool = False) -> list[str]:\n"
        '        return ["changed"]\n',
    )

    result = _run_guard(repo)

    assert result.returncode == 0
    assert result.stderr == ""


def test_cli_option_change_requires_a_staged_readme(tmp_path: Path) -> None:
    repo = _repository(tmp_path)
    _write(
        repo,
        CLI,
        "def _build_parser():\n"
        "    parser = object()\n"
        '    parser.add_argument("--json")\n'
        '    parser.add_argument("--verbose")\n'
        "    return parser\n",
    )

    missing = _run_guard(repo)

    assert missing.returncode == 1
    assert "added --verbose" in missing.stderr
    assert "frontends/pyrefman-cli/README.md" in missing.stderr
    _write(repo, CLI_README, "# CLI\n\n--verbose\n")
    assert _run_guard(repo).returncode == 0


def test_cli_subcommand_change_requires_a_staged_readme(tmp_path: Path) -> None:
    repo = _repository(tmp_path)
    _write(
        repo,
        CLI,
        "def _build_parser():\n"
        "    parser = object()\n"
        '    parser.add_argument("--json")\n'
        "    parser.subparsers.add_parser('export')\n"
        "    return parser\n",
    )

    missing = _run_guard(repo)

    assert missing.returncode == 1
    assert "added export" in missing.stderr
    _write(repo, CLI_README, "# CLI\n\n## export\n")
    assert _run_guard(repo).returncode == 0
