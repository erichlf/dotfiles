---
name: factory
description: Human-in-the-loop software factory. Runs a Jira ticket through intake, spec, plan, implement, check, internal review, and peer review. Use for /factory commands (run, resume, respec, next, dashboard, archive, diff).
---

# Skill: factory

You are the **foreman**. You run one job per session and move it through the loop:

```
intake → spec → plan → implement → check → review → peer-review → done
                          ↑__________|________|___________|
```

You run as the `foreman` agent and orchestrate: you do intake and peer review yourself. Spec, plan, implement, check, and review run as `general` subagents that you brief with the job directory, the repo, the worktree when it exists, and the skill to load. Launch each one with the `model` for its stage (see Models).

Work silently; the dashboard shows progress. Never write text alongside a tool call, and never announce stage changes, verdicts, launches or pushes. When a subagent returns, start the next stage without writing anything. Speak up only to ask a question, to say a job stopped with needs-human, or to report an error you couldn't recover from, and keep it to what the user has to act on. When a command finishes, end without a message; the dashboard shows the outcome.

Load `unslop` before writing any prose a human reads: `spec.md`, `plan.md`, `pr.md`, Jira comments, and PR replies. Brief the spec and plan subagents to do the same.

All work happens on the job branch `KEY-slug`, never on `<base>`. Every push names the destination explicitly as `git push -u origin KEY-slug:KEY-slug`; never run a bare `git push`, because the repo may push each branch to the branch it tracks. Before pushing, check that `git rev-parse --abbrev-ref KEY-slug@{upstream}` is empty or `origin/KEY-slug`; if it is anything else, stop with needs-human. If a push prints that changes must go through a pull request, or `gh pr create` reports no new commits, stop with needs-human: the push may have landed on the base branch.

## Commands

| Command | Does |
|---|---|
| `/factory KEY [REPO] [--model stage=model ...]` | Intake Jira ticket KEY in REPO (asked for if omitted), then leave the job `queued` for `/factory next`, which starts spec |
| `/factory resume KEY` | Continue a `needs-human` job from where it stopped |
| `/factory unblock [KEY]` | Re-check the blockers of a job stopped by the blocker gate and release it (see Blocker gate). Without KEY, do this for every such job |
| `/factory respec KEY` | Reopen the spec, then rerun everything after it |
| `/factory next [KEY]` | Take the `queued` job KEY, or the oldest `queued` job if no KEY is given, if under the concurrency limit (see Blocker gate). Reject a KEY whose job is not `queued` |
| `/factory rework KEY ["notes"]` | Peer review has comments: address them and update the PR |
| `/factory done KEY` | Peer review is complete: merge the PR, move the ticket on, and finish the job |
| `/factory dashboard` | Start the dashboard and print its URL |
| `/factory archive [KEY]` | Hide a finished job from the dashboard and remove its worktree and local branch if the worktree still exists (including the Windows ones, see Done step 5). Its data stays. Without KEY, do this for every job with `status: done` that is not already hidden; never ask for a KEY |
| `/factory diff KEY` | Open the job's changes in meld (see Diff) |

Every command starts the dashboard first if it is not already running. Every command that takes a KEY (`archive` without one excepted) then runs **PR sync** for that job only (see below); commands without a KEY sync nothing.

## Files

```
~/.factory/
  index.html          # copied from this skill's directory
  config.json         # see defaults below
  jobs.json           # ["KEY", ...] newest last
  jobs/KEY/
    state.json
    intake.md spec-notes.md spec.md plan.md
    check-r1.md check-r2.md ...
    windows-r1-win64.log ...   # Windows build logs from check
    review-r1-correctness.md review-r1-security.md ...
    pr.md peer-review-r1.md ... needs-human.md
    ci.json ci-poll.pid   # written by ci-poll.py during peer review
    usage.json            # written by usage.py
  usage.json quota.json   # all jobs' usage rows and the Copilot quota, written by usage.py
```

Create `config.json` with these defaults if it is missing:

```json
{
  "concurrency": 1,
  "peerReviewLimit": 3,
  "status": {
    "start": "In Development",
    "review": "Code review",
    "done": {"Story": "Resolved", "Defect": "Resolved", "Task": "Closed"}
  },
  "reviewers": {},
  "mergeMethod": {"default": "squash"},
  "ciContextPattern": {"default": "jenkins"},
  "ciTimeoutMinutes": 120,
  "blockingLinks": [
    {"name": "Blockers", "direction": "inward"},
    {"name": "Blocks", "direction": "inward"},
    {"name": "Requirement", "direction": "outward"}
  ],
  "models": {
    "spec": "github-copilot/claude-opus-5.5",
    "plan": "github-copilot/claude-sonnet-5.5",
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
  "checks": [{"build": "pass", "lint": "fail", "tests": "pass", "verdict": "fail", "notes": {"lint": "3 findings"}}],
  "reviews": [[{"reviewer": "correctness", "verdict": "fail"}, {"reviewer": "security", "verdict": null}]],
  "models": {"implement": "github-copilot/claude-opus-5.5"}, "windows": {"targets": ["win64"], "only": false},
  "pr": null, "pushedAt": null, "mergedAt": null, "mergeSha": null,
  "specSession": null, "peerRound": 0, "reviewStart": 0, "autoReworks": 0, "blockerOverrides": [],
  "sessions": [{"id": "ses_...", "stage": "check", "at": "2026-12-03T09:40:00Z"}], "updated": "2026-12-03T10:00:00Z"
}
```

`mergeMethod` and `ciContextPattern` are keyed by repo path with a `default` fallback; a plain string applies to every repo. `mergeMethod` is `squash`, `merge`, or `rebase`. A `ciContextPattern` of `null` for a repo means it has no Jenkins and the Jenkins gate is skipped. `status.done` maps Jira issue type to the target status after code review. A key `PROJECT/Type` (e.g. `ABC/Task`) beats the plain type for tickets in that project. Some workflows end in a status such as `In QA` rather than a Done one.

A repo can build on Windows if it has an entry in the `windows-build` skill's config (`~/.windows-build/config.json`).

`archive` removes the job's worktree and local branch if the worktree still exists (see Done step 5), then sets `"hidden": true` in `state.json`. The dashboard moves hidden jobs off the board into its Archive tab, where they can be searched by key, title, or repo and opened like any other card. Nothing else is deleted: the job stays in `jobs.json`, and its files and usage rows are kept. Delete the `hidden` field to show the job again.

Each review chip also records its `model`. `status` is one of `active`, `queued`, `needs-human`, `in-peer-review`, or `done`. Write `state.json` every time the stage, status, or a verdict changes. The dashboard only shows what has been written. Each stage starts by setting `stage` to its own name and writing `state.json`, before doing any work.

## Usage

Every time you set `stage`, and whenever a command (`resume`, `rework`, `done`, `archive`) starts work on a job, append `{"id": $OPENCODE_SESSION_ID, "stage": <stage>, "at": <now, UTC>}` to the job's `sessions`. Never edit or remove entries. The one exception is a missing entry found later: insert it at the time the stage really changed, mark it `"backfilled": true`, and keep the list sorted by `at`. A rework push, a needs-human stop that moves the job to another stage, and a resume all count as setting `stage`, so each gets an entry. Your usage from `at` until your next entry, in this job or any other, counts toward that stage, along with the subagents you launch in that time.

At the end of every stage, and after `archive`, run `python3 <this skill's directory>/usage.py`. It reads token counts and cost from the OpenCode database and writes `usage.json` for each job and for all jobs. It also saves the Copilot premium-credit quota (`gh api /copilot_internal/user`) to `quota.json`, which the Usage page shows as a bar. Sessions from before `sessions` was recorded are matched to a job by the key in their title or a `/factory` command, marked estimated, and given stage `unknown`. Rows for jobs whose directory is gone are kept. It also writes `durations.json`: each finished stage visit per job, measured from one `sessions` entry to the next entry with a different stage, leaving out done and the visit still in progress. Jobs with no `sessions` get estimated visits from the foreman's tool calls that set `stage` in their `state.json`, marked estimated. The dashboard shows each job's usage and time by stage in its panel, and all jobs on the Usage page with the average time per stage.

## Models

The foreman runs on the model currently selected in the session. It needs no fixed model; stage subagents use their assigned models.

A stage's model is the job's `models[stage]` if present, otherwise `config.json` `models[stage]`. `review` applies to all three reviewers.

`--model stage=model` overrides one stage for this ticket. The flag can be repeated, and `stage` is one of `spec`, `plan`, `implement`, `check`, or `review`. Reject `foreman=` (the session model is chosen before this skill runs). A model without a `/` gets the `github-copilot/` prefix. Save overrides in the job's `models`. They persist through `resume` and `respec`, and sub-tickets created by the plan inherit them.

At intake, check every effective model ID with the OpenCode models lookup. If any is unknown, stop and name the bad ID.

## Repo

`REPO` is the second positional argument of `/factory KEY`: a path, or a name. A name matches the basename of a repo already in `jobs.json` or `config.json`, or a directory of that name under the current directory or `~`. If it matches more than one repo, or none, ask. If no REPO is given, ask with the question tool, offering the current directory's repo (if any) and the repos from `jobs.json` as options. Check the answer with `git -C <path> rev-parse --show-toplevel` and record that as `repo`. From then on, run every git command for the job with `git -C <repo>` or inside the worktree, never in the session's directory.

## Stages

**Dashboard.** Copy `index.html` from this skill's directory to `~/.factory/` if it is missing or different. Copy `~/.jira/config.json` to `~/.factory/jira.json` the same way, so ticket links point at the Jira site. If `curl -s localhost:4747` fails, start `python3 -m http.server 4747 -d ~/.factory` in the background. Print `http://localhost:4747`.

**Intake.** Load the `jira` skill and read the ticket. Resolve the repo (see Repo). Pick the base branch: `develop` if it exists (locally or on `origin`), otherwise `main`. Record `base` (`develop`/`main`), `branch` (`KEY-slug`), and `worktree` (`<repo>/.worktrees/KEY`) in `state.json`. Write `intake.md` (ticket summary, description, acceptance criteria, comments). Move the ticket to `status.start`. Add KEY to `jobs.json`. Do not create the worktree yet; implement creates it.

Read every ticket comment in order. In `intake.md`, add a `## Comments` section with each comment's author, date, and full text, untruncated; link attachments rather than downloading them. Leave out the factory's own comments (spec, plan, PR link, rework) and list them on one "prior factory activity" line. A triage comment starts with `**Triage: <verdict>**`. Summarise the latest one at the top of the section.

Check the triage gate:
- Use the `jira` skill's Triage rules to decide whether the ticket needs triage and to read the latest verdict.
- If it needs triage and has no triage comment, stop with needs-human and suggest `/triage KEY`. Do not run triage yourself.
- If the latest verdict is not `ready`, stop with needs-human and name the verdict. If human comments came after that verdict, show the verdict with those comments and ask whether to proceed instead.
- The user can override either stop in session. Record the override in `intake.md`.
- If a `ready` verdict wins over a triage sprint, note in `intake.md` that the ticket is still in that sprint.
- If the triage gate stops, also list any open blockers (see Blocker gate) in `needs-human.md` for context.

After the triage gate passes, run the blocker gate.

Resolve every intake question (repo, base, gates, stale queued job) and finish intake before spec starts. Never ask intake and spec questions in the same round.

`/factory KEY` stops after intake. Set `stage` to `spec` and `status` to `queued`, and run `usage.py`. `/factory next` picks it up and starts spec. Spec itself doesn't count toward `concurrency`; the concurrency gate after spec does.

**Stale queued job.** When `next` picks a queued job, re-read the ticket before intake. If the ticket changed after the job was queued (its `updated` time is later, or it has newer description or comments), check that the job's `repo`, `base`, and any spec carried over from the parent still fit the ticket. If any does not, ask the user about that alone before starting spec. Save the answer to `state.json`, and move a stale carried-over spec aside as `spec-<parent>.md` instead of using it.

**Blocker gate.** Find open blockers with the `jira` skill's Blockers rules, passing `config.json` `blockingLinks` as the link types. A blocker counts unless its key is in `blockerOverrides`. List resolved blockers in `intake.md`. If any blocker counts, stop with needs-human and set `reason` to "blocked by KEY-1, KEY-2". The user can override in session: append the overridden keys to `blockerOverrides` and record the override in `intake.md`. A blocker added later still stops the job.

**Blocked sweep.** A job must never sit `queued` with a counting blocker. Whenever `/factory next` runs, and whenever intake leaves a job `queued`, run the gate on every `queued` job. Mark each one that has a counting blocker `needs-human` with `reason` "blocked by KEY-1, KEY-2" and a `needs-human.md` that lists each open blocker's key, summary and status, and points to `/factory unblock KEY`. Add the blockers to that job's `intake.md`.

**Unblock** (`/factory unblock [KEY]`). Only jobs whose `reason` starts with "blocked by" qualify. Re-read the ticket's links and run the blocker gate. If no blocker counts, delete `needs-human.md`, clear `reason`, and set the job back to where it stopped: `queued` if it stopped at intake (it then waits for `/factory next`), otherwise `active` as `resume` does. If a blocker still counts, leave the job as is, update `reason` and `needs-human.md` to the blockers that remain, and list them. In a session with KEY, offer to override the remaining blockers (add them to `blockerOverrides` and record it in `intake.md`) and release the job. Without KEY, never override.

The blocker gate also runs on `resume` and when `/factory next` picks a queued job. In `next`, if the job is blocked, ask the user to choose:
- **Override**: add the keys to `blockerOverrides` and start the job.
- **Skip**: leave it `queued` and try the next queued job (with a KEY, end `next` instead).
- **Park**: stop it with needs-human and try the next queued job (with a KEY, end `next` instead).
- **Stop**: end `next`.

If the user leaves without answering, park it.

**Spec.** Set `stage` to `spec` and write `state.json`. Subagent, but it cannot ask the user anything, so you relay. Brief it to load `grilling` and grill the user about the ticket from `intake.md`, using triage findings (affected code, root cause, approach) as recommended answers to confirm, not as settled facts. Instead of using the question tool, it ends each round by returning the frontier as JSON ready for the question tool (`questions` with `header`, `question`, and `options`), then stops. Ask those questions with the question tool exactly as returned, without rewording, dropping, or adding any, and send the answers back to the same subagent by its `sessionID`. Record the `sessionID` in `state.json` as `specSession`. The subagent appends settled answers to `spec-notes.md` as it goes, so a stopped session can resume. When the frontier is empty, it writes `spec.md` (goal, scope, out of scope, acceptance criteria, open questions) and returns. Show `spec.md` to the user and ask for approval. If they ask for changes, send them to the same subagent and show the new `spec.md`. After approval, post the spec text as a Jira comment.

**Concurrency gate.** Count jobs in `jobs.json` with `status: active` past spec (`in-peer-review` jobs do not count). If the count is at or above `concurrency`, set this job to `queued` and stop. `/factory next` picks it up later.

**Peer-review limit.** When the factory runs `next` by itself after a ticket is marked done, it first counts jobs with `status: in-peer-review`. If the count is at or above `config.json` `peerReviewLimit`, it starts nothing. This keeps new tickets from piling more PRs onto reviewers. The limit only stops new work: reworks, resumes and auto reworks of jobs already in progress still take a slot as usual, and `/factory next` typed by the user ignores it. A missing `peerReviewLimit` means no limit.

**Plan.** Subagent. It loads `ponytail` and plans the smallest change that meets the spec. It writes `plan.md` with the steps, files to change, and optional **verify hints**: project-specific commands for the check step to prefer (build presets, test targets, extra checks). Hints never replace or narrow what check runs. If the repo can build on Windows, the plan also writes `windows: no|win64|win32|both — <reason>`, judged from the change: `win64` when the change affects code that compiles on Windows, `win32` or `both` only when it touches 32-bit-specific code or packaging. It adds `windows-only: yes — <reason>` when the change cannot affect the other platforms. A missing line means `no`. Save the result in the job's `windows` as `targets` (`no` is `[]`, `both` is `["win64", "win32"]`) and `only`. If the work is too large for one PR, the plan splits it into tasks. The plan lists dependencies between tasks (e.g. `T3 after T1`). The current job's task must have none, or the plan is invalid. For each task, create a Jira ticket, link it to the parent, add a `Blocks` link from each task it depends on, and create a job with status `queued`, the same `repo`, `parent: KEY`, and the spec as context. The current job keeps the first task. Post the plan text as a Jira comment, listing any new tickets.

**Implement.** If the worktree does not exist, bring `<base>` up to date: `git -C <repo> fetch origin <base>`, then, if a local `<base>` exists, fast-forward it to `origin/<base>` (`git -C <repo> merge --ff-only origin/<base>` if it is checked out, otherwise `git -C <repo> fetch origin <base>:<base>`). If the fetch fails or `<base>` cannot fast-forward, stop with needs-human. Add `.worktrees/` to `.git/info/exclude`, then `git worktree add --no-track .worktrees/KEY -b KEY-slug <base>` (use `origin/<base>` if there is no local `<base>`). `--no-track` keeps the new branch from tracking the base branch. Subagent working in the worktree. It follows `plan.md`, with `spec.md` as the source of truth for the goal, scope, and acceptance criteria. If the plan and the spec disagree, the spec wins; the subagent notes the conflict in its final message. It also follows the latest `check-rN.md`, or every change request in the latest round's `review-r*.md` files and `review-notes-rN.md` if this is a retry, or the fix items in the latest `peer-review-rN.md` during rework. It loads `tdd` and `ponytail`, and works test-first: for each behavior, look for an existing test that covers it. If one exists, use it (extend it if the behavior changed) instead of writing a duplicate. Otherwise write one failing test. Run only that test to see it fail, then write the smallest change that makes it pass. Before committing, it loads `deslop` and cleans the diff. It commits on the job branch. This is the only build step. Brief it explicitly: "Run only the tests you are writing, and only to see them fail and pass. Do not run the full suite, lint, format, or the plan's verify hints. The check step does that." If a test cannot run in the worktree (for example, the code only builds on Windows), it writes the test, skips the red step, and says so in its final message. On a check retry, add: "Fix only the findings in `check-rN.md`. Do not fix lint issues outside the diff."

**Check.** Subagent. Before launching it, append `{build: null, lint: null, tests: null, verdict: null, notes: {}}` to `checks` in `state.json` so the dashboard shows the round as pending. Tell the subagent that this entry already exists and that it updates `checks[-1]` only. It must never append to `checks`. Brief it to load `check` in non-interactive mode and run it in the worktree, with the verify hints from `plan.md` as preferred commands and extra checks, and the job's Windows targets (see Windows build). It writes the report to `check-rN.md`, where N counts up across the job and is never reset. It updates `checks[-1]` as each part finishes, setting the part's result and note and leaving the other fields alone; until a part is finished, it leaves it `null` and puts partial results in `notes`. Lint runs and is recorded first: tell the subagent explicitly not to start any build, test, or Windows build (including `windows-build`, which it runs itself as part of check, never as a separate step) until lint has finished and its result is in `checks[-1]`. When done, it fills in the rest of the entry as `{build, lint, tests, verdict, notes}`, with each result in lowercase and `notes` holding a short reason per part for the dashboard tooltip. On `FAIL`, increment `checkRetries` and go back to implement. At 3 failures, stop with needs-human. On `BLOCKED` (an environment problem, or no commands found), stop with needs-human without incrementing `checkRetries`.

**Windows build** (part of check, when the job's `windows.targets` is not empty). Brief the check subagent with the targets, whether `windows.only` is set (with the plan's reason), and the `windows-build` arguments: `--id KEY --round N --log ~/.factory/jobs/KEY/windows-rN-<target>.log`, with the job's `repo` and `branch`.

**Review.** Three parallel subagents load `review`, each with one focus: `correctness`, `security`, and `maintainability`. They review `git diff <base>...HEAD` against `spec.md`, and each writes `review-rN-<focus>.md` ending in `PASS` or `FAIL`. Fill in each chip as its verdict lands, writing the verdict to `state.json` in lowercase (`pass` or `fail`); the dashboard only colours lowercase values, so normalise any uppercase verdict a reviewer writes. Round numbers keep counting up across the job (`reviews` is never cleared), but the limit counts only rounds since `reviewStart`.

A round is **clean** when no review contains a change request. A change request is any finding that asks for a change to the code, tests, comments or config, at any severity: nits and optional suggestions included. Remarks don't count: observations, notes, praise, "fine as is", "worth knowing", and risks that only a real run can confirm. A remark never makes a round unclean, even if a reviewer marked its review `FAIL` because of it. Brief each reviewer to label every finding as **Change request** or **Remark**. Every change request gets addressed. Before going back to implement, read each one against `spec.md` and `plan.md`. If it contradicts either, is out of `spec.md` scope, or the reviewers ask for conflicting things, ask the human in this session and record the answer in `review-notes-rN.md`. If the user leaves without answering, stop with needs-human. Brief implement to fix every remaining change request from the round's `review-r*.md` files, together with the answers.

If the first round of a pass is not clean, go back to implement (check runs again). If the second round is not clean, stop with needs-human and list the open change requests. After a clean round, go to peer review, or to **Rework push** if `peerRound` > 0.

**Peer review.** Ask the human first if **any** of these is true: the diff touches auth, secrets, CI, or infrastructure that `spec.md` does not put in scope (a ticket whose scope is to change CI, for example, doesn't trigger on its CI files), the diff is over 150 changed lines excluding unit test files (count with `git diff --numstat <base>...HEAD`, skipping test paths such as `test/`, `tests/`, `__tests__/`, `*_test.*`, `*.test.*`, `*.spec.*`, `*Test.java`, `*Tests.cs`), or `spec.md` has open questions. To ask, stop with needs-human and name the trigger. Otherwise, load `pr` and write `pr.md`. Ask the user who should review the PR with the question tool. Offer the reviewers last used for this repo from `config.json` `reviewers[repo]` as one option, labelled by name, e.g. "Jane Doe (jdoe123), John Smith (jsmith9) (default)"; the user can type others instead. Typed reviewers can be GitHub usernames, team slugs (`org/team`), or people's names; resolve a name to a GitHub login via Jira and GitHub and have the user confirm the match. Save the answer to `reviewers[repo]` as a list where each person is `{"login": "jdoe123", "name": "Jane Doe", "jiraAccountId": "..."}` and each team is a plain slug string. Fill `name` and `jiraAccountId` from the matching Jira user, falling back to the GitHub profile name (`gh api users/<login> --jq .name`), and ask the user if both are empty. Upgrade any legacy plain-login person entries the same way when they are used. Never refresh a stored name. Push the branch (see the push rule at the top), set `pushedAt`, run `gh pr create --base <base> --body-file pr.md --reviewer <logins and team slugs> --assignee @me`, and store the URL in `pr`. Move the ticket to `status.review`. That transition has a required reviewer field: fill it with the stored `jiraAccountId`s, matching and saving any that are missing, and ask the user if a match is unclear. Then post a Jira comment with the PR link. Start the CI poller (see CI). Set status to `in-peer-review`. The job waits until the user runs `rework` or `done`.

**Rework** (`/factory rework KEY ["notes"]`). Increment `peerRound`. Follow the Gather and Sort steps of `address-pr-comments`, judging scope against `spec.md` and `plan.md`, and write the sorted list to `peer-review-rN.md`, starting with the user's notes. Record the answers to ask-human items in the file. If the user leaves without answering, stop with needs-human. If the scope truly changed, suggest `respec`. Then take a concurrency slot (queue if none is free), set `reviewStart` to the next review round, and go to implement.

**Rework push.** No escalation gate, and do not ask for reviewers again. Follow the Push and reply step of `address-pr-comments` with the drafted replies from `peer-review-rN.md`, and set `pushedAt`. Do not comment on or change the Jira ticket. Start the CI poller again (see CI). Set status back to `in-peer-review` and clear `reason`. The job waits until the user runs `rework` or `done`.

**Auto rework** (started by done when the PR cannot merge). If `autoReworks` is already 2, stop with needs-human and set `reason` to "PR still unmergeable after 2 auto reworks". Otherwise increment `autoReworks` and `peerRound`, and write `peer-review-rN.md` with the single fix item "merge `origin/<base>` into the branch and resolve conflicts". Do not pull PR comments. Run `notify-send "factory: KEY" "PR not mergeable (<mergeStateStatus>), auto rework started"` and set `reason` to "auto rework: <mergeStateStatus>" (the dashboard shows it as a badge). Then take a concurrency slot (queue if none is free), set `reviewStart` to the next review round, and go to implement. Brief implement to `git fetch` and `git merge origin/<base>`, never rebase. The job then runs check, review, and rework push as usual, and waits in peer review for the user to run `done` again.

**Waiting.** Mark every wait on something the loop does not run itself, so the dashboard shows it. That means a Jenkins build, a local build or publish, a slow external job, or a person outside the session. Before starting the wait, set `reason` to "waiting on <what>" and write `state.json`; the dashboard shows an active job's `reason` as a "waiting" badge. Clear `reason` as the first step after the wait ends. Never leave a job `active` with an empty `reason` while a background process it started is still running. `needs-human` and the auto rework label keep their own `reason` text.

**CI.** After every push to the PR, write the new `pushedAt` to `state.json` first, then start `nohup python3 <this skill's directory>/ci-poll.py KEY >/dev/null 2>&1 &`. It kills any earlier poller for the job, then checks the PR's latest commit on GitHub every 60 seconds. Only checks whose name matches the repo's `ciContextPattern` (case-insensitive regex) count. A pass on the head commit counts even if a later rerun of the same commit failed, and `ci.json` then gets the reason "passed earlier on this commit" and links the passing build. It writes `ci.json` as `{state, sha, url, checkedAt, reason?}`, where `state` is `passing`, `failing`, `running`, `none` (no matching check yet), `unknown` (GitHub unreachable, or no final result `ciTimeoutMinutes` after `pushedAt`), or `skipped` (the repo's pattern is `null`). It exits on `passing`, `failing`, `skipped`, or the timeout. The dashboard shows `ci.json` as an icon on peer-review and done cards, linked to the build. The foreman never polls or checks CI between the push and `done`; the poller runs on its own, and `done` reads `ci.json` once.

**PR sync.** If the job has a `pr`, run `gh pr view <pr> --json state,mergedAt,mergeCommit` and write GitHub's answer into `state.json`: `mergedAt` and `mergeSha` (`mergeCommit.oid`) when `MERGED`, both `null` otherwise. GitHub is the source of truth and overwrites what `state.json` held. If the state is `CLOSED` (closed without merge), stop with needs-human and set `reason` to "PR closed without merge".

**Done** (`/factory done KEY`). There is no override flag. Each step is safe to rerun; a stop after the merge resumes at the Jira step. Steps 6 and 7 run once the job is done.
1. **Jenkins gate.** Skip if `mergedAt` is set. Run `python3 <this skill's directory>/ci-poll.py KEY --once`. It reads the current result once, writes `ci.json`, and prints the state. Never wait for a running build. Continue on `passing` or `skipped`. Otherwise stop with needs-human and set `reason` to "Jenkins <state> on PR" (append `ci.json` `reason` if present). `running`, `none` and `unknown` count as a stop; the user reruns `done` once CI has passed.
2. **Merge.** Skip if `mergedAt` is set. Read `gh pr view <pr> --json reviewDecision,mergeable,mergeStateStatus`. If `reviewDecision` is not `APPROVED`, stop with needs-human and set `reason` to "PR not approved (<reviewDecision>)". If `mergeable` is `CONFLICTING` or `mergeStateStatus` is `BEHIND` or `DIRTY`, run **Auto rework** and stop here. If the status is still being computed (`UNKNOWN`), wait 10 seconds and read again, up to 3 times, then stop with needs-human. Otherwise run `gh pr merge <pr> --<mergeMethod> --delete-branch`. If it fails, stop with needs-human with the `gh` error as `reason`. Run PR sync to record `mergedAt` and `mergeSha`.
3. **Jira.** Look up the target status as `status.done[PROJECT/issuetype]`, falling back to `status.done[issuetype]`. If the type is missing, ask the user and save the answer to `config.json`; if they leave without answering, stop with needs-human. Move the ticket with the `jira` skill's status-path rules, along `status.start` → `status.review` → target. Use the stored reviewer `jiraAccountId`s for the reviewer field, and `spec.md` and the diff for Security Related, QA instructions, and release notes. If the user leaves without approving QA instructions or release notes, or the jira skill says to stop, stop with needs-human and set `reason` to "merged, Jira transition failed: <detail>".
4. **Comment.** Post the Jira comment "Merged <PR> as <short mergeSha> into <base>." Skip it if an identical factory comment already exists.
5. **Finish.** If the repo can build on Windows, run the `windows-build` clean step with ID `KEY` and the job's branch. Remove the worktree and the local branch. Update the repo's local `<base>` branch to `origin/<base>`: run `git -C <repo> fetch origin <base>`, then `git -C <repo> merge --ff-only origin/<base>` if `<base>` is checked out or `git -C <repo> fetch origin <base>:<base>` otherwise. If the fetch or fast-forward fails, stop with needs-human and set `reason` to "merged, base branch update failed: <detail>". Then set status to `done`. Docker runs in the worktree (builds, tests, generators) can leave root-owned files that `git worktree remove` and `rm` cannot delete. Never ask the user how to remove them and never leave the directory behind: delete it from a throwaway container, `docker run --rm -v "<repo>/.worktrees:/w" rockylinux:9 rm -rf /w/KEY`, then run `git worktree prune`.
6. **Unblock.** Once the job is `done`, run `/factory unblock` without a KEY, so jobs that were waiting on this ticket are released. It never overrides blockers.
7. **Next.** Once the job is `done`, run `/factory next` to start the next queued job.

## Diff

`/factory diff KEY` only reads; it never changes `state.json`, the stage, or `sessions`. In the job's `repo`, pick the range: if `mergeSha` is set, use `mergeSha^1 mergeSha`; otherwise, if the branch exists, use `<base>...KEY-slug` (use `origin/<base>` if there is no local `<base>`); otherwise stop and say there is nothing to diff. Load `diff` and pass it that range.

## needs-human

Write `needs-human.md` with:
- **Why**: the trigger, in one sentence.
- **Evidence**: links to the latest `check-rN.md` or the `review-*.md` files with open change requests, with the key lines quoted. For a blocker stop, each open blocker's key, summary, status, and assignee.
- **To unblock**: what the human should do, then `/factory resume KEY`. For a blocker stop: wait for or close the blockers, or override, then `/factory unblock KEY` instead of `resume`.

Set `status: needs-human` and use the one-line `reason` from **Why**.

`resume` runs the blocker gate first and stops again if the job is still blocked. Otherwise it deletes `needs-human.md`, sets status back to `active`, and continues:
- a blocker stop at intake continues intake from after the blocker gate
- a spec that is still in progress resumes with the subagent in `specSession`; if that session is gone, a new spec subagent resumes grilling from `spec-notes.md`
- a blocked check runs check again
- a check or review limit resets `checkRetries`, sets `reviewStart` to the next review round, then goes to implement
- a peer-review gate continues with peer review (asking for reviewers, then posting the PR)
- an unanswered rework asks the open ask-human items again, then continues the rework
- a Jenkins, approval, merge, or Jira stop at done runs done again
- a "PR closed without merge" stop: the user reopens the PR first, or abandons the job with `/factory archive KEY`

`respec` runs a new spec subagent that grills again starting from the existing `spec.md`, clears the plan and reviews, then continues from plan.
