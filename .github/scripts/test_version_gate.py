"""Unit tests for version_gate.py (stdlib unittest, offline).

Run: python3 -m unittest discover -s .github/scripts -p 'test_*.py'
"""

from __future__ import annotations

import json
import unittest

import version_gate as vg


def _sources(plugin="1.2.3", meta="1.2.3", entry="1.2.3", pyproject="1.2.3", init="1.2.3"):
    files = {
        vg.PLUGIN_JSON: json.dumps({"name": "konecty-crm", "version": plugin}),
        vg.MARKETPLACE_JSON: json.dumps(
            {"metadata": {"version": meta}, "plugins": [{"name": "konecty-crm", "version": entry}]}
        ),
        vg.PYPROJECT: f'[project]\nname = "konecty-skills"\nversion = "{pyproject}"\n',
        vg.INSTALLER_INIT: f'"""doc"""\n\n__version__ = "{init}"\n',
    }
    return vg.version_sources(files.__getitem__)


class ConsistencyTest(unittest.TestCase):
    def test_all_equal_passes(self):
        self.assertEqual(vg.consistent_version(_sources()), "1.2.3")

    def test_each_source_is_checked(self):
        for key in ("plugin", "meta", "entry", "pyproject", "init"):
            with self.subTest(source=key), self.assertRaises(vg.GateError):
                vg.consistent_version(_sources(**{key: "1.2.4"}))

    def test_non_semver_rejected(self):
        with self.assertRaises(vg.GateError):
            vg.consistent_version(_sources("1.2", "1.2", "1.2", "1.2", "1.2"))


class EvaluateTest(unittest.TestCase):
    def test_skill_change_without_bump_fails(self):
        failures = vg.evaluate("0.2.1", "0.2.1", ["skills/konecty-meta/SKILL.md"], tag_exists=False)
        self.assertEqual(len(failures), 1)
        self.assertIn("skills/konecty-meta/SKILL.md", failures[0])

    def test_each_distributed_root_needs_a_bump(self):
        for path in (".claude-plugin/plugin.json", "installer/src/konecty_skills/cli.py", "skills/x/references/a.md"):
            with self.subTest(path=path):
                self.assertTrue(vg.evaluate("1.0.0", "1.0.0", [path], tag_exists=False))

    def test_skill_change_with_bump_passes(self):
        self.assertEqual(vg.evaluate("0.2.1", "0.3.0", ["skills/a/SKILL.md"], tag_exists=False), [])

    def test_non_distributed_change_needs_no_bump(self):
        changed = [".github/workflows/ci.yml", "tests/e2e/test_admin_mcp.py", "README.md", "docs/changelog/README.md"]
        self.assertEqual(vg.evaluate("0.2.1", "0.2.1", changed, tag_exists=False), [])

    def test_downgrade_fails(self):
        self.assertTrue(vg.evaluate("0.3.0", "0.2.9", [], tag_exists=False))

    def test_semver_compares_numerically(self):
        self.assertEqual(vg.evaluate("0.9.0", "0.10.0", ["skills/a.md"], tag_exists=False), [])

    def test_bump_to_existing_tag_fails(self):
        failures = vg.evaluate("0.2.0", "0.2.1", ["skills/a.md"], tag_exists=True)
        self.assertTrue(any("already exists" in f for f in failures))


class ChangelogTest(unittest.TestCase):
    def test_finds_release_entry_with_slug(self):
        entry = vg.changelog_entry("0.2.1")
        self.assertIsNotNone(entry)
        self.assertTrue(entry.name.endswith("_release-0.2.1.md"))

    def test_does_not_match_a_longer_version(self):
        self.assertIsNone(vg.changelog_entry("0.2"))


if __name__ == "__main__":
    unittest.main()
