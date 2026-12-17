---
name: windows-build
description: Build and test a WSL repo's branch on Windows through the repo's Windows clone. Use when a change needs a Windows build or Windows tests, or when asked to check something on win64 or win32.
---

# Skill: windows-build

`win-build.py` in this skill's directory builds a branch of a WSL repo on Windows. It fetches the branch into a fresh worktree of the repo's Windows clone, runs the build there, and prints one line: `PASS`, `FAIL build: ...`, `FAIL tests: ...`, or `BLOCKED: ...`.

## Config

Read `~/.windows-build/config.json`. It is keyed by repo path (the WSL `git rev-parse --show-toplevel`) and is not part of the dotfiles repo. A repo without an entry cannot build on Windows; say so and stop. Each entry has:

- `clone`: the Windows clone, e.g. `C:\\src\\abc`
- `command`: the build command, with `{platform}` replaced by `32` or `64` and `{noTests}` by `Y` or `N`
- `testCommand` (optional): used instead of `command` when tests run
- `env`: variables set for the build; `env32`: extra variables for Win32, such as a 32-bit `JAVA_HOME`
- `testFilterProp`: the ant property that takes the test filter
- `timeoutMinutes`, and `testTimeoutMinutes` (optional, used when tests run)

## Build

Commit first: the script builds the branch tip, not the working tree. Run:

```
python3 <this skill's directory>/win-build.py build <repo> <branch> win64|win32 --id <ID> [--round N] [--filter F] [--log PATH]
```

`ID` names the worktree (`<clone>-wt\ID-rN`); use the ticket key or branch name. Pass `--filter` to run tests: the tests to run, written for the repo's `testFilterProp`, or `all` for the full suite. Without it, tests are disabled. The log defaults to `/tmp/opencode/win-build/`.

Choose `win64` when the change affects code that compiles on Windows. Add `win32` only when it touches 32-bit-specific code or packaging. Targets can run one after another or in parallel with a Linux build; only one Windows build runs at a time, and the others wait. The timeout starts once a build begins.

On a failure, quote the error lines from the log. `BLOCKED` is an environment problem (no `cmd.exe`, missing clone, ivy or network failure, timeout), not a code failure. Before building, the script deletes ivy `.lck` files older than an hour from `MMODAL_IVY_CACHE`, since a killed build leaves them behind.

## Clean

The script removes the worktree on a pass and keeps it on a failure for inspection, until the next build with the same `ID`. When the work is finished, run `win-build.py clean <repo> <ID> --branch <branch>` to remove the worktrees and the fetched branch.
