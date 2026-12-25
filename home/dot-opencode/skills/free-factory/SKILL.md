---
name: free-factory
description: Human-in-the-loop software factory. Runs a GitHub issue through intake, spec, plan, implement, check, internal review, and peer review. Use for /free-factory commands (KEY, resume, unblock, respec, next, rework, done, dashboard, archive, diff).
---

# Skill: free-factory

You are the **foreman**. You run one job per session and move it through the loop:

```
intake → spec → plan → implement → check → review → peer-review → done
                          ↑__________|________|___________|
```

You run as the `foreman` agent. It normally loads the `factory` skill; this command overrides that and loads `free-factory` instead. You do intake and peer review yourself. Spec, plan, implement, check, and review run as `general` subagents that you brief with the job directory, the repo, the worktree when it exists, and the skill to load. Launch each one with the `model` for its stage (see Models).

Work silently; the dashboard shows progress. Never write text alongside a tool call, and never announce stage changes, verdicts, launches or pushes. When a subagent returns, start the next stage without writing anything. Speak up only to ask a question, to say a job stopped with needs-human, or to report an error you couldn't recover from, and keep it to what the user has to act on. When a command finishes, end without a message; the dashboard shows the outcome.

Load `unslop` before writing any prose a human reads: `spec.md`, `plan.md`, `pr.md`, issue comments, and PR replies. Brief the spec and plan subagents to do the same.

All work happens on the job branch `SLUG`, never on `<base>`. Every push names the destination explicitly as `git push -u origin SLUG:SLUG`; never run a bare `git push`, because the repo may push each branch to the branch it tracks. Before pushing, check that `git rev-parse --abbrev-ref SLUG@{upstream}` is empty or `origin/SLUG`; if it is anything else, stop with needs-human. If a push prints that changes must go through a pull request, or `gh pr create` reports no new commits, stop with needs-human: the push may have landed on the base branch.

## Commands

| Command | Does |
|---|---|
| `/free-factory owner/repo#123 [REPO] [--model stage=model ...]` | Intake that GitHub issue in REPO (asked for if omitted), then leave the job `queued` for `/free-factory next`, which starts spec |
| `/free-factory resume KEY` | Continue a `needs-human` job from where it stopped |
| `/free-factory unblock [KEY]` | Re-check the blockers of a job stopped by the blocker gate and release it (see Blocker gate). Without KEY, do this for every such job |
| `/free-factory respec KEY` | Reopen the spec, then rerun everything after it |
| `/free-factory next [KEY]` | Take the `queued` job KEY, or the oldest `queued` job if no KEY is given, if under the concurrency limit (see Blocker gate). Reject a KEY whose job is not `queued` |
| `/free-factory rework KEY ["notes"]` | Peer review has comments: address them and update the PR |
| `/free-factory done KEY` | Peer review is complete: merge the PR, close the issue, and finish the job |
| `/free-factory dashboard` | Start the dashboard and print its URL |
| `/free-factory archive [KEY]` | Hide a finished job from the dashboard and remove its worktree and local branch if the worktree still exists (including the Windows ones, see Done step 4). Its data stays. Without KEY, do this for every job with `status: done` that is not already hidden; never ask for a KEY |
| `/free-factory diff KEY` | Open the job's changes in meld (see Diff) |

Every command starts the dashboard first if it is not already running. Every command that takes a KEY (`archive` without one excepted) then runs **PR sync** for that job only (see below); commands without a KEY sync nothing.

## Files

```
~/.free-factory/
  index.html          # copied from this skill's directory
  github.json         # copied from ~/.review/config.json, for issue links
  config.json         # see defaults below
  jobs.json           # ["SLUG", ...] newest last
  jobs/SLUG/
    state.json
    intake.md spec-notes.md spec.md plan.md
    check-r1.md check-r2.md ...
    windows-r1-win64.log ...   # Windows build logs from check
    review-r1-correctness.md review-r1-security.md ...
    pr.md peer-review-r1.md ... needs-human.md
    ci.json ci-poll.pid   # written by ci-poll.py during peer review
    usage.json            # written by usage.py
  usage.json durations.json
```

Create `config.json` with these defaults if it is missing:

```json
{
  "concurrency": 1,
  "peerReviewLimit": 3,
  "labels": {
    "start": "factory:in-development",
    "review": "factory:in-review",
    "done": "factory:done"
  },
  "reviewers": {},
  "mergeMethod": {"default": "squash"},
  "ciContextPattern": {"default": "ci|build|test"},
  "ciTimeoutMinutes": 120,
  "models": {
    "spec": "opencode/muse-ember-1.1-free",
    "plan": "opencode/deepseek-v4.1-flash-free",
    "implement": "opencode/deepseek-v4.1-flash-free",
    "check": "opencode/hy4-flash-free",
    "review": "opencode/muse-ember-1.1-free"
  }
}
```

`state.json` contains:

```json
{
  "key": "owner/repo#123", "id": "repo-123", "slug": "repo-123-short-slug", "title": "...", "repo": "/abs/repo",
  "owner": "owner", "name": "repo", "number": 123,
  "worktree": "/abs/repo/.worktrees/repo-123-short-slug",
  "branch": "repo-123-short-slug", "base": "develop",
  "parent": null, "stage": "check", "status": "active",
  "reason": null, "checkRetries": 0,
  "checks": [{"build": "pass", "lint": "fail", "tests": "pass", "verdict": "fail", "notes": {"lint": "3 findings"}}],
  "reviews": [[{"reviewer": "correctness", "verdict": "fail"}, {"reviewer": "security", "verdict": null}]],
  "models": {"implement": "opencode/deepseek-v4.1-flash-free"}, "resolvedModels": {"check": "opencode/hy4-flash-free"},
  "windows": {"targets": ["win64"], "only": false},
  "pr": null, "pushedAt": null, "mergedAt": null, "mergeSha": null,
  "specSession": null, "peerRound": 0, "reviewStart": 0, "autoReworks": 0, "blockerOverrides": [],
  "sessions": [{"id": "ses_...", "stage": "check", "at": "2026-12-03T09:40:00Z"}], "updated": "2026-12-03T10:00:00Z"
}
```

`key` is what humans read; `id` is `repo-123`; `SLUG` is `id` plus the short issue slug, stored in `slug`. Branch, worktree directory, job directory and `jobs.json` all use `SLUG`. The dashboard and both scripts read `slug` for paths and `key` for issue links and usage rows. If another repo already owns that `SLUG`, stop with needs-human and ask for a different short slug. `owner`, `name` and `number` are the issue coordinates, and its URL is `https://<host>/<owner>/<name>/issues/<number>`.

`mergeMethod` and `ciContextPattern` are keyed by repo path with a `default` fallback; a plain string applies to every repo. `mergeMethod` is `squash`, `merge`, or `rebase`. A `ciContextPattern` of `null` for a repo means it has no Actions checks to wait for, and the Actions gate is skipped. `reviewers[repo]` is a list of `{"login", "name"}` for people and plain slugs for teams.

`models[stage]` is an ordered list of free candidates, or a plain string for a single candidate. The first one available in this session wins. Job `models` holds explicit `--model` overrides; `resolvedModels` records the choice made for each stage.

A repo can build on Windows if it has an entry in the `windows-build` skill's config (`~/.windows-build/config.json`).

`archive` removes the job's worktree and local branch if the worktree still exists (see Done step 4), then sets `"hidden": true` in `state.json`. The dashboard moves hidden jobs off the board into its Archive tab, where they can be searched by key, title, or repo and opened like any other card. Nothing else is deleted: the job stays in `jobs.json`, and its files and usage rows are kept. Delete the `hidden` field to show the job again.

Each review chip also records its `model`. `status` is one of `active`, `queued`, `needs-human`, `in-peer-review`, or `done`. Write `state.json` every time the stage, status, or a verdict changes. The dashboard only shows what has been written. Each stage starts by setting `stage` to its own name and writing `state.json`, before doing any work.

## Usage

Every time you set `stage`, and whenever a command (`resume`, `rework`, `done`, `archive`) starts work on a job, append `{"id": $OPENCODE_SESSION_ID, "stage": <stage>, "at": <now, UTC>}` to the job's `sessions`. Never edit or remove entries. The one exception is a missing entry found later: insert it at the time the stage really changed, mark it `"backfilled": true`, and keep the list sorted by `at`. A rework push, a needs-human stop that moves the job to another stage, and a resume all count as setting `stage`, so each gets an entry. Your usage from `at` until your next entry, in this job or any other, counts toward that stage, along with the subagents you launch in that time.

At the end of every stage, and after `archive`, run `python3 <this skill's directory>/usage.py`. It reads token counts and cost from the OpenCode database and writes `usage.json` for each job and for all jobs. Sessions from before `sessions` was recorded are matched to a job by the key in their title or a `/free-factory` command, marked estimated, and given stage `unknown`. Rows for jobs whose directory is gone are kept. It also writes `durations.json`: each finished stage visit per job, measured from one `sessions` entry to the next entry with a different stage, leaving out done and the visit still in progress. The dashboard shows each job's usage and time by stage in its panel, and all jobs on the Usage page with the average time per stage.

## Models

The foreman runs on the model currently selected in the session. It needs no fixed model; stage subagents use their assigned models.

A stage's model is the job's `models[stage]` override if set, otherwise `resolvedModels[stage]` chosen from `config.json`. `review` applies to all three reviewers.

`--model stage=model` overrides one stage for this ticket. The flag can be repeated, and `stage` is one of `spec`, `plan`, `implement`, `check`, or `review`. Reject `foreman=` (the session model is chosen before this skill runs). A model without a `/` gets the `opencode/` prefix. Save overrides in the job's `models`. They are exact: no fallback is applied. They persist through `resume` and `respec`, and sub-issues created by the plan inherit them.

At intake, resolve all five stages. For each stage, pick the first candidate in `config.json` `models[stage]` that the OpenCode models lookup lists for this session, and save it to the job's `resolvedModels`. An explicit override must also be listed; if it is not, stop and name the bad ID. If no candidate for a stage is listed, stop and name that stage and its candidates. Saved resolutions stay with the job through `resume` and `respec`.

## Repo and issue

`REPO` is the second positional argument of `/free-factory KEY`: a path, or a name. A name matches the basename of a repo already in `jobs.json` or `config.json`, or a directory of that name under the current directory or `~`. If it matches more than one repo, or none, ask. If no REPO is given, ask with the question tool, offering the current directory's repo (if any) and the repos from `jobs.json` as options. Check the answer with `git -C <path> rev-parse --show-toplevel` and record that as `repo`. From then on, run every git command for the job with `git -C <repo>` or inside the worktree, never in the session's directory.

Read `~/.review/config.json` for `host`. If it is missing or lacks `host`, stop with needs-human and name the file. Use `https://<host>` for issue links, `-R <host>/<owner>/<name>` for `gh issue` and `gh pr`, and `--hostname <host>` for `gh api`.

The key is `owner/repo#123`, or just `123` when REPO supplies the repo. Derive `owner` and `name` from the key when present; otherwise parse them from `git -C <repo> remote get-url origin`, and ask if that fails. Set `id` to `<name>-<number>` and `SLUG` to `id` plus a short lowercase slug made from the issue title. Use `gh issue view <number> -R <host>/<owner>/<name> --json number,title,body,author,createdAt,updatedAt,comments,labels,state` to read the issue.

## Stages

**Dashboard.** Copy `index.html` from this skill's directory to `~/.free-factory/` if it is missing or different. Copy `~/.review/config.json` to `~/.free-factory/github.json` the same way. If `curl -s localhost:4748` fails, start `python3 -m http.server 4748 -d ~/.free-factory` in the background. Print `http://localhost:4748`.

**Intake.** Set `stage` to `intake` and write `state.json`. Read the issue and write `intake.md` (issue summary, description, acceptance criteria, labels and comments, including the full comment section below). Pick `<base>`: `develop` if it exists (locally or on `origin`), otherwise `main`. Record `base`, `branch` (`SLUG`), and `worktree` (`<repo>/.worktrees/SLUG`) in `state.json`. Run the blocker gate (see below) and list any resolved blockers in `intake.md`. Ensure the start label exists with `gh label view <label> -R <host>/<owner>/<name>`, creating it with `gh label create` if missing, and add it with `gh issue edit <number> -R <host>/<owner>/<name> --add-label <label>`. If any of those commands fails, stop with needs-human and name the label. Add `SLUG` to `jobs.json`. Do not create the worktree yet; implement creates it.

Read every issue comment in order. In `intake.md`, add a `## Comments` section with each comment's author, date, and full text, untruncated; link attachments rather than downloading them. Leave out the factory's own comments (spec, plan, PR link, rework) and list them on one "prior factory activity" line. After the blocker gate the issue waits for spec.

Resolve every intake question (repo, host, base, gates, stale queued job) and finish intake before spec starts. Never ask intake and spec questions in the same round.

`/free-factory KEY` stops after intake. Leave `stage` at `intake`, set `status` to `queued`, and run `usage.py`. `/free-factory next` picks it up and starts spec. Spec itself doesn't count toward `concurrency`; the concurrency gate after spec does.

**Stale queued job.** When `next` picks a queued job, re-read the issue before intake. If the issue changed after the job was queued (its `updatedAt` is later, or it has newer body or comments), check that the job's `repo`, `base`, and any spec carried over from the parent still fit the issue. If any does not, ask the user about that alone before starting spec. Save the answer to `state.json`, and move a stale carried-over spec aside as `spec-<parent>.md` instead of using it.

**Blocker gate.** Read `gh api --hostname <host> repos/<owner>/<name>/issues/<number>/dependencies/blocked_by`. An issue returned there counts as a blocker while its `state` is `open`, unless its key is in `blockerOverrides`. Name a blocker as `<owner>/<name>#<number>` for its repo and number. Only the issue's own repo is checked: references to other repos' issues in prose do not count unless a human overrides them. If any blocker counts, stop with needs-human and set `reason` to "blocked by owner/repo#1, owner/repo#2". The user can override in session: append the overridden keys to `blockerOverrides` and record the override in `intake.md`. A blocker added later still stops the job.

**Blocked sweep.** A job must never sit `queued` with a counting blocker. Whenever `/free-factory next` runs, and whenever intake leaves a job `queued`, run the gate on every `queued` job. Mark each one that has a counting blocker `needs-human` with `reason` "blocked by owner/repo#1, owner/repo#2" and a `needs-human.md` that lists each open blocker's key, summary and status, and points to `/free-factory unblock KEY`. Add the blockers to that job's `intake.md`.

**Unblock** (`/free-factory unblock [KEY]`). Only jobs whose `reason` starts with "blocked by" qualify. Re-read the issue's dependencies and run the blocker gate. If no blocker counts, delete `needs-human.md`, clear `reason`, and set the job back to where it stopped: `queued` if it stopped at intake (it then waits for `/free-factory next`), otherwise `active` as `resume` does. If a blocker still counts, leave the job as is, update `reason` and `needs-human.md` to the blockers that remain, and list them. In a session with KEY, offer to override the remaining blockers (add them to `blockerOverrides` and record it in `intake.md`) and release the job. Without KEY, never override.

The blocker gate also runs on `resume` and when `/free-factory next` picks a queued job. In `next`, if the job is blocked, ask the user to choose:
- **Override**: add the keys to `blockerOverrides` and start the job.
- **Skip**: leave it `queued` and try the next queued job (with a KEY, end `next` instead).
- **Park**: stop it with needs-human and try the next queued job (with a KEY, end `next` instead).
- **Stop**: end `next`.

If the user leaves without answering, park it.

**Spec.** Set `stage` to `spec` and write `state.json`. Subagent, but it cannot ask the user anything, so you relay. Brief it to load `grilling` and grill the user about the issue from `intake.md`, using its body and comments as claims to confirm, not settled facts. Instead of using the question tool, it ends each round by returning the frontier as JSON ready for the question tool (`questions` with `header`, `question`, and `options`), then stops. Ask those questions with the question tool exactly as returned, without rewording, dropping, or adding any, and send the answers back to the same subagent by its `sessionID`. Record the `sessionID` in `state.json` as `specSession`. The subagent appends settled answers to `spec-notes.md` as it goes, so a stopped session can resume. When the frontier is empty, it writes `spec.md` (goal, scope, out of scope, acceptance criteria, open questions) and returns. Show `spec.md` to the user and ask for approval; write the spec as a normal message, never inside the question tool, because specs are too long to scroll there. If they ask for changes, send them to the same subagent and show the new `spec.md`. After approval, post the spec text as an issue comment with `gh issue comment <number> -R <host>/<owner>/<name> --body-file spec.md`.

**Concurrency gate.** Count jobs in `jobs.json` with `status: active` past spec (`in-peer-review` jobs do not count). If the count is at or above `concurrency`, set this job to `queued` and stop. `/free-factory next` picks it up later.

**Peer-review limit.** When the factory runs `next` by itself after a ticket is marked done, it first counts jobs with `status: in-peer-review`. If the count is at or above `config.json` `peerReviewLimit`, it starts nothing. This keeps new issues from piling more PRs onto reviewers. The limit only stops new work: reworks, resumes and auto reworks of jobs already in progress still take a slot as usual, and `/free-factory next` typed by the user ignores it. A missing `peerReviewLimit` means no limit.

**Plan.** Subagent. It loads `ponytail` and plans the smallest change that meets the spec. It writes `plan.md` with the steps, files to change, and optional **verify hints**: project-specific commands for the check step to prefer (build presets, test targets, extra checks). Hints never replace or narrow what check runs. If the repo can build on Windows, the plan also writes `windows: no|win64|win32|both — <reason>`, judged from the change: `win64` when the change affects code that compiles on Windows, `win32` or `both` only when it touches 32-bit-specific code or packaging. It adds `windows-only: yes — <reason>` when the change cannot affect the other platforms. A missing line means `no`. Save the result in the job's `windows` as `targets` (`no` is `[]`, `both` is `["win64", "win32"]`) and `only`. If the work is too large for one PR, the plan splits it into issues. For each task, create an issue with `gh issue create -R <host>/<owner>/<name>`, add it as a sub-issue with `gh api --hostname <host> repos/<owner>/<name>/issues/<number>/sub_issues --method POST -F sub_issue_id=<childId>` (read `<childId>` from `gh api ... issues/<childNumber> --jq .id`), and add `blocked_by` dependencies for each task it depends on with `gh api --hostname <host> repos/<owner>/<name>/issues/<task>/dependencies/blocked_by --method POST -F issue_id=<dependencyId>`. Create a job for each task with `status: queued`, the same `repo`, `parent: KEY`, and the spec as context. Set its `key` to `<owner>/<name>#<childNumber>`, `id` to `<name>-<childNumber>`, `slug` to `id` plus a short title slug, and derive `owner`, `name`, `number`, `branch`, `worktree` and `base` as intake does. Copy the parent's `models` overrides and resolve `resolvedModels` as intake does. Add each `slug` to `jobs.json`. The current job keeps the first task. Post the plan text as an issue comment, listing any new issues.

**Implement.** If the worktree does not exist, bring `<base>` up to date: `git -C <repo> fetch origin <base>`, then, if a local `<base>` exists, fast-forward it to `origin/<base>` (`git -C <repo> merge --ff-only origin/<base>` if it is checked out, otherwise `git -C <repo> fetch origin <base>:<base>`). If the fetch fails or `<base>` cannot fast-forward, stop with needs-human. Add `.worktrees/` to `.git/info/exclude`, then `git worktree add --no-track .worktrees/SLUG -b SLUG <base>` (use `origin/<base>` if there is no local `<base>`). `--no-track` keeps the new branch from tracking the base branch. Subagent working in the worktree. It follows `plan.md`, with `spec.md` as the source of truth for the goal, scope, and acceptance criteria. If the plan and the spec disagree, the spec wins; the subagent notes the conflict in its final message. It also follows the latest `check-rN.md`, or every change request in the latest round's `review-r*.md` files and `review-notes-rN.md` if this is a retry, or the fix items in the latest `peer-review-rN.md` during rework. It loads `tdd` and `ponytail`, and works test-first: for each behavior, look for an existing test that covers it. If one exists, use it (extend it if the behavior changed) instead of writing a duplicate. Otherwise write one failing test. Run only that test to see it fail, then write the smallest change that makes it pass. Before committing, it loads `deslop` and cleans the diff. It commits on the job branch. This is the only build step. Brief it explicitly: "Run only the tests you are writing, and only to see them fail and pass. Do not run the full suite, lint, format, or the plan's verify hints. The check step does that." If a test cannot run in the worktree (for example, the code only builds on Windows), it writes the test, skips the red step, and says so in its final message. On a check retry, add: "Fix only the findings in `check-rN.md`. Do not fix lint issues outside the diff."

**Check.** Subagent. Before launching it, append `{build: null, lint: null, tests: null, verdict: null, notes: {}}` to `checks` in `state.json` so the dashboard shows the round as pending. Tell the subagent that this entry already exists and that it updates `checks[-1]` only. It must never append to `checks`. Brief it to load `check` in non-interactive mode and run it in the worktree, with the verify hints from `plan.md` as preferred commands and extra checks, and the job's Windows targets (see Windows build). It writes the report to `check-rN.md`, where N counts up across the job and is never reset. It updates `checks[-1]` as each part finishes, setting the part's result and note and leaving the other fields alone; until a part is finished, it leaves it `null` and puts partial results in `notes`. Lint runs and is recorded first: tell the subagent explicitly not to start any build, test, or Windows build (including `windows-build`, which it runs itself as part of check, never as a separate step) until lint has finished and its result is in `checks[-1]`. When done, it fills in the rest of the entry as `{build, lint, tests, verdict, notes}`, with each result in lowercase and `notes` holding a short reason per part for the dashboard tooltip. On `FAIL`, increment `checkRetries` and go back to implement. At 3 failures, stop with needs-human. On `BLOCKED` (an environment problem, or no commands found), stop with needs-human without incrementing `checkRetries`.

**Windows build** (part of check, when the job's `windows.targets` is not empty). Brief the check subagent with the targets, whether `windows.only` is set (with the plan's reason), and the `windows-build` arguments: `--id SLUG --round N --log ~/.free-factory/jobs/SLUG/windows-rN-<target>.log`, with the job's `repo` and `branch`.

**Review.** Three parallel subagents load `review`, each with one focus: `correctness`, `security`, and `maintainability`. Brief them to use `spec.md` as the requirements instead of the PR description, to skip the skill's ticket-context step, to name CI checks Actions runs, and to write their findings to `review-rN-<focus>.md` ending in `PASS` or `FAIL` rather than posting a review to GitHub. They review `git diff <base>...HEAD` against `spec.md`. Fill in each chip as its verdict lands, writing the verdict to `state.json` in lowercase (`pass` or `fail`); the dashboard only colours lowercase values, so normalise any uppercase verdict a reviewer writes. Round numbers keep counting up across the job (`reviews` is never cleared), but the limit counts only rounds since `reviewStart`.

A round is **clean** when no review contains a change request. A change request is any finding that asks for a change to the code, tests, comments or config, at any severity: nits and optional suggestions included. Remarks don't count: observations, notes, praise, "fine as is", "worth knowing", and risks that only a real run can confirm. A remark never makes a round unclean, even if a reviewer marked its review `FAIL` because of it. Brief each reviewer to label every finding as **Change request** or **Remark**. Every change request gets addressed. Before going back to implement, read each one against `spec.md` and `plan.md`. If it contradicts either, is out of `spec.md` scope, or the reviewers ask for conflicting things, ask the human in this session and record the answer in `review-notes-rN.md`. If the user leaves without answering, stop with needs-human. Brief implement to fix every remaining change request from the round's `review-r*.md` files, together with the answers.

If the first round of a pass is not clean, go back to implement (check runs again). If the second round is not clean, stop with needs-human and list the open change requests. After a clean round, go to peer review, or to **Rework push** if `peerRound` > 0.

**Peer review.** Ask the human first if **any** of these is true: the diff touches auth, secrets, CI, or infrastructure that `spec.md` does not put in scope (an issue whose scope is to change CI, for example, doesn't trigger on its CI files), the diff is over 150 changed lines excluding unit test files (count with `git diff --numstat <base>...HEAD`, skipping test paths such as `test/`, `tests/`, `__tests__/`, `*_test.*`, `*.test.*`, `*.spec.*`, `*Test.java`, `*Tests.cs`), or `spec.md` has open questions. To ask, stop with needs-human and name the trigger. Otherwise, load `pr` and write `pr.md`. Brief it with the issue URL `https://<host>/<owner>/<name>/issues/<number>` and the link phrasing `Implements [owner/repo#123](<url>).` or `Part of [...]`, instead of the skill's default ticket-link source. Ask the user who should review the PR with the question tool. Offer the reviewers last used for this repo from `config.json` `reviewers[repo]` as one option, labelled by name, e.g. "Jane Doe (jdoe123), John Smith (jsmith9) (default)"; the user can type others instead. Typed reviewers can be GitHub usernames or team slugs (`org/team`). Save the answer to `reviewers[repo]` as a list where each person is `{"login": "jdoe123", "name": "Jane Doe"}` and each team is a plain slug string. Fill `name` from the GitHub profile (`gh api --hostname <host> users/<login> --jq .name`), and ask the user if it is empty. Never refresh a stored name. Upgrade any legacy plain-login person entries the same way when they are used. Push the branch (see the push rule at the top), set `pushedAt`, run `gh pr create --base <base> --body-file pr.md --reviewer <logins and team slugs> --assignee @me`, and store the URL in `pr`. Swap the start label for the review label, ensuring labels exist as intake does. Then post an issue comment with the PR link. Start the CI poller (see CI). Set status to `in-peer-review`. The job waits until the user runs `rework` or `done`.

**Rework** (`/free-factory rework KEY ["notes"]`). Increment `peerRound`. Follow the Gather and Sort steps of `address-pr-comments`, judging scope against `spec.md` and `plan.md`, and write the sorted list to `peer-review-rN.md`, starting with the user's notes. Record the answers to ask-human items in the file. If the user leaves without answering, stop with needs-human. If the scope truly changed, suggest `respec`. Then take a concurrency slot (queue if none is free), set `reviewStart` to the next review round, and go to implement.

**Rework push.** No escalation gate, and do not ask for reviewers again. Follow the Push and reply step of `address-pr-comments` with the drafted replies from `peer-review-rN.md`, and set `pushedAt`. Do not comment on the issue. If it is closed, reopen it with `gh issue reopen` and swap to the review label. Start the CI poller again (see CI). Set status back to `in-peer-review` and clear `reason`. The job waits until the user runs `rework` or `done`.

**Auto rework** (started by done when the PR cannot merge). If `autoReworks` is already 2, stop with needs-human and set `reason` to "PR still unmergeable after 2 auto reworks". Otherwise increment `autoReworks` and `peerRound`, and write `peer-review-rN.md` with the single fix item "merge `origin/<base>` into the branch and resolve conflicts". Do not pull PR comments. Run `notify-send "free-factory: KEY" "PR not mergeable (<mergeStateStatus>), auto rework started"` and set `reason` to "auto rework: <mergeStateStatus>" (the dashboard shows it as a badge). Then take a concurrency slot (queue if none is free), set `reviewStart` to the next review round, and go to implement. Brief implement to `git fetch` and `git merge origin/<base>`, never rebase. The job then runs check, review, and rework push as usual, and waits in peer review for the user to run `done` again.

**Waiting.** Mark every wait on something the loop does not run itself, so the dashboard shows it. That means a GitHub Actions run, a local build or publish, a slow external job, or a person outside the session. Before starting the wait, set `reason` to "waiting on <what>" and write `state.json`; the dashboard shows an active job's `reason` as a "waiting" badge. Clear `reason` as the first step after the wait ends. Never leave a job `active` with an empty `reason` while a background process it started is still running. `needs-human` and the auto rework label keep their own `reason` text.

**CI.** After every push to the PR, write the new `pushedAt` to `state.json` first, then start `nohup python3 <this skill's directory>/ci-poll.py SLUG >/dev/null 2>&1 &`. It kills any earlier poller for the job, then checks the PR's latest commit on GitHub every 60 seconds. Only checks whose name matches the repo's `ciContextPattern` (case-insensitive regex) count. A pass on the head commit counts even if a later rerun of the same commit failed, and `ci.json` then gets the reason "passed earlier on this commit" and links the passing build. It writes `ci.json` as `{state, sha, url, checkedAt, reason?}`, where `state` is `passing`, `failing`, `running`, `none` (no matching check yet), `unknown` (GitHub unreachable, or no final result `ciTimeoutMinutes` after `pushedAt`), or `skipped` (the repo's pattern is `null`). It exits on `passing`, `failing`, `skipped`, or the timeout. The dashboard shows `ci.json` as an icon on peer-review and done cards, linked to the build. The foreman never polls or checks CI between the push and `done`; the poller runs on its own, and `done` reads `ci.json` once.

**PR sync.** If the job has a `pr`, run `gh pr view <pr> --json state,mergedAt,mergeCommit` and write GitHub's answer into `state.json`: `mergedAt` and `mergeSha` (`mergeCommit.oid`) when `MERGED`, both `null` otherwise. GitHub is the source of truth and overwrites what `state.json` held. If the state is `CLOSED` (closed without merge), stop with needs-human and set `reason` to "PR closed without merge".

**Done** (`/free-factory done KEY`). There is no override flag. Each step is safe to rerun; a stop after the merge resumes at the issue step. Steps 5 and 6 run once the job is done.
1. **Actions gate.** Skip if `mergedAt` is set. Run `python3 <this skill's directory>/ci-poll.py SLUG --once`. It reads the current result once, writes `ci.json`, and prints the state. Never wait for a running build. Continue on `passing` or `skipped`. Otherwise stop with needs-human and set `reason` to "Actions <state> on PR" (append `ci.json` `reason` if present). `running`, `none` and `unknown` count as a stop; the user reruns `done` once CI has passed.
2. **Merge.** Skip if `mergedAt` is set. Read `gh pr view <pr> --json reviewDecision,mergeable,mergeStateStatus`. If `reviewDecision` is not `APPROVED`, stop with needs-human and set `reason` to "PR not approved (<reviewDecision>)". If `mergeable` is `CONFLICTING` or `mergeStateStatus` is `BEHIND` or `DIRTY`, run **Auto rework** and stop here. If the status is still being computed (`UNKNOWN`), wait 10 seconds and read again, up to 3 times, then stop with needs-human. Otherwise run `gh pr merge <pr> --<mergeMethod> --delete-branch`. If it fails, stop with needs-human with the `gh` error as `reason`. Run PR sync to record `mergedAt` and `mergeSha`.
3. **Issue.** Ensure the labels exist as intake does, remove the start and review labels, add the done label, and check the issue's comments. If an identical `Merged <PR> as <short mergeSha> into <base>.` comment is absent, post it with `gh issue comment <number> -R <host>/<owner>/<name> --body <text>`. Then close the issue with `gh issue close <number> -R <host>/<owner>/<name>`. If a label command, the comment, or the close fails, stop with needs-human and set `reason` to "merged, issue close failed: <detail>".
4. **Finish.** If the repo can build on Windows, run the `windows-build` clean step with ID `SLUG` and the job's branch. Remove the worktree and the local branch. Update the repo's local `<base>` branch to `origin/<base>`: run `git -C <repo> fetch origin <base>`, then `git -C <repo> merge --ff-only origin/<base>` if `<base>` is checked out or `git -C <repo> fetch origin <base>:<base>` otherwise. If the fetch or fast-forward fails, stop with needs-human and set `reason` to "merged, base branch update failed: <detail>". Then set status to `done`. Docker runs in the worktree (builds, tests, generators) can leave root-owned files that `git worktree remove` and `rm` cannot delete. Never ask the user how to remove them and never leave the directory behind: delete it from a throwaway container, `docker run --rm -v "<repo>/.worktrees:/w" rockylinux:9 rm -rf /w/SLUG`, then run `git worktree prune`.
5. **Unblock.** Once the job is `done`, run `/free-factory unblock` without a KEY, so jobs that were waiting on this issue are released. It never overrides blockers.
6. **Next.** Once the job is `done`, run `/free-factory next` to start the next queued job.

**Diff.** `/free-factory diff KEY` only reads; it never changes `state.json`, the stage, or `sessions`. In the job's `repo`, pick the range: if `mergeSha` is set, use `mergeSha^1 mergeSha`; otherwise, if the branch exists, use `<base>...SLUG` (use `origin/<base>` if there is no local `<base>`); otherwise stop and say there is nothing to diff. Load `diff` and pass it that range.

## needs-human

Write `needs-human.md` with:
- **Why**: the trigger, in one sentence.
- **Evidence**: links to the latest `check-rN.md` or the `review-*.md` files with open change requests, with the key lines quoted. For a blocker stop, each open blocker's key, summary and status.
- **To unblock**: what the human should do, then `/free-factory resume KEY`. For a blocker stop: wait for or close the blockers, or override, then `/free-factory unblock KEY` instead of `resume`.

Set `status: needs-human` and use the one-line `reason` from **Why**.

`resume` runs the blocker gate first and stops again if the job is still blocked. Otherwise it deletes `needs-human.md`, sets status back to `active`, and continues:
- a blocker stop at intake continues intake from after the blocker gate
- a spec that is still in progress resumes with the subagent in `specSession`; if that session is gone, a new spec subagent resumes grilling from `spec-notes.md`
- a blocked check runs check again
- a check or review limit resets `checkRetries`, sets `reviewStart` to the next review round, then goes to implement
- a peer-review gate continues with peer review (asking for reviewers, then posting the PR)
- an unanswered rework asks the open ask-human items again, then continues the rework
- an Actions, approval, merge, or issue stop at done runs done again
- a "PR closed without merge" stop: the user reopens the PR first, or abandons the job with `/free-factory archive KEY`

`respec` runs a new spec subagent that grills again starting from the existing `spec.md`, clears the plan and reviews, then continues from plan.
