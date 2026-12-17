---
name: check
description: Verify the current changes build, pass linting, and pass applicable tests. Use when asked to check, validate, or verify changes before committing or opening a PR.
---

# Check

## Trigger

The user wants to know whether the current changes build, pass linting, and pass their applicable tests.

## Workflow

1. Identify the changes from the branch: find the default branch (e.g. `git symbolic-ref refs/remotes/origin/HEAD`), then use `git diff -U0 $(git merge-base HEAD <default>)` to get the changed files and line ranges, including staged and unstaged edits. Ignore untracked files.
2. Find the build, lint, and test commands. Read `AGENTS.md` first, then discover from project files:
   - `CMakeLists.txt`/`CMakePresets.json`, `Makefile`/`justfile`, `meson.build`, `pyproject.toml`, `tox.ini`/`noxfile.py`, `pytest.ini`, `.pre-commit-config.yaml`, CI config, README.
   - C++: reuse an existing build directory or preset (`cmake --preset`, `cmake --build <dir>`) instead of creating a new one. Lint with the configured tools, such as `clang-tidy` (using `compile_commands.json`), `clang-format --dry-run --Werror`, or `cppcheck`.
   - Python: use the project's environment and runner (`uv run`, `poetry run`, `hatch run`, or the active venv). Lint and type check with the configured tools, such as `ruff check`, `ruff format --check`, `mypy`, or `pyright`. A "build" may be an import or compile check, or a package build if the project defines one. Test with `pytest`.
   - C++: test with `ctest` (use `-R` or `--tests-regex` to select tests).
   - If `pre-commit` is configured, running it on the changed files is a good lint pass.
   - If no commands can be found, ask the user once and offer to record them in `AGENTS.md`.
3. If the build is expected to be slow (e.g. a full C++ build), say so and ask before starting.
4. Run lint before the build, because it is quick. If lint needs build artifacts (e.g. `compile_commands.json`), run it after the build instead, and say so. In interactive mode, run the build even if lint failed. In non-interactive mode, a lint failure or a blocked lint stops the run (see below). Run type checks too if they are separate from the build.
5. Lint the diff only. Prefer native diff modes: `git clang-format <merge-base>`, `clang-tidy-diff.py`. For other tools (`ruff`, `mypy`, `pyright`, `cppcheck`), run on the changed files and keep only findings whose file and line fall in the changed ranges. Decide pass/fail from the filtered findings, not the tool's exit code. For type checkers, also note how many findings were hidden outside the diff. A changed header does not trigger linting of the files that include it; the build covers that.
6. Run the applicable tests, meaning tests that cover the changed files: changed test files, tests that import or include a changed module, and tests mapped to changed sources by naming convention or `ctest` target. Skip tests if the build is blocked or failed. Run the full suite only if the user asks or the applicable set cannot be determined, and say so first if it is likely slow. Report skipped tests and why.
7. Report failures with file, line, and message, plus the rule ID for lint findings. Group repeated errors.
8. If a check cannot run because of the environment (missing compiler, linter, or formatter, inactive venv, unconfigured build directory), report it as blocked, separate from a failure, and ask the user what to do. Never skip a check because a tool is missing. When a project states a minimum tool version (e.g. "clang-format 23 or newer", or a `clang-format-23` hint), any newer installed version satisfies it. Use it, and name the version in the report. A check is blocked only when no compatible version is installed. Skipped means the check does not apply to the change, such as no compiled code or no tests that cover it.

## Non-interactive mode

Use this mode when running as a subagent or unattended (for example, in the factory). It overrides every "ask the user" step above:

- Never ask the user.
- Run slow builds without asking first.
- If the applicable tests cannot be determined, run the full suite and say so in the report.
- If a check cannot run because of the environment, including a missing tool, or no commands can be found, report it as `BLOCKED` instead of asking.
- If lint fails or is `BLOCKED`, stop. Do not start the build or tests. Report them as `SKIPPED` with the reason "lint failed" or "lint blocked". Do not substitute a different lint tool for one that cannot run, other than a newer version of the same tool.
- Lint always runs first, alone. Write its result before starting any build, test, or Windows build; nothing starts while lint is running. Only when lint passes do the build and then the tests run, in that order.
- Always report build, lint, and tests on separate lines. Give a reason for every `SKIPPED`.
- Start the report with a one-line summary such as `FAIL: lint, 3 findings in src/foo.cpp`. Then give one result line each for build, lint, and tests (`PASS`, `FAIL`, `BLOCKED`, or `SKIPPED` with a reason), lint findings as file:line, rule ID, and message, and a final verdict of `PASS`, `FAIL`, or `BLOCKED`.
- Variants such as an ASan build, a Windows build, or extra tests the caller asked for count as build or tests, and the worst result wins. A part is finished only when all its variants are in. A missing part or a skip without a reason is `FAIL`.
- If the caller names Windows targets, load `windows-build` and run each target after lint passes, at the same time as the Linux build and tests. A Linux failure does not stop it. Pass the applicable tests as the filter (`all` if they cannot be determined; none if no tests apply). Fold each result into build or tests, and quote the error lines from its log. If the caller says the change is Windows-only, mark the Linux build and tests `SKIPPED` with the caller's reason; lint still runs.

## Guardrails

- Report only. Do not fix anything, including with formatters or `--fix`.
- Do not run the full test suite unless asked or the applicable tests cannot be determined.
- Do not change lint config, disable rules, or add ignore comments.
- Do not install dependencies, modify lockfiles, or repair the environment.
- Do not invent commands when none can be found.

## Output

- Commands run
- Build result (pass/fail/blocked)
- Lint result (pass/fail/blocked/skipped)
- Test result (pass/fail/blocked/skipped), with the tests selected
- Failures, grouped, with locations (and rule IDs for lint)
