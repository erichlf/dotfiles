#!/usr/bin/env python3
"""Run a factory job's Windows build from WSL in a fresh worktree of the Windows clone.

Usage: win-build.py KEY ROUND win64|win32 [TEST_FILTER]
       win-build.py KEY --clean

Reads repo and branch from ~/.factory/jobs/KEY/state.json and the repo's entry in
config.json windowsBuild. Fetches the branch from the WSL repo with Windows git,
builds in <clone>\\.worktrees\\KEY-rROUND, and logs to the job dir as
windows-rROUND-TARGET.log. TEST_FILTER enables tests, using the entry's testCommand
if set, and passes the filter as testFilterProp ("all" runs the full suite without a
filter); without it, tests are disabled.

Prints one line, "PASS", "FAIL build: ...", "FAIL tests: ...", or "BLOCKED: ...",
and exits 0, 1, or 2 respectively. Only one Windows build runs at a time; others
wait on ~/.factory/win-build.lock.
"""
import fcntl, json, os, re, subprocess, sys, time

FACTORY = os.path.expanduser("~/.factory")
COMPILE_ERR = re.compile(r"error (C|LNK|MSB|CS)\d+|fatal error|: error:")
TEST_ERR = re.compile(r"\[  FAILED  \]|tests? failed|Test.*FAILED", re.I)
ENV_ERR = re.compile(r"impossible to ivy retrieve|unresolved dependency|UnknownHostException|"
                     r"Connection (refused|timed out)|Cannot run program|wpkg\.exe:error")


def done(state, msg=""):
    print(f"{state}: {msg}" if msg else state)
    sys.exit({"PASS": 0, "FAIL": 1, "BLOCKED": 2}[state.split()[0]])


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        done("BLOCKED", f"cannot read {path}: {e}")


def git(clone, *args, check=True):
    r = subprocess.run(["git.exe", "-c", "safe.directory=*", "-C", clone, *args],
                       capture_output=True, text=True, cwd="/mnt/c")
    if check and r.returncode:
        done("BLOCKED", f"git {args[0]} failed: {(r.stderr or r.stdout).strip().splitlines()[-1:]}")
    return r.stdout


def remove_worktrees(clone, key, keep=None):
    for line in git(clone, "worktree", "list", "--porcelain").splitlines():
        path = line.removeprefix("worktree ").strip()
        if line.startswith("worktree ") and re.search(rf"[\\/]\.worktrees[\\/]{re.escape(key)}-r\d+$", path) and path != keep:
            git(clone, "worktree", "remove", "--force", path, check=False)
    git(clone, "worktree", "prune", check=False)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    key = sys.argv[1]
    job_dir = os.path.join(FACTORY, "jobs", key)
    state = read_json(os.path.join(job_dir, "state.json"))
    cfg = (read_json(os.path.join(FACTORY, "config.json")).get("windowsBuild") or {}).get(state.get("repo"))
    if not cfg:
        done("BLOCKED", f"no windowsBuild entry for {state.get('repo')}")
    clone = cfg["clone"]
    branch = state.get("branch")

    if subprocess.run(["cmd.exe", "/c", "exit 0"], cwd="/mnt/c", capture_output=True).returncode:
        done("BLOCKED", "cannot run cmd.exe from WSL")
    clone_wsl = subprocess.run(["wslpath", "-u", clone], capture_output=True, text=True).stdout.strip()
    if not os.path.isdir(os.path.join(clone_wsl, ".git")):
        done("BLOCKED", f"Windows clone {clone} not found")

    # One Windows build at a time across all jobs; the timeout starts once the lock is held.
    lock = open(os.path.join(FACTORY, "win-build.lock"), "w")
    fcntl.flock(lock, fcntl.LOCK_EX)

    if sys.argv[2] == "--clean":
        remove_worktrees(clone, key)
        if branch:
            git(clone, "branch", "-D", f"factory/{branch}", check=False)
        done("PASS")

    rnd, target = sys.argv[2], sys.argv[3]
    test_filter = sys.argv[4] if len(sys.argv) > 4 else None
    if target not in ("win64", "win32"):
        sys.exit("target must be win64 or win32")
    if not branch:
        done("BLOCKED", "no branch in state.json")

    exclude = os.path.join(clone_wsl, ".git", "info", "exclude")
    if ".worktrees/" not in open(exclude).read().split():
        with open(exclude, "a") as f:
            f.write("\n.worktrees/\n")

    wt = f"{clone}\\.worktrees\\{key}-r{rnd}"
    remove_worktrees(clone, key)
    src = subprocess.run(["wslpath", "-w", state["repo"]], capture_output=True, text=True).stdout.strip()
    git(clone, "fetch", "--force", src, f"+refs/heads/{branch}:refs/heads/factory/{branch}")
    git(clone, "worktree", "add", "--force", wt, f"factory/{branch}")

    env = dict(cfg.get("env") or {})
    if target == "win32":
        env.update(cfg.get("env32") or {})
    cmd = (test_filter and cfg.get("testCommand") or cfg["command"]).format(platform=target[3:], noTests="N" if test_filter else "Y")
    if test_filter and test_filter != "all" and cfg.get("testFilterProp"):
        cmd += f' -D{cfg["testFilterProp"]}="{test_filter}"'
    script = "".join(f"set {k}={v}&& " for k, v in env.items()) + cmd

    log = os.path.join(job_dir, f"windows-r{rnd}-{target}.log")
    minutes = (test_filter and cfg.get("testTimeoutMinutes")) or cfg.get("timeoutMinutes") or 120
    with open(log, "w") as out:
        # A killed build leaves ivy's lock files in the shared cache, and ivy then waits on them forever.
        cache = env.get("MMODAL_IVY_CACHE")
        cache = cache and subprocess.run(["wslpath", "-u", cache], capture_output=True, text=True).stdout.strip()
        if cache and os.path.isdir(cache):
            for root, _, files in os.walk(cache):
                for name in files:
                    path = os.path.join(root, name)
                    if name.endswith(".lck") and time.time() - os.path.getmtime(path) > 3600:
                        os.remove(path)
                        out.write(f"win-build: removed stale ivy lock {path}\n")
            out.flush()
        rc = subprocess.run(["timeout", "--kill-after=1m", f"{minutes}m", "cmd.exe", "/c", script],
                            cwd=subprocess.run(["wslpath", "-u", wt], capture_output=True, text=True).stdout.strip(),
                            env={**os.environ, "WSLENV": ""}, stdout=out, stderr=subprocess.STDOUT).returncode
    text = open(log, errors="replace").read()

    if rc == 0:
        remove_worktrees(clone, key)
        done("PASS")
    if rc in (124, 137):
        done("BLOCKED", f"timed out after {minutes} minutes, see {log}")
    if COMPILE_ERR.search(text):
        lines = [l.strip() for l in text.splitlines() if COMPILE_ERR.search(l)]
        done("FAIL build", f"{len(lines)} errors, first: {lines[0][:200]}, see {log}")
    if test_filter and TEST_ERR.search(text):
        lines = [l.strip() for l in text.splitlines() if TEST_ERR.search(l)]
        done("FAIL tests", f"{lines[0][:200]}, see {log}")
    if ENV_ERR.search(text):
        done("BLOCKED", f"{ENV_ERR.search(text).group(0)}, see {log}")
    done("FAIL build", f"exit {rc}, see {log}")


if __name__ == "__main__":
    main()
