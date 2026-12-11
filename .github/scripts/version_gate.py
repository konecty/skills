#!/usr/bin/env python3
"""Version gate and release helper for the konecty-crm plugin (stdlib only).

Why: Claude Code only refreshes an installed plugin when its version changes, so a
change to what the plugin ships, merged without a bump, never reaches anyone who
already installed it.

Subcommands
-----------
check --base REF   Fail when the version sources disagree with each other, when a
                   distributed path changed against REF without a version bump, when
                   the version goes down, or when the bumped version's tag exists.
version            Print the (consistent) version of the working tree.
notes VERSION      Print the changelog entry path for VERSION (empty if none).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN_NAME = "konecty-crm"

# What the plugin (and the uvx installer) hands to users. A change under any of
# these needs a version bump to reach installed clients.
DISTRIBUTED = ("skills/", ".claude-plugin/", "installer/src/")

PLUGIN_JSON = ".claude-plugin/plugin.json"
MARKETPLACE_JSON = ".claude-plugin/marketplace.json"
PYPROJECT = "pyproject.toml"
INSTALLER_INIT = "installer/src/konecty_skills/__init__.py"

SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


class GateError(Exception):
    pass


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def read_at(ref: str | None, path: str) -> str:
    """File content in the working tree (ref=None) or at a git ref."""
    if ref is None:
        return (ROOT / path).read_text(encoding="utf-8")
    return _git("show", f"{ref}:{path}")


def version_sources(read) -> dict[str, str]:
    """Every place that states the release version -> its value."""
    plugin = json.loads(read(PLUGIN_JSON))
    market = json.loads(read(MARKETPLACE_JSON))
    entries = [p for p in market.get("plugins", []) if p.get("name") == PLUGIN_NAME]
    if len(entries) != 1:
        raise GateError(f"{MARKETPLACE_JSON}: expected exactly one plugin named {PLUGIN_NAME}")
    pyproject = re.search(r'(?m)^version\s*=\s*"([^"]+)"', read(PYPROJECT))
    init = re.search(r'(?m)^__version__\s*=\s*"([^"]+)"', read(INSTALLER_INIT))
    return {
        f"{PLUGIN_JSON} version": plugin.get("version"),
        f"{MARKETPLACE_JSON} metadata.version": market.get("metadata", {}).get("version"),
        f"{MARKETPLACE_JSON} plugins[{PLUGIN_NAME}].version": entries[0].get("version"),
        f"{PYPROJECT} project.version": pyproject.group(1) if pyproject else None,
        f"{INSTALLER_INIT} __version__": init.group(1) if init else None,
    }


def consistent_version(sources: dict[str, str]) -> str:
    values = set(sources.values())
    if len(values) != 1 or None in values:
        lines = "\n".join(f"  {where}: {value}" for where, value in sources.items())
        raise GateError(f"version sources disagree:\n{lines}")
    version = values.pop()
    if not SEMVER.match(version):
        raise GateError(f"version {version!r} is not X.Y.Z")
    return version


def semver(version: str) -> tuple[int, int, int]:
    match = SEMVER.match(version)
    if match is None:
        raise GateError(f"version {version!r} is not X.Y.Z")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def distributed_changes(paths: list[str]) -> list[str]:
    return [p for p in paths if p.startswith(DISTRIBUTED)]


def evaluate(base_version: str, head_version: str, changed: list[str], tag_exists: bool) -> list[str]:
    """Pure decision: list of failures (empty = pass)."""
    failures = []
    shipped = distributed_changes(changed)
    if semver(head_version) < semver(base_version):
        failures.append(f"version goes down: {base_version} -> {head_version}")
    elif shipped and semver(head_version) == semver(base_version):
        listed = "\n".join(f"  {p}" for p in shipped[:20])
        more = f"\n  ... and {len(shipped) - 20} more" if len(shipped) > 20 else ""
        failures.append(
            f"distributed files changed but the version is still {head_version}; "
            f"bump it in every version source (installed plugins never see this otherwise):\n{listed}{more}"
        )
    if head_version != base_version and tag_exists:
        failures.append(f"tag v{head_version} already exists; pick the next version")
    return failures


def changelog_entry(version: str) -> Path | None:
    pattern = re.compile(rf"_release-{re.escape(version)}(?:-.*)?\.md$")
    matches = sorted(p for p in (ROOT / "docs" / "changelog").glob("*.md") if pattern.search(p.name))
    return matches[-1] if matches else None


def _summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")


def cmd_check(base: str) -> int:
    head_version = consistent_version(version_sources(lambda p: read_at(None, p)))
    base_version = consistent_version(version_sources(lambda p: read_at(base, p)))
    changed = [line for line in _git("diff", "--name-only", f"{base}...HEAD").splitlines() if line]
    tag_exists = bool(_git("tag", "--list", f"v{head_version}").strip())
    failures = evaluate(base_version, head_version, changed, tag_exists)
    shipped = distributed_changes(changed)
    report = (
        f"### Version gate\n\n- base: `{base_version}` -> head: `{head_version}`\n"
        f"- distributed files changed: {len(shipped)}\n"
        f"- verdict: {'FAIL' if failures else 'PASS'}\n"
    )
    for failure in failures:
        report += f"\n```\n{failure}\n```\n"
    _summary(report)
    print(report)
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check")
    check.add_argument("--base", required=True)
    sub.add_parser("version")
    notes = sub.add_parser("notes")
    notes.add_argument("version")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "check":
            return cmd_check(args.base)
        if args.cmd == "version":
            print(consistent_version(version_sources(lambda p: read_at(None, p))))
            return 0
        entry = changelog_entry(args.version)
        print(entry.relative_to(ROOT) if entry else "")
        return 0
    except GateError as exc:
        print(f"::error::{exc}".replace("\n", "%0A"))
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
