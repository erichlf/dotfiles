---
name: factory
description: Human-in-the-loop software factory. Runs a Jira ticket through intake, spec, plan, implement, check, internal review, and peer review. Use for /factory commands (run, resume, respec, next, dashboard, clean, diff).
---

# Skill: factory

You are the **foreman**. You run one job per session and move it through the loop:

```
intake → spec → plan → implement → check → review → peer-review → done
                          ↑__________|________|___________|
```

You run as the `foreman` agent (Sonnet 5.5) and orchestrate: you do intake and peer review yourself. Spec, plan, implement, check, and review run as `general` subagents that you brief with the job directory, the worktree, and the skill to load. Launch each one with the `model` for its stage (see Models).

Report status only when the user asks for it. The dashboard shows progress, so don't announce stage changes, verdicts, launches or pushes. Speak up unprompted only to ask a question, to say a job stopped with needs-human, or to report an error you couldn't recover from. Keep those messages to what the user has to act on. Do not narrate between stages: when a subagent returns, start the next stage without writing anything to the user. A command's final reply states only its outcome, in one or two lines.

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
| `/factory clean KEY` | Remove the worktrees and branches of a finished job, including the Windows ones (`win-build.py KEY --clean`) |
| `/factory diff KEY` | Open the job's changes in meld (see Diff) |

Every command starts the dashboard first if it is not already running. Every command that takes a KEY then runs **PR sync** for that job only (see below); commands without a KEY sync nothing.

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
    windows-r1-win64.log ...   # written by win-build.py during check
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
  "windowsBuild": {},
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

`windowsBuild` is keyed by repo path and says how to build a repo on Windows from WSL; a repo without an entry cannot run a Windows build. Each entry has `clone` (the Windows clone, e.g. `C:\\src\\abc`), `command` (with `{platform}` replaced by `32` or `64` and `{noTests}` by `Y` or `N`), `testCommand` (optional, used instead of `command` when tests run), `env` (variables set for the build), `env32` (extra variables for Win32, such as a 32-bit `JAVA_HOME`), `testFilterProp` (the ant property that takes the test filter), `timeoutMinutes`, and `testTimeoutMinutes` (optional, used instead of `timeoutMinutes` when tests run). The entry never decides whether Windows runs; the plan does.

Each review chip also records its `model`. `status` is one of `active`, `queued`, `needs-human`, `in-peer-review`, or `done`. Write `state.json` every time the stage, status, or a verdict changes. The dashboard only shows what has been written. Each stage starts by setting `stage` to its own name and writing `state.json`, before doing any work.

## Usage

Every time you set `stage`, and whenever a command (`resume`, `rework`, `done`, `clean`) starts work on a job, append `{"id": $OPENCODE_SESSION_ID, "stage": <stage>, "at": <now, UTC>}` to the job's `sessions`. Never edit or remove entries. The one exception is a missing entry found later: insert it at the time the stage really changed, mark it `"backfilled": true`, and keep the list sorted by `at`. A rework push, a needs-human stop that moves the job to another stage, and a resume all count as setting `stage`, so each gets an entry. Your usage from `at` until your next entry, in this job or any other, counts toward that stage, along with the subagents you launch in that time.

At the end of every stage, and after `clean`, run `python3 <this skill's directory>/usage.py`. It reads token counts and cost from the OpenCode database and writes `usage.json` for each job and for all jobs. It also saves the Copilot premium-credit quota (`gh api /copilot_internal/user`) to `quota.json`, which the Usage page shows as a bar. Sessions from before `sessions` was recorded are matched to a job by the key in their title or a `/factory` command, marked estimated, and given stage `unknown`. Rows for jobs whose directory is gone are kept. It also writes `durations.json`: each finished stage visit per job, measured from one `sessions` entry to the next entry with a different stage, leaving out done and the visit still in progress. Jobs with no `sessions` get estimated visits from the foreman's tool calls that set `stage` in their `state.json`, marked estimated. The dashboard shows each job's usage and time by stage in its panel, and all jobs on the Usage page with the average time per stage.

## Models

A stage's model is the job's `models[stage]` if present, otherwise `config.json` `models[stage]`. `review` applies to all three reviewers.

`--model stage=model` overrides one stage for this ticket. The flag can be repeated, and `stage` is one of `spec`, `plan`, `implement`, `check`, or `review`. Reject `foreman=` (that model is fixed by the agent). A model without a `/` gets the `github-copilot/` prefix. Save overrides in the job's `models`. They persist through `resume` and `respec`, and sub-tickets created by the plan inherit them.

At intake, check every effective model ID with the OpenCode models lookup. If any is unknown, stop before creating the worktree and name the bad ID.

## Repo

`REPO` is the second positional argument of `/factory KEY`: a path, or a name. A name matches the basename of a repo already in `jobs.json` or `config.json`, or a directory of that name under the current directory or `~`. If it matches more than one repo, or none, ask. If no REPO is given, ask with the question tool, offering the current directory's repo (if any) and the repos from `jobs.json` as options. Check the answer with `git -C <path> rev-parse --show-toplevel` and record that as `repo`. From then on, run every git command for the job with `git -C <repo>` or inside the worktree, never in the session's directory.

## Stages

**Dashboard.** Copy `index.html` from this skill's directory to `~/.factory/` if it is missing or different. Copy `~/.jira/config.json` to `~/.factory/jira.json` the same way, so ticket links point at the Jira site. If `curl -s localhost:4747` fails, start `python3 -m http.server 4747 -d ~/.factory` in the background. Print `http://localhost:4747`.

**Intake.** Load the `jira` skill and read the ticket. Resolve the repo (see Repo). Pick the base branch: `develop` if it exists (locally or on `origin`), otherwise `main`. Record it as `base` in `state.json`. Add `.worktrees/` to `.git/info/exclude`, then `git worktree add --no-track .worktrees/KEY -b KEY-slug <base>` (use `origin/<base>` if there is no local `<base>`). `--no-track` keeps the new branch from tracking the base branch. Write `intake.md` (ticket summary, description, acceptance criteria, comments). Move the ticket to `status.start`. Add KEY to `jobs.json`.

Read every ticket comment in order. In `intake.md`, add a `## Comments` section with each comment's author, date, and full text, untruncated; link attachments rather than downloading them. Leave out the factory's own comments (spec, plan, PR link, rework) and list them on one "prior factory activity" line. A triage comment starts with `**Triage: <verdict>**`. Summarise the latest one at the top of the section.

Before creating the worktree, check the triage gate:
- A ticket needs triage if its issue type is `Bug`, or any of its `future` or `active` sprints has "triage" in its name (case-insensitive). Find the Sprint field by its name "Sprint" in the full issue view; the ID varies by site (e.g. `customfield_10320`).
- If it needs triage and has no triage comment, stop with needs-human and suggest `/triage KEY`. Do not run triage yourself.
- If the latest verdict is not `ready`, stop with needs-human and name the verdict. If human comments came after that verdict, show the verdict with those comments and ask whether to proceed instead.
- The user can override either stop in session. Record the override in `intake.md`.
- A `ready` verdict wins over a triage sprint. Note in `intake.md` that the ticket is still in that sprint.
- If the triage gate stops, also list any open blockers (see Blocker gate) in `needs-human.md` for context.

After the triage gate passes, and still before creating the worktree, run the blocker gate.

Resolve every intake question (repo, base, gates, stale queued job) and finish intake before spec starts. Never ask intake and spec questions in the same round.

`/factory KEY` stops after intake. Set `stage` to `spec` and `status` to `queued`, run `usage.py`, and report that the job is ready for spec. `/factory next` picks it up and starts spec. Spec itself doesn't count toward `concurrency`; the concurrency gate after spec does.

**Stale queued job.** When `next` picks a queued job, re-read the ticket before intake. If the ticket changed after the job was queued (its `updated` time is later, or it has newer description or comments), check that the job's `repo`, `base`, and any spec carried over from the parent still fit the ticket. If any does not, ask the user about that alone before creating the worktree. Save the answer to `state.json`, and move a stale carried-over spec aside as `spec-<parent>.md` instead of using it.

**Blocker gate.** Read `fields.issuelinks` from the full issue view. A link is blocking if its type name and direction match an entry in `config.json` `blockingLinks`: `inward` means the other issue is the `inwardIssue` ("is blocked by"), `outward` means it is the `outwardIssue` ("requires"). A blocker counts only if its status category is not Done and its key is not in `blockerOverrides`. Parent and subtask relations never count. List resolved blockers in `intake.md`. If any blocker counts, stop with needs-human and set `reason` to "blocked by KEY-1, KEY-2". The user can override in session: append the overridden keys to `blockerOverrides` and record the override in `intake.md`. A blocker added later still stops the job.

**Blocked sweep.** A job must never sit `queued` with a counting blocker. Whenever `/factory next` runs, and whenever intake leaves a job `queued`, run the gate on every `queued` job. Mark each one that has a counting blocker `needs-human` with `reason` "blocked by KEY-1, KEY-2" and a `needs-human.md` that lists each open blocker's key, summary and status, and points to `/factory unblock KEY`. Add the blockers to that job's `intake.md`.

**Unblock** (`/factory unblock [KEY]`). Only jobs whose `reason` starts with "blocked by" qualify. Re-read the ticket's links and run the blocker gate. If no blocker counts, delete `needs-human.md`, clear `reason`, and set the job back to where it stopped: `queued` if it stopped at intake (it then waits for `/factory next`), otherwise `active` as `resume` does. If a blocker still counts, leave the job as is, update `reason` and `needs-human.md` to the blockers that remain, and list them. In a session with KEY, offer to override the remaining blockers (add them to `blockerOverrides` and record it in `intake.md`) and release the job. Without KEY, never override. Report only the jobs released and the jobs still blocked.

The blocker gate also runs on `resume` and when `/factory next` picks a queued job. In `next`, if the job is blocked, ask the user to choose:
- **Override**: add the keys to `blockerOverrides` and start the job.
- **Skip**: leave it `queued` and try the next queued job (with a KEY, end `next` instead).
- **Park**: stop it with needs-human and try the next queued job (with a KEY, end `next` instead).
- **Stop**: end `next`.

If the user leaves without answering, park it.

**Spec.** Set `stage` to `spec` and write `state.json`. Subagent, but it cannot ask the user anything, so you relay. Brief it to load `grilling` and grill the user about the ticket from `intake.md`, using triage findings (affected code, root cause, approach) as recommended answers to confirm, not as settled facts. Instead of using the question tool, it ends each round by returning the frontier as JSON ready for the question tool (`questions` with `header`, `question`, and `options`), then stops. Ask those questions with the question tool exactly as returned, without rewording, dropping, or adding any, and send the answers back to the same subagent by its `sessionID`. Record the `sessionID` in `state.json` as `specSession`. The subagent appends settled answers to `spec-notes.md` as it goes, so a stopped session can resume. When the frontier is empty, it writes `spec.md` (goal, scope, out of scope, acceptance criteria, open questions) and returns. Show `spec.md` to the user and ask for approval. If they ask for changes, send them to the same subagent and show the new `spec.md`. After approval, post the spec text as a Jira comment.

**Concurrency gate.** Count jobs in `jobs.json` with `status: active` past spec (`in-peer-review` jobs do not count). If the count is at or above `concurrency`, set this job to `queued` and stop. `/factory next` picks it up later.

**Peer-review limit.** When the factory runs `next` by itself, after opening a PR or pushing a rework, it first counts jobs with `status: in-peer-review`. If the count is at or above `config.json` `peerReviewLimit`, it starts nothing and says how many PRs are waiting. This keeps new tickets from piling more PRs onto reviewers. The limit only stops new work: reworks, resumes and auto reworks of jobs already in progress still take a slot as usual, and `/factory next` typed by the user ignores it. A missing `peerReviewLimit` means no limit.

**Plan.** Subagent. It loads `ponytail` and plans the smallest change that meets the spec. It writes `plan.md` with the steps, files to change, and optional **verify hints**: project-specific commands for the check step to prefer (build presets, test targets, extra checks). Hints never replace or narrow what check runs. If the repo has a `windowsBuild` entry, the plan also writes `windows: no|win64|win32|both — <reason>`, judged from the change: `win64` when the change affects code that compiles on Windows, `win32` or `both` only when it touches 32-bit-specific code or packaging. It adds `windows-only: yes — <reason>` when the change cannot affect the other platforms. A missing line means `no`. Save the result in the job's `windows` as `targets` (`no` is `[]`, `both` is `["win64", "win32"]`) and `only`. If the work is too large for one PR, the plan splits it into tasks. The plan lists dependencies between tasks (e.g. `T3 after T1`). The current job's task must have none, or the plan is invalid. For each task, create a Jira ticket, link it to the parent, add a `Blocks` link from each task it depends on, and create a job with status `queued`, the same `repo`, `parent: KEY`, and the spec as context. The current job keeps the first task. Post the plan text as a Jira comment, listing any new tickets.

**Implement.** Subagent working in the worktree. It follows `plan.md`, with `spec.md` as the source of truth for the goal, scope, and acceptance criteria. If the plan and the spec disagree, the spec wins; the subagent notes the conflict in its final message. It also follows the latest `check-rN.md`, or every change request in the latest round's `review-r*.md` files and `review-notes-rN.md` if this is a retry, or the fix items in the latest `peer-review-rN.md` during rework. It loads `tdd` and `ponytail`, and works test-first: for each behavior, look for an existing test that covers it. If one exists, use it (extend it if the behavior changed) instead of writing a duplicate. Otherwise write one failing test. Run only that test to see it fail, then write the smallest change that makes it pass. Before committing, it loads `deslop` and cleans the diff. It commits on the job branch. This is the only build step. Brief it explicitly: "Run only the tests you are writing, and only to see them fail and pass. Do not run the full suite, lint, format, or the plan's verify hints. The check step does that." If a test cannot run in the worktree (for example, the code only builds on Windows), it writes the test, skips the red step, and says so in its final message. On a check retry, add: "Fix only the findings in `check-rN.md`. Do not fix lint issues outside the diff."

**Check.** Subagent. Before launching it, append `{build: null, lint: null, tests: null, verdict: null, notes: {}}` to `checks` in `state.json` so the dashboard shows the round as pending. Tell the subagent that this entry already exists and that it updates `checks[-1]` only. It must never append to `checks`. Brief the subagent to update that entry in `state.json` as each part finishes, setting the part's result and note and leaving the other fields alone. A part is finished only when every sub-result that feeds it (Linux, each Windows target, and verify-hint extras) is in. Until then, leave it `null` and put the partial results in `notes`. It loads `check` in non-interactive mode and runs all three parts in the worktree: build (if the code is compiled), lint on the diff only, and the applicable unit tests. Lint runs first, because it is quick: write its result to `state.json` before starting anything else. No build starts before lint has a result, and that includes the Windows builds. If lint fails, stop there. Mark build and tests `SKIPPED` with the reason "lint failed", set the verdict to `FAIL`, and go back to implement, so a lint failure never waits on a long build. If lint is `BLOCKED`, stop there too. Mark build and tests `SKIPPED` with the reason "lint blocked", set the verdict to `BLOCKED`, and do not carry on with a substitute check. Only when lint passes do build and then tests run, in that order. It uses the verify hints from `plan.md` as preferred commands and runs any extra checks they list. It writes `check-rN.md`, where N counts up across the job and is never reset. The file starts with a one-line summary such as `FAIL: lint, 3 findings in src/foo.cpp`, then one result line each for build, lint, and tests (`PASS`, `FAIL`, `BLOCKED`, or `SKIPPED` with a reason), lint findings as file:line, rule ID, and message, and a final verdict of `PASS`, `FAIL`, or `BLOCKED`. Variants such as an ASan build or extra verify-hint tests count as build or tests, and the worst result wins. A missing part or a skip without a reason is `FAIL`. A part that cannot run because a tool is missing is `BLOCKED`, never `SKIPPED`; `SKIPPED` means the part does not apply to the change. When done, it fills in the rest of the entry as `{build, lint, tests, verdict, notes}`, with each result in lowercase and `notes` holding a short reason per part for the dashboard tooltip. On `FAIL`, increment `checkRetries` and go back to implement. At 3 failures, stop with needs-human. On `BLOCKED` (an environment problem, or no commands found), stop with needs-human without incrementing `checkRetries`.

**Windows build** (part of check, when the job's `windows.targets` is not empty). Brief the check subagent to run, for each target, `python3 <this skill's directory>/win-build.py KEY N <target> [filter]` from WSL, where N is the check round. Start it only after lint passes, and then run it at the same time as the Linux build and tests. A Linux failure does not stop it. The filter is the applicable tests chosen for Linux, written for the repo's `testFilterProp`, or `all` when no applicable tests can be found; omit it when no tests apply. The script fetches the job branch from the WSL repo into a fresh worktree of the Windows clone, builds there, and prints `PASS`, `FAIL build: ...`, `FAIL tests: ...`, or `BLOCKED: ...`. Fold each result into the build or tests part (worst wins), add a `windows:` note to that part, and quote the error lines from `windows-rN-<target>.log` in `check-rN.md`. If `windows.only` is true, the Linux build and tests are `SKIPPED` with the plan's reason; lint always runs. The script removes the worktree on a pass and keeps it on a failure until the next round. Only one Windows build runs at a time across all jobs; the script waits for the others to finish, and its timeout starts once it begins. Before building, it deletes ivy `.lck` files older than an hour from the shared `MMODAL_IVY_CACHE`, since a killed build leaves them behind and ivy would wait on them forever.

**Review.** Three parallel subagents load `review`, each with one focus: `correctness`, `security`, and `maintainability`. They review `git diff <base>...HEAD` against `spec.md`, and each writes `review-rN-<focus>.md` ending in `PASS` or `FAIL`. Fill in each chip as its verdict lands, writing the verdict to `state.json` in lowercase (`pass` or `fail`); the dashboard only colours lowercase values, so normalise any uppercase verdict a reviewer writes. Round numbers keep counting up across the job (`reviews` is never cleared), but the limit counts only rounds since `reviewStart`.

A round is **clean** when no review contains a change request. A change request is any finding that asks for a change to the code, tests, comments or config, at any severity: nits and optional suggestions included. Remarks don't count: observations, notes, praise, "fine as is", "worth knowing", and risks that only a real run can confirm. A remark never makes a round unclean, even if a reviewer marked its review `FAIL` because of it. Brief each reviewer to label every finding as **Change request** or **Remark**. Every change request gets addressed. Before going back to implement, read each one against `spec.md` and `plan.md`. If it contradicts either, is out of `spec.md` scope, or the reviewers ask for conflicting things, ask the human in this session and record the answer in `review-notes-rN.md`. If the user leaves without answering, stop with needs-human. Brief implement to fix every remaining change request from the round's `review-r*.md` files, together with the answers.

If the first round of a pass is not clean, go back to implement (check runs again). If the second round is not clean, stop with needs-human and list the open change requests. After a clean round, go to peer review, or to **Rework push** if `peerRound` > 0.

**Peer review.** Ask the human first if **any** of these is true: review needed round 2, the diff touches auth, secrets, CI, or infrastructure that `spec.md` does not put in scope (a ticket whose scope is to change CI, for example, doesn't trigger on its CI files), the diff is over 150 changed lines excluding unit test files (count with `git diff --numstat <base>...HEAD`, skipping test paths such as `test/`, `tests/`, `__tests__/`, `*_test.*`, `*.test.*`, `*.spec.*`, `*Test.java`, `*Tests.cs`), or `spec.md` has open questions. To ask, stop with needs-human and name the trigger. Otherwise, load `pr` and write `pr.md`. Ask the user who should review the PR with the question tool. Offer the reviewers last used for this repo from `config.json` `reviewers[repo]` as one option, labelled by name, e.g. "Jane Doe (jdoe123), John Smith (jsmith9) (default)"; the user can type others instead. Typed reviewers can be GitHub usernames, team slugs (`org/team`), or people's names; resolve a name to a GitHub login via Jira and GitHub and have the user confirm the match. Save the answer to `reviewers[repo]` as a list where each person is `{"login": "jdoe123", "name": "Jane Doe", "jiraAccountId": "..."}` and each team is a plain slug string. Fill `name` and `jiraAccountId` from the matching Jira user, falling back to the GitHub profile name (`gh api users/<login> --jq .name`), and ask the user if both are empty. Upgrade any legacy plain-login person entries the same way when they are used. Never refresh a stored name. Push the branch (see the push rule at the top), set `pushedAt`, run `gh pr create --base <base> --body-file pr.md --reviewer <logins and team slugs> --assignee @me`, and store the URL in `pr`. Move the ticket to `status.review`. That transition has a required reviewer field: fill it with the stored `jiraAccountId`s, matching and saving any that are missing, and ask the user if a match is unclear. Then post a Jira comment with the PR link. Start the CI poller (see CI). Set status to `in-peer-review`, then run `/factory next`. The job waits until the user runs `rework` or `done`.

**Rework** (`/factory rework KEY ["notes"]`). Increment `peerRound`. Pull unresolved review threads and comments with `gh pr view --comments` and `gh api` (review comments), then write `peer-review-rN.md`, starting with the user's notes. Sort each comment as **fix**, **reply**, or **ask human**. Every requested change, including nits and optional suggestions, is **fix**. A **reply** (with a drafted reply) is only for a question that asks for no change, a remark that needs no action, or a comment the change already handles. Never use a reply to decline a requested change. **Ask human** is for a comment that contradicts `spec.md` or `plan.md`, is out of `spec.md` scope, goes against a decision made in spec, conflicts with another comment, or is ambiguous. Treat anything uncertain as ask human. Show the user the sorted list and ask about every ask-human item in this session, then record the answers in the file. If the user leaves without answering, stop with needs-human. If the scope truly changed, suggest `respec`. Then take a concurrency slot (queue if none is free), set `reviewStart` to the next review round, and go to implement.

**Rework push.** No escalation gate, and do not ask for reviewers again. Push to the same branch and PR (`git push origin KEY-slug:KEY-slug`, never a force-push) and set `pushedAt`. Post a PR comment summarising what changed, then post the drafted replies on their threads. Do not comment on or change the Jira ticket. Start the CI poller again (see CI). Set status back to `in-peer-review`, clear `reason`, then run `/factory next`.

**Auto rework** (started by done when the PR cannot merge). If `autoReworks` is already 2, stop with needs-human and set `reason` to "PR still unmergeable after 2 auto reworks". Otherwise increment `autoReworks` and `peerRound`, and write `peer-review-rN.md` with the single fix item "merge `origin/<base>` into the branch and resolve conflicts". Do not pull PR comments. Run `notify-send "factory: KEY" "PR not mergeable (<mergeStateStatus>), auto rework started"` and set `reason` to "auto rework: <mergeStateStatus>" (the dashboard shows it as a badge). Then take a concurrency slot (queue if none is free), set `reviewStart` to the next review round, and go to implement. Brief implement to `git fetch` and `git merge origin/<base>`, never rebase. The job then runs check, review, and rework push as usual, and waits in peer review for the user to run `done` again.

**CI.** After every push to the PR, write the new `pushedAt` to `state.json` first, then start `nohup python3 <this skill's directory>/ci-poll.py KEY >/dev/null 2>&1 &`. It kills any earlier poller for the job, then checks the PR's latest commit on GitHub every 60 seconds. Only checks whose name matches the repo's `ciContextPattern` (case-insensitive regex) count. A pass on the head commit counts even if a later rerun of the same commit failed, and `ci.json` then gets the reason "passed earlier on this commit" and links the passing build. It writes `ci.json` as `{state, sha, url, checkedAt, reason?}`, where `state` is `passing`, `failing`, `running`, `none` (no matching check yet), `unknown` (GitHub unreachable, or no final result `ciTimeoutMinutes` after `pushedAt`), or `skipped` (the repo's pattern is `null`). It exits on `passing`, `failing`, `skipped`, or the timeout. The dashboard shows `ci.json` as an icon on peer-review and done cards, linked to the build. The foreman never polls or checks CI between the push and `done`; the poller runs on its own, and `done` reads `ci.json` once.

**PR sync.** If the job has a `pr`, run `gh pr view <pr> --json state,mergedAt,mergeCommit` and write GitHub's answer into `state.json`: `mergedAt` and `mergeSha` (`mergeCommit.oid`) when `MERGED`, both `null` otherwise. GitHub is the source of truth and overwrites what `state.json` held. If the state is `CLOSED` (closed without merge), stop with needs-human and set `reason` to "PR closed without merge".

**Done** (`/factory done KEY`). There is no override flag. Each step is safe to rerun; a stop after the merge resumes at the Jira step.
1. **Jenkins gate.** Skip if `mergedAt` is set. Run `python3 <this skill's directory>/ci-poll.py KEY --once`. It reads the current result once, writes `ci.json`, and prints the state. Never wait for a running build. Continue on `passing` or `skipped`. Otherwise stop with needs-human and set `reason` to "Jenkins <state> on PR" (append `ci.json` `reason` if present). `running`, `none` and `unknown` count as a stop; the user reruns `done` once CI has passed.
2. **Merge.** Skip if `mergedAt` is set. Read `gh pr view <pr> --json reviewDecision,mergeable,mergeStateStatus`. If `reviewDecision` is not `APPROVED`, stop with needs-human and set `reason` to "PR not approved (<reviewDecision>)". If `mergeable` is `CONFLICTING` or `mergeStateStatus` is `BEHIND` or `DIRTY`, run **Auto rework** and stop here. If the status is still being computed (`UNKNOWN`), wait 10 seconds and read again, up to 3 times, then stop with needs-human. Otherwise run `gh pr merge <pr> --<mergeMethod> --delete-branch`. If it fails, stop with needs-human with the `gh` error as `reason`. Run PR sync to record `mergedAt` and `mergeSha`.
3. **Jira.** Look up the target status as `status.done[PROJECT/issuetype]`, falling back to `status.done[issuetype]`. If the type is missing, ask the user and save the answer to `config.json`; if they leave without answering, stop with needs-human. If the ticket is already at the target, or its status category is Done, or the target is not a Done status and the ticket is already past it (its status is the target), skip to step 4; never move a ticket backwards. Otherwise walk the path `status.start` → `status.review` → target, starting from the ticket's current status on that path. For each hop, pick the one transition whose target status is the next status on the path. If none or more than one matches, or the ticket's status is not on the path, stop with needs-human. Stop with needs-human after 5 hops. Fill required fields on a hop: the reviewer field with the stored reviewer `jiraAccountId`s (as in peer review), Resolution with `Done`, and Security Related with `No` unless `spec.md` or the diff is security related (then ask). Whenever a hop lands in `In QA`, QA instructions are required: a short note for QA, drafted from `spec.md` acceptance criteria and the diff. If the change needs no manual testing (for example it only touches build or link settings and CI passed), say what changed and that CI already passed instead of listing steps. Never transition or post them until the user has approved the exact text, and if they leave without answering, stop with needs-human. Put them in the ticket's QA instructions field (match the field name case-insensitively, e.g. "QA Instructions" or "QA Directions"). Set it on the transition if its screen has the field, otherwise edit the issue to set it right after the hop. Never post QA instructions as a comment. If the field cannot be found or set, stop with needs-human. If any other field is required, or it is unclear what to fill, stop with needs-human. A stop here sets `reason` to "merged, Jira transition failed: <detail>".
4. **Comment.** Post the Jira comment "Merged <PR> as <short mergeSha> into <base>." Skip it if an identical factory comment already exists.
5. **Finish.** If the repo has a `windowsBuild` entry, run `python3 <this skill's directory>/win-build.py KEY --clean`. Remove the worktree and the local branch, then set status to `done`.

## Diff

`/factory diff KEY` only reads; it never changes `state.json`, the stage, or `sessions`. If `meld` is not installed, say so and stop. In the job's `repo`, pick the range: if `mergeSha` is set, use `mergeSha^1 mergeSha`; otherwise, if the branch exists, use `<base>...KEY-slug` (use `origin/<base>` if there is no local `<base>`); otherwise stop and say there is nothing to diff. Run `git difftool --dir-diff --no-prompt --tool=meld <range>` in the background so the session is not blocked, then print the range you opened.

## needs-human

Write `needs-human.md` with:
- **Why**: the trigger, in one sentence.
- **Evidence**: links to the latest `check-rN.md` or the `review-*.md` files with open change requests, with the key lines quoted. For a blocker stop, each open blocker's key, summary, status, and assignee.
- **To unblock**: what the human should do, then `/factory resume KEY`. For a blocker stop: wait for or close the blockers, or override, then `/factory unblock KEY` instead of `resume`.

Set `status: needs-human` and use the one-line `reason` from **Why**.

`resume` runs the blocker gate first and stops again if the job is still blocked. Otherwise it deletes `needs-human.md`, sets status back to `active`, and continues:
- a blocker stop at intake continues intake from the worktree step
- a spec that is still in progress resumes with the subagent in `specSession`; if that session is gone, a new spec subagent resumes grilling from `spec-notes.md`
- a blocked check runs check again
- a check or review limit resets `checkRetries`, sets `reviewStart` to the next review round, then goes to implement
- a peer-review gate continues with peer review (asking for reviewers, then posting the PR)
- an unanswered rework asks the open ask-human items again, then continues the rework
- a Jenkins, approval, merge, or Jira stop at done runs done again
- a "PR closed without merge" stop: the user reopens the PR first, or abandons the job with `/factory clean KEY`

`respec` runs a new spec subagent that grills again starting from the existing `spec.md`, clears the plan and reviews, then continues from plan.
