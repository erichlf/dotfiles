# AGENTS.md

Personal dotfiles plus a manifest-driven installer. See `README.md` for the full installer docs.

## Layout

- `home/` is stowed into `$HOME` with `--dotfiles`: `home/dot-zshrc` becomes `~/.zshrc`. Keep the `dot-` prefix.
- `config/` is stowed into `~/.config`.
- `scripts/configs/<system>.yml` are flat YAML manifests (package lists and `functions:` sections, run in file order, keys may repeat). No nested YAML; `scripts/read_yaml.sh` parses them with awk.
- `scripts/utils.sh` holds core setup functions and package wrappers; `scripts/functions.sh` holds install helpers. Every function used from a manifest must return 0 on success.
- `home/dot-opencode/` is OpenCode config (agents, commands, skills). `~/.opencode` is a symlink to it, so edits there are live immediately.

## Editing rules

- Files under `~/.opencode`, `~/.zshrc`, `~/.config/nvim`, etc. are symlinks into this repo. Edit the repo path, and never replace a symlink with a regular file.
- Runtime state is not in the repo: the factory skill keeps `~/.factory/` and the free-factory skill keeps `~/.free-factory/` (config, jobs, a copied `index.html`). Update those separately when a change needs it.
- Keep scripts in bash that works on Ubuntu, Arch, WSL, and Termux. Use the `INFO` and `ERROR` helpers from `utils.sh` for output.
- When changing a skill, keep its `SKILL.md` in the existing prose style: short imperative sentences, one paragraph per stage or step.

## Verifying

- Python: `python3 -m py_compile <file>`. JSON: `python3 -m json.tool <file>`.
- Shell: `bash -n <file>`, and `shellcheck` if installed.
- The installer is tested in CI (`.github/workflows/`) by running `base_install "ubuntu"`. Do not run `install.sh` locally to test; it installs packages and changes the login shell.

## Commits

- Conventional commits with a scope: `feat(opencode): ...`, `fix(zsh): ...`, `chore(nvim): ...`. Lowercase, imperative, no trailing period.
- Use the `skills` scope for changes under `home/dot-opencode/skills/`, e.g. `fix(skills): ...`. Keep `opencode` for other OpenCode config.
- Commits are GPG-signed. If signing times out, ask the user to unlock their key; do not use `--no-gpg-sign` unless they say so.
- Only commit when asked.
