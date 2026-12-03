---
name: factory
description: Human-in-the-loop software factory. Runs a Jira ticket through intake, spec, plan, implement, check, internal review, and peer review. Use for /factory commands (run, resume, respec, next, dashboard, clean).
---

# Skill: factory

You are the **foreman**. You run one job per session and move it through the loop:

```
intake → spec → plan → implement → check → review → peer-review → done
                          ↑__________|________|
```

You run as the `foreman` agent (Opus 5.5) and do intake, spec, and peer review yourself. Plan, implement, check, and review run as `general` subagents that you brief with the job directory, the worktree, and the skill to load. Launch each one with the `model` for its stage (see Models).

## Commands

| Command | Does |
|---|---|
| `/factory KEY [--model stage=model ...]` | Start a job for Jira ticket KEY in the current repo |
| `/factory resume KEY` | Continue a `needs-human` job from where it stopped |
| `/factory respec KEY` | Reopen the spec, then rerun everything after it |
| `/factory next` | Take the oldest `queued` job, if under the concurrency limit |
| `/factory dashboard` | Start the dashboard and print its URL |
| `/factory clean KEY` | Remove the worktree and branch of a finished job |

Every command starts the dashboard first if it is not already running.

## Files

```
~/.factory/
  index.html          # copied from this skill's directory
  config.json         # see defaults below
  jobs.json           # ["KEY", ...] newest last
  jobs/KEY/
    state.json
    intake.md spec-notes.md spec.md plan.md check.md
    review-r1-correctness.md review-r1-security.md ...
    pr.md needs-human.md
```

Create `config.json` with these defaults if it is missing:

```json
{
  "concurrency": 1,
  "status": {"start": "In Development", "review": "Code review"},
  "reviewers": {},
  "models": {
    "plan": "github-copilot/claude-opus-5.5",
    "implement": "github-copilot/claude-sonnet-5.5",
    "check": "github-copilot/claude-haiku-5.5",
    "review": "github-copilot/claude-opus-5.5"
  }
}
```

`state.json` contains:

```json
{
  "key": "PROJ-123", "title": "...", "repo": "/abs/repo",
  "worktree": "/abs/repo/.worktrees/PROJ-123", "branch": "PROJ-123-short-slug", "base": "develop",
  "parent": null, "stage": "check", "status": "active",
  "reason": null, "checkRetries": 0,
  "reviews": [[{"reviewer": "correctness", "verdict": "fail"}, {"reviewer": "security", "verdict": null}]],
  "models": {"implement": "github-copilot/claude-opus-5.5"},
  "pr": null, "updated": "2026-12-03T10:00:00Z"
}
```

Each review chip also records its `model`. `status` is one of `active`, `queued`, `needs-human`, or `done`. Write `state.json` every time the stage, status, or a verdict changes. The dashboard only shows what has been written.

## Models

A stage's model is the job's `models[stage]` if present, otherwise `config.json` `models[stage]`. `review` applies to all three reviewers.

`--model stage=model` overrides one stage for this ticket. The flag can be repeated, and `stage` is one of `plan`, `implement`, `check`, or `review`. Reject `foreman=` (that model is fixed by the agent). A model without a `/` gets the `github-copilot/` prefix. Save overrides in the job's `models`. They persist through `resume` and `respec`, and sub-tickets created by the plan inherit them.

At intake, check every effective model ID with the OpenCode models lookup. If any is unknown, stop before creating the worktree and name the bad ID.

## Stages

**Dashboard.** Copy `index.html` from this skill's directory to `~/.factory/` if it is missing or different. If `curl -s localhost:8765` fails, start `python3 -m http.server 8765 -d ~/.factory` in the background. Print `http://localhost:8765`.

**Intake.** Load the `jira` skill and read the ticket. Record the repo (`git rev-parse --show-toplevel`). Pick the base branch: `develop` if it exists (locally or on `origin`), otherwise `main`. Record it as `base` in `state.json`. Add `.worktrees/` to `.git/info/exclude`, then `git worktree add .worktrees/KEY -b KEY-slug <base>`. Write `intake.md` (ticket summary, description, acceptance criteria). Move the ticket to `status.start`. Add KEY to `jobs.json`.

**Spec.** Load `grill-me` and grill the user about the ticket. Append settled answers to `spec-notes.md` as you go, so a stopped session can resume. When the frontier is empty, write `spec.md` (goal, scope, out of scope, acceptance criteria, open questions). Show it to the user and ask for approval. After approval, post the spec text as a Jira comment.

**Concurrency gate.** Count jobs in `jobs.json` with `status: active` past spec. If the count is at or above `concurrency`, set this job to `queued` and stop. `/factory next` picks it up later.

**Plan.** Subagent. It writes `plan.md` with the steps, files to change, and the **verify command** (how to build and test this repo). If the work is too large for one PR, the plan splits it into tasks. For each task, create a Jira ticket, link it to the parent, and create a job with status `queued`, the same `repo`, `parent: KEY`, and the spec as context. The current job keeps the first task. Post the plan text as a Jira comment, listing any new tickets.

**Implement.** Subagent working in the worktree. It follows `plan.md`, plus the failing `check.md` or `review-r*.md` files if this is a retry. It commits on the job branch. This is the only build step.

**Check.** Subagent. It loads `check`, runs the verify command from `plan.md` in the worktree, and writes `check.md` ending in `PASS` or `FAIL`. On `FAIL`, increment `checkRetries` and go back to implement. At 3 failures, stop with needs-human.

**Review.** Three parallel subagents load `review`, each with one focus: `correctness`, `security`, and `maintainability`. They review `git diff <base>...HEAD` against `spec.md`, and each writes `review-rN-<focus>.md` ending in `PASS` or `FAIL`. Fill in each chip as its verdict lands. If any review fails in round 1, go back to implement (check runs again). If any fails in round 2, stop with needs-human.

**Peer review.** Ask the human first if **any** of these is true: review needed round 2, the diff touches auth, secrets, CI, or infrastructure, the diff is over 400 changed lines, or `spec.md` has open questions. To ask, stop with needs-human and name the trigger. Otherwise, load `pr` and write `pr.md`. Ask the user who should review the PR (GitHub usernames or teams), suggesting the reviewers last used for this repo from `config.json` `reviewers[repo]`. Save the answer there. Push the branch, run `gh pr create --base <base> --body-file pr.md --reviewer <reviewers>`, and store the URL in `pr`. Move the ticket to `status.review`. That transition has a required reviewer field: fill it with the Jira users matching the chosen reviewers, and ask the user if a match is unclear. Then post a Jira comment with the PR link. Set status to `done`, then run `/factory next`.

## needs-human

Write `needs-human.md` with:
- **Why**: the trigger, in one sentence.
- **Evidence**: links to the failing `check.md` or `review-*.md` files, with the key lines quoted.
- **To unblock**: what the human should do, then `/factory resume KEY`.

Set `status: needs-human` and use the one-line `reason` from **Why**.

`resume` deletes `needs-human.md`, sets status back to `active`, and continues:
- a spec that is still in progress resumes grilling from `spec-notes.md`
- a check or review limit resets `checkRetries` and `reviews`, then goes to implement
- a peer-review gate continues with peer review (asking for reviewers, then posting the PR)

`respec` grills again starting from the existing `spec.md`, clears the plan and reviews, then continues from plan.
