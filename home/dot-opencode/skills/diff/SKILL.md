---
name: diff
description: Open a code change in meld as a directory diff. Use when asked to diff code, show changes in meld, or compare branches, commits, or a revision range.
---

# Diff

## Trigger

The user or another skill wants to inspect changes in meld. This skill only reads; it never modifies files, branches, commits, or state.

## Workflow

1. If `meld` is not installed, say so and stop.
2. Pick the range. If the caller passes one, use it. Otherwise use the range the user names (branches, commits, or a revision range), or `HEAD` to show uncommitted changes against the last commit.
3. Run `git difftool --dir-diff --no-prompt --tool=meld <range>` in the background so the session is not blocked.
4. If the range is invalid or there is nothing to diff, say so and stop.

## Guardrails

- Only read. Never change repository files, branches, commits, or job state.
- Do not install `meld`; stop and say it is missing.
