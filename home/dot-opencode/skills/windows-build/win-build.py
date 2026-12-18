#!/usr/bin/env python3
"""Build a WSL repo's branch on Windows in a fresh worktree of the Windows clone.

Usage: win-build.py build REPO BRANCH win64|win32 --id ID [--round N] [--filter F] [--log PATH]
       win-build.py clean REPO ID [--branch BRANCH]

Reads the repo's entry from ~/.windows-build/config.json. Fetches BRANCH from the
WSL repo with Windows git, builds in <clone>-wt\\ID-rN (or <clone>-wt\\ID without
--round), and logs to PATH (default /tmp/opencode/win-build/ID[-rN]-TARGET.log).
--filter enables tests, using the entry's testCommand if set, and passes the filter
as testFilterProp ("all" runs the full suite without a filter); without it, tests
are disabled. Earlier worktrees for ID are removed first. clean removes every
worktree for ID and the fetched branch.

Prints one line, "PASS", "FAIL build: ...", "FAIL tests: ...", or "BLOCKED: ...",
and exits 0, 1, or 2 respectively. Only one Windows build runs at a time; others
wait on ~/.windows-build/lock.
"""
import argparse, fcntl, json, os, re, subprocess, sys, time

HOME = os.path.expanduser("~/.windows-build")
COMPILE_ERR = re.compile(r"error (C|LNK|MSB|CS)\d+|fatal error|: error:")
TEST_ERR = re.compile(r"\[  FAILED  \]|tests? failed|Test.*FAILED", re.I)
ENV_ERR = re.compile(r"impossible to ivy retrieve|unresolved dependency|UnknownHostException|"
                     r"Connection (refused|timed out)|Cannot run program|wpkg\.exe:error")


def done(state, msg=""):
    print(f"{state}: {msg}" if msg else state)
    sys.exit({"PASS": 0, "FAIL": 1, "BLOCKED": 2}[state.split()[0]])


def git(clone, *args, check=True):
    r = subprocess.run(["git.exe", "-c", "safe.directory=*", "-C", clone, *args],
                       capture_output=True, text=True, cwd="/mnt/c")
    if check and r.returncode:
        done("BLOCKED", f"git {args[0]} failed: {(r.stderr or r.stdout).strip().splitlines()[-1:]}")
    return r.stdout


def wslpath(flag, path):
    return subprocess.run(["wslpath", flag, path], capture_output=True, text=True).stdout.strip()


def remove_worktrees(clone, id_):
    for line in git(clone, "worktree", "list", "--porcelain").splitlines():
        path = line.removeprefix("worktree ").strip()
        if line.startswith("worktree ") and re.search(rf"[\\/](\.worktrees|[^\\/]+-wt)[\\/]{re.escape(id_)}(-r\d+)?$", path):
            git(clone, "worktree", "remove", "--force", path, check=False)
    git(clone, "worktree", "prune", check=False)


def main():
    p = argparse.ArgumentParser(usage=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("repo")
    b.add_argument("branch")
    b.add_argument("target", choices=["win64", "win32"])
    b.add_argument("--id", required=True)
    b.add_argument("--round")
    b.add_argument("--filter")
    b.add_argument("--log")
    c = sub.add_parser("clean")
    c.add_argument("repo")
    c.add_argument("id")
    c.add_argument("--branch")
    a = p.parse_args()

    repo = os.path.realpath(a.repo)
    try:
        with open(os.path.join(HOME, "config.json")) as f:
            cfg = json.load(f).get(repo)
    except (OSError, ValueError) as e:
        done("BLOCKED", f"cannot read {HOME}/config.json: {e}")
    if not cfg:
        done("BLOCKED", f"no entry for {repo} in {HOME}/config.json")
    clone = cfg["clone"]

    if subprocess.run(["cmd.exe", "/c", "exit 0"], cwd="/mnt/c", capture_output=True).returncode:
        done("BLOCKED", "cannot run cmd.exe from WSL")
    if not os.path.isdir(os.path.join(wslpath("-u", clone), ".git")):
        done("BLOCKED", f"Windows clone {clone} not found")

    # clean only removes worktrees and branches, so it does not wait for a running build.
    if a.cmd == "clean":
        remove_worktrees(clone, a.id)
        if a.branch:
            git(clone, "branch", "-D", f"win-build/{a.branch}", check=False)
            git(clone, "branch", "-D", f"factory/{a.branch}", check=False)
        done("PASS")

    # One Windows build at a time; the timeout starts once the lock is held.
    lock = open(os.path.join(HOME, "lock"), "w")
    fcntl.flock(lock, fcntl.LOCK_EX)

    name = f"{a.id}-r{a.round}" if a.round else a.id
    # Outside the clone and with no dot-prefixed directory: hhc.exe (the CHM docs step) drops "\.worktrees" from paths.
    wt = f"{clone}-wt\\{name}"
    remove_worktrees(clone, a.id)
    git(clone, "fetch", "--force", wslpath("-w", repo), f"+refs/heads/{a.branch}:refs/heads/win-build/{a.branch}")
    git(clone, "worktree", "add", "--force", wt, f"win-build/{a.branch}")

    env = dict(cfg.get("env") or {})
    if a.target == "win32":
        env.update(cfg.get("env32") or {})
    cmd = (a.filter and cfg.get("testCommand") or cfg["command"]).format(platform=a.target[3:], noTests="N" if a.filter else "Y")
    if a.filter and a.filter != "all" and cfg.get("testFilterProp"):
        cmd += f' -D{cfg["testFilterProp"]}="{a.filter}"'
    script = "".join(f"set {k}={v}&& " for k, v in env.items()) + cmd

    log = a.log or f"/tmp/opencode/win-build/{name}-{a.target}.log"
    os.makedirs(os.path.dirname(os.path.abspath(log)), exist_ok=True)
    minutes = (a.filter and cfg.get("testTimeoutMinutes")) or cfg.get("timeoutMinutes") or 120
    with open(log, "w") as out:
        # A killed build leaves ivy's lock files in the shared cache, and ivy then waits on them forever.
        cache = env.get("MMODAL_IVY_CACHE")
        cache = cache and wslpath("-u", cache)
        if cache and os.path.isdir(cache):
            for root, _, files in os.walk(cache):
                for f in files:
                    path = os.path.join(root, f)
                    if f.endswith(".lck") and time.time() - os.path.getmtime(path) > 3600:
                        os.remove(path)
                        out.write(f"win-build: removed stale ivy lock {path}\n")
            out.flush()
        rc = subprocess.run(["timeout", "--kill-after=1m", f"{minutes}m", "cmd.exe", "/c", script],
                            cwd=wslpath("-u", wt), env={**os.environ, "WSLENV": ""},
                            stdout=out, stderr=subprocess.STDOUT).returncode
    text = open(log, errors="replace").read()

    if rc == 0:
        remove_worktrees(clone, a.id)
        done("PASS")
    if rc in (124, 137):
        done("BLOCKED", f"timed out after {minutes} minutes, see {log}")
    if COMPILE_ERR.search(text):
        lines = [l.strip() for l in text.splitlines() if COMPILE_ERR.search(l)]
        done("FAIL build", f"{len(lines)} errors, first: {lines[0][:200]}, see {log}")
    if a.filter and TEST_ERR.search(text):
        lines = [l.strip() for l in text.splitlines() if TEST_ERR.search(l)]
        done("FAIL tests", f"{lines[0][:200]}, see {log}")
    if ENV_ERR.search(text):
        done("BLOCKED", f"{ENV_ERR.search(text).group(0)}, see {log}")
    done("FAIL build", f"exit {rc}, see {log}")


if __name__ == "__main__":
    main()
