---
name: triage
description: Triage a Jira ticket against the current repo. Investigates the code, tries to reproduce bugs, reaches a verdict (ready, needs-info, duplicate, too-big, won't-fix, cannot-reproduce), and comments on or closes the ticket after approval. Use for /triage or when asked to triage a ticket.
---

# Skill: triage

Input: a Jira key (`PROJ-123`) or a ticket URL. Parse out the key. The repo under investigation is the current working directory (`git rev-parse --show-toplevel`).

Load the `jira` skill for all Jira access.

## Steps

1. **Read the ticket.** Summary, description, type, status, comments, attachments, links, acceptance criteria.
2. **Check the repo matches.** If the ticket clearly concerns a different repo or component than the current directory, stop and tell the user. Do not investigate the wrong code.
3. **Search for duplicates.** JQL text search in the same project, including closed tickets, created in the last 12 months. Compare candidates by symptom and root cause, not just wording.
4. **Investigate the code.** Find the code involved, affected files, and the likely root cause or implementation area.
5. **Branch by type:**
   - **Bug:** check the report has steps, expected vs. actual, and environment. Attempt a reproduction (see below). Identify the root cause if possible.
   - **Story / Task:** check acceptance criteria are present and testable, scope is clear, and dependencies are known. Sketch the approach.
6. **Size it.** Estimate size and complexity, and note risks.
7. **Pick a verdict** (below).
8. **Draft the comment and action, show them to the user, and wait for approval.** Never write to Jira without an explicit OK.
9. **Apply** the approved action.

## Reproduction

Run reproduction attempts in a throwaway worktree so the user's checkout is untouched:

```
git worktree add .worktrees/triage-KEY <base>   # base: develop if it exists, else main
```

Add `.worktrees/` to `.git/info/exclude` if missing. Build, run tests, or write a scratch script or test there. Remove the worktree when done (`git worktree remove --force .worktrees/triage-KEY`).

**Cannot-reproduce** requires an actual attempt that ran and did not show the bug. If nothing could be run (missing environment, data, or credentials), the result is inconclusive and the verdict falls back to **needs-info**.

## Verdicts and actions

| Verdict | Comment | Jira action |
|---|---|---|
| ready | Full assessment | None. Status unchanged. |
| needs-info | Full assessment plus specific questions | None. Status unchanged. |
| too-big | Full assessment plus a proposed split | None. Do not create child tickets. |
| duplicate | Full assessment, naming the original | Link with `Duplicates` to the original, then close (resolution: Duplicate) |
| won't-fix | Full assessment with the reason | Close (resolution: Won't Do) |
| cannot-reproduce | Full assessment with what was tried | Close (resolution: Cannot Reproduce) |

**Closing:** use `getTransitionsForJiraIssue` and pick the transition named Done or Closed. Set the resolution in `fields` if the transition requires or allows it. If there is no matching transition, stop and tell the user. Do not guess.

## Comment

Every comment is the full detail; there is no local report file. Structure:

```
**Triage: <verdict>**

**Summary** - one or two sentences.

**Findings**
- Affected code: `path/file.ext` (functions, lines)
- Root cause / implementation area
- Reproduction: what was run and the result (bugs)
- Possible duplicates considered

**Size and risk** - estimate and notable risks.

**Next steps** - questions to answer, proposed split, or approach.
```

Omit sections that don't apply. Follow the `jira` skill's rule: write as the user, with no agent or AI labels.
