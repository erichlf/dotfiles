#!/usr/bin/env python3
"""Write token usage and cost per factory job from the OpenCode database.

usage.py

Reads every ~/.factory/jobs/KEY/state.json and writes ~/.factory/usage.json
plus jobs/KEY/usage.json, and ~/.factory/quota.json from the GitHub Copilot API. Each row is one foreman session for one stage,
with its subagent sessions rolled in. Jobs keep the `sessions` list the
foreman records ([{id, stage, at}]); root sessions that no job recorded are
matched to a job by the key in their title or a /factory command, and marked
estimated.
"""
import json
import re
import sqlite3
import subprocess
from datetime import datetime
from pathlib import Path

FACTORY = Path.home() / ".factory"
DB = Path.home() / ".local/share/opencode/opencode.db"
FIELDS = ["input", "output", "reasoning", "cacheRead", "cacheWrite", "cost"]


def ms(iso):
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000)


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    tmp.replace(path)


def model_name(raw):
    try:
        return json.loads(raw)["id"]
    except (TypeError, ValueError, KeyError):
        return None


def main():
    states = {}
    for f in (FACTORY / "jobs").glob("*/state.json"):
        try:
            s = json.loads(f.read_text())
            states[s["key"]] = s
        except (ValueError, KeyError):
            continue

    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    sessions = {}
    children = {}
    for sid, parent, directory, title, model, created, cost, ti, to, tr, cr, cw in db.execute(
            "select id, parent_id, directory, title, model, time_created, cost, tokens_input, tokens_output,"
            " tokens_reasoning, tokens_cache_read, tokens_cache_write from session_v2"):
        sessions[sid] = {"parent": parent, "directory": directory or "", "title": title or "", "created": created,
                         "model": model_name(model), "input": ti or 0, "output": to or 0, "reasoning": tr or 0,
                         "cacheRead": cr or 0, "cacheWrite": cw or 0, "cost": cost or 0}
        if parent:
            children.setdefault(parent, []).append(sid)

    def subtree(sid, row):
        s = sessions[sid]
        for f in FIELDS:
            row[f] += s[f]
        if s["model"]:
            row["models"].add(s["model"])
        for c in children.get(sid, []):
            subtree(c, row)

    def messages(sid):
        for (data,) in db.execute("select data from session_message where session_id = ? and type = 'assistant'", (sid,)):
            m = json.loads(data)
            if "cost" in m:
                yield m

    def new_row(key, sid, stage, at, estimated):
        return {"ticket": key, "session": sid, "stage": stage, "at": at, "estimated": estimated,
                "subagents": 0, "models": set(), **{f: 0 for f in FIELDS}}

    rows = []

    # Recorded sessions: each entry opens a window that runs until the next entry for the same session.
    windows = {}
    for key, s in states.items():
        for e in s.get("sessions") or []:
            if e.get("id") in sessions and e.get("at"):
                windows.setdefault(e["id"], []).append((ms(e["at"]), key, e.get("stage") or "unknown"))
    for sid, entries in windows.items():
        entries.sort()
        bounds = [(at, entries[i + 1][0] if i + 1 < len(entries) else float("inf"), key, stage)
                  for i, (at, key, stage) in enumerate(entries)]
        bounds[0] = (float("-inf"),) + bounds[0][1:]
        out = [new_row(key, sid, stage, at, False) for at, _, key, stage in
               ((max(b[0], sessions[sid]["created"]), *b[1:]) for b in bounds)]
        pick = lambda t: next(i for i, b in enumerate(bounds) if b[0] <= t < b[1])
        for m in messages(sid):
            row = out[pick(m["time"]["created"])]
            t = m.get("tokens") or {}
            cache = t.get("cache") or {}
            row["input"] += t.get("input", 0)
            row["output"] += t.get("output", 0)
            row["reasoning"] += t.get("reasoning", 0)
            row["cacheRead"] += cache.get("read", 0)
            row["cacheWrite"] += cache.get("write", 0)
            row["cost"] += m.get("cost", 0)
            if (m.get("model") or {}).get("id"):
                row["models"].add(m["model"]["id"])
        for c in children.get(sid, []):
            row = out[pick(sessions[c]["created"])]
            row["subagents"] += 1
            subtree(c, row)
        rows += [r for r in out if r["cost"] or r["output"]]

    # Estimated: root sessions no job recorded whose title or a /factory command names a job's key.
    key_re = re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, states))) if states else None
    for sid, s in sessions.items():
        if s["parent"] or sid in windows or not key_re:
            continue
        text = s["title"] + "\n" + "\n".join(
            line for (d,) in
            db.execute("select data from session_message where session_id = ? and type = 'user' order by seq", (sid,))
            for line in json.loads(d).get("text", "").splitlines() if "/factory" in line)
        found = key_re.search(text)
        if not found:
            continue
        row = new_row(found.group(0), sid, "unknown", s["created"], True)
        subtree(sid, row)
        row["subagents"] = len(children.get(sid, []))
        rows.append(row)

    for r in rows:
        r["models"] = sorted(r["models"])
        r["cost"] = round(r["cost"], 4)

    # Keep earlier rows for jobs whose state.json is gone, so cleaned jobs stay in the history.
    try:
        rows += [r for r in json.loads((FACTORY / "usage.json").read_text()) if r["ticket"] not in states]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    rows.sort(key=lambda r: r["at"])
    write_json(FACTORY / "usage.json", rows)
    for key in states:
        write_json(FACTORY / "jobs" / key / "usage.json", [r for r in rows if r["ticket"] == key])
    write_durations(states, db)


STAGE_SET = re.compile(r"""stage['"\\]*\]?\s*[=:]\s*\\*['"]([a-z-]+)""")
STAGE_NAMES = {"intake", "spec", "plan", "implement", "check", "review", "peer-review", "done"}


def guessed_stages(db, keys):
    """Estimate stage changes from foreman tool calls that write one job's state.json."""
    key_re = re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, keys)))
    events = {}
    for (data,) in db.execute("select data from session_message where type = 'assistant' and data like '%state.json%'"):
        m = json.loads(data)
        for c in m.get("content") or []:
            if c.get("type") != "tool":
                continue
            text = json.dumps(c.get("input") or (c.get("state") or {}).get("input") or {})
            found = set(key_re.findall(text))
            if len(found) != 1 or "state.json" not in text or "opencode.db" in text:
                continue
            key = found.pop()
            for stage in STAGE_SET.findall(text):
                if stage in STAGE_NAMES:
                    events.setdefault(key, []).append({"stage": stage, "at": m["time"]["created"]})
    return events


def visits_of(key, entries, estimated):
    visits = []
    for e in sorted(entries, key=lambda e: e["at"]):
        if not visits or visits[-1][0] != e["stage"]:
            visits.append((e["stage"], e["at"]))
    return [{"ticket": key, "stage": st, "start": at, "seconds": (visits[i + 1][1] - at) // 1000, "estimated": estimated}
            for i, (st, at) in enumerate(visits[:-1]) if st not in ("peer-review", "done")]


def write_durations(states, db):
    """Write finished stage visits per job; the open visit and waiting stages are left out."""
    out = []
    missing = [k for k, s in states.items() if not s.get("sessions")]
    guessed = guessed_stages(db, missing) if missing else {}
    for key, s in states.items():
        recorded = [{"stage": e["stage"], "at": ms(e["at"])} for e in s.get("sessions") or [] if e.get("at") and e.get("stage")]
        out += visits_of(key, recorded, False) if recorded else visits_of(key, guessed.get(key, []), True)
    try:
        out += [d for d in json.loads((FACTORY / "durations.json").read_text()) if d["ticket"] not in states]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    out.sort(key=lambda d: d["start"])
    write_json(FACTORY / "durations.json", out)


def write_quota():
    """Save the Copilot premium quota from the GitHub API; keep the old file if it fails."""
    try:
        out = subprocess.run(["gh", "api", "/copilot_internal/user"], capture_output=True, text=True, timeout=30)
        data = json.loads(out.stdout)
        q = data["quota_snapshots"]["premium_interactions"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return
    write_json(FACTORY / "quota.json", {
        "used": q.get("credits_used", q["entitlement"] - q["remaining"]), "entitlement": q["entitlement"],
        "unlimited": q.get("unlimited", False), "overage": q.get("overage_count", 0),
        "resetDate": data.get("quota_reset_date"), "checkedAt": q.get("timestamp_utc")})


if __name__ == "__main__":
    main()
    write_quota()
