# CI: offline gates, version gate and automatic release

**Date:** 2026-12-11
**Type:** tooling (no skill content change; no version bump)

## Why

Claude Code refreshes an installed plugin only when its version changes. #15
(2026-10-01) changed `konecty-meta` on `main` without a bump, so it never reached
anyone who had the plugin installed. There was no CI to catch that.

## What

`.github/workflows/ci.yml`:

- **PR to `main` — checks**: `make lint`, `make installer-test`, the version-gate unit
  tests, and `claude plugin validate .` (CLI from npm `@anthropic-ai/claude-code`,
  pinned; the command is offline and needs no login).
- **PR to `main` — version gate** (`.github/scripts/version_gate.py check`):
  - the five version sources agree — `plugin.json`, `marketplace.json`
    (`metadata.version` and the `konecty-crm` entry), `pyproject.toml`,
    `installer/src/konecty_skills/__init__.py`;
  - a change under `skills/`, `.claude-plugin/` or `installer/src/` needs a version
    greater than `main`'s; the version never goes down; a bumped version whose
    tag already exists fails.
- **Push to `main` — release**: when the version has no `vX.Y.Z` tag, creates the tag
  and the GitHub release at the pushed commit, with
  `docs/changelog/*_release-X.Y.Z*.md` as the notes (plus GitHub's generated notes).
  Uses only `GITHUB_TOKEN` (`contents: write` on that job).

## How to release from now on

Bump the five version sources in the PR (plus a `*_release-X.Y.Z.md` changelog
entry); merging it publishes the tag and the release. `make publish` (marketplaces)
stays manual.
