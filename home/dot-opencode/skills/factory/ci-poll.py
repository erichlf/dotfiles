#!/usr/bin/env python3
"""Poll GitHub for a factory job's Jenkins result and write ~/.factory/jobs/KEY/ci.json.

Usage: ci-poll.py KEY [--once | --wait]
  --once  fetch a single time, write ci.json, print the state, and exit.
  --wait  poll in the foreground until final or timed out, print the state, and exit.
"""
import json, os, re, signal, subprocess, sys, time
from datetime import datetime, timezone

FACTORY = os.path.expanduser("~/.factory")
INTERVAL = 60
FINAL = {"passing", "failing", "skipped"}


def read_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_ci(job_dir, data):
    data["checkedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tmp = os.path.join(job_dir, f".ci.json.{os.getpid()}")
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, os.path.join(job_dir, "ci.json"))


def check_state(c):
    if c.get("__typename") == "StatusContext":
        return {"SUCCESS": "passing", "PENDING": "running", "EXPECTED": "running"}.get(c.get("state"), "failing")
    if c.get("status") != "COMPLETED":
        return "running"
    return "passing" if c.get("conclusion") in ("SUCCESS", "NEUTRAL", "SKIPPED") else "failing"


def fetch(pr, pattern):
    try:
        out = subprocess.run(["gh", "pr", "view", pr, "--json", "headRefOid,statusCheckRollup"],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"state": "unknown", "reason": str(e)}
    if out.returncode != 0:
        return {"state": "unknown", "reason": out.stderr.strip()[:200] or "gh failed"}
    data = json.loads(out.stdout)
    checks = [c for c in data.get("statusCheckRollup") or []
              if re.search(pattern, c.get("name") or c.get("context") or "", re.I)]
    states = [check_state(c) for c in checks]
    result = {"sha": data.get("headRefOid")}
    if not checks:
        return {**result, "state": "none"}
    state = "failing" if "failing" in states else "running" if "running" in states else "passing"
    pick = checks[states.index("failing")] if "failing" in states else checks[0]
    if state != "passing":
        # A pass on the head commit counts, even if a later rerun of the same commit failed
        url = earlier_pass(pr, data.get("headRefOid"), pattern)
        if url:
            return {**result, "state": "passing", "url": url, "reason": "passed earlier on this commit"}
    return {**result, "state": state, "url": pick.get("detailsUrl") or pick.get("targetUrl")}


def earlier_pass(pr, sha, pattern):
    m = re.match(r"https://([^/]+)/([^/]+/[^/]+)/pull/\d+", pr or "")
    if not m or not sha:
        return None
    try:
        out = subprocess.run(["gh", "api", "--hostname", m[1], "--paginate",
                              f"repos/{m[2]}/commits/{sha}/statuses"],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    for s in json.loads(out.stdout or "[]"):
        if s.get("state") == "success" and re.search(pattern, s.get("context") or "", re.I):
            return s.get("target_url")
    return None


def per_repo(value, repo, fallback):
    if isinstance(value, dict):
        return value[repo] if repo in value else value.get("default", fallback)
    return value


def deadline_for(state, minutes):
    try:
        pushed = datetime.strptime(state["pushedAt"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    except (KeyError, TypeError, ValueError):
        pushed = time.time()
    return pushed + 60 * minutes


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    key, once, wait = args[0], "--once" in args, "--wait" in args
    job_dir = os.path.join(FACTORY, "jobs", key)
    state = read_json(os.path.join(job_dir, "state.json"), {})
    pr = state.get("pr")
    if not pr:
        sys.exit(f"{key}: no PR in state.json")
    config = read_json(os.path.join(FACTORY, "config.json"), {})
    pattern = per_repo(config.get("ciContextPattern", "jenkins"), state.get("repo"), "jenkins")
    if pattern is None:
        write_ci(job_dir, {"state": "skipped"})
        if once or wait:
            print("skipped")
        return

    if once:
        result = fetch(pr, pattern)
        write_ci(job_dir, result)
        print(result["state"])
        return

    pid_file = os.path.join(job_dir, "ci-poll.pid")
    if not wait:
        try:
            os.kill(int(open(pid_file).read()), signal.SIGTERM)
        except (OSError, ValueError):
            pass
        with open(pid_file, "w") as f:
            f.write(str(os.getpid()))

    minutes = config.get("ciTimeoutMinutes", 120)
    deadline = deadline_for(state, minutes)
    if not wait:
        # A background poller starts right after a push, so never count from an older push time.
        deadline = max(deadline, time.time() + 60 * minutes)
    try:
        while True:
            result = fetch(pr, pattern)
            if result["state"] not in FINAL and time.time() >= deadline:
                result = {**result, "state": "unknown", "reason": "timed out"}
            write_ci(job_dir, result)
            if result["state"] in FINAL or result.get("reason") == "timed out":
                break
            time.sleep(INTERVAL)
    finally:
        if not wait and read_json(pid_file, None) == os.getpid():
            os.remove(pid_file)
    if wait:
        print(result["state"])


if __name__ == "__main__":
    main()
