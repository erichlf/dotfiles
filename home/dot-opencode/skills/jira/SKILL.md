---
name: jira
description: Read and update Jira tickets through the Atlassian MCP server. Use when a task needs to fetch an issue, comment, create or link issues, change status or walk a status path, check blockers, or read a triage verdict.
---

# Skill: jira

Jira is reached through the `atlassian` MCP server (`https://mcp.atlassian.com/v2/mcp`, OAuth, no API token). Its tools are prefixed `atlassian_`.

## Setup (once)

```
opencode mcp auth atlassian   # browser login
opencode mcp list             # should show "atlassian ✓"
```

Read `~/.jira/config.json`. It holds the Jira site and is not part of the dotfiles repo:

```json
{"site": "<name>.atlassian.net"}
```

If the file is missing or lacks `site`, ask the user for it, then create `~/.jira/` and write the file. Ticket links are `https://<site>/browse/<KEY>`.

The first call in a session needs the `cloudId`: call `getAccessibleAtlassianResources` and pick the site that matches `site`.

## Operations

| Need | Tool |
|---|---|
| Read a ticket | `getJiraIssue` (issueIdOrKey) |
| Comment | `addCommentToJiraIssue` (body is markdown; post text, never attach files) |
| Create a ticket | `createJiraIssue` (same project as the parent, issue type `Task`) |
| Link tickets | `createIssueLink` (type `Relates`, or `Blocks` when order matters) |
| Change status | `getTransitionsForJiraIssue`, then `transitionJiraIssue` with the id whose name matches. Pass any required transition-screen fields, such as a reviewer, in `fields`. |

Write comments as the user would. Do not label or sign them as coming from the factory, an agent, or AI (no "Factory:" prefixes, "posted by" footers, or bot emoji).

## Moving along a status path

To move a ticket to a target status through a path of statuses (e.g. `In Development` → `Code review` → `Resolved`), start from the ticket's current status on that path. Never move a ticket backwards: if it is already at the target, or its status category is Done, do nothing. For each hop, pick the one transition whose target status is the next status on the path. If none or more than one matches, or the ticket's status is not on the path, stop and tell the user. Stop after 5 hops.

Fill required fields on a hop:
- Reviewer: the reviewers' Jira account IDs. Ask the user if a match is unclear.
- Resolution: `Done`.
- Security Related: `No`, unless the change is security related; then ask.
- QA instructions, whenever a hop lands in `In QA`: a short note for QA, drafted from the acceptance criteria and the diff. If the change needs no manual testing (for example it only touches build settings and CI passed), say what changed and that CI already passed instead of listing steps. Get the user's approval of the exact text before the hop. Put it in the QA instructions field (match the name case-insensitively, e.g. "QA Instructions" or "QA Directions"): on the transition if its screen has the field, otherwise edit the issue right after the hop. Never post QA instructions as a comment.
- Release notes, whenever a hop lands in `In QA`: a note for end users, drafted from the acceptance criteria and the diff. Decide whether the change matters to end users. If it does, write one or two plain-language sentences on what changed for them, with no jargon, ticket keys, or internal names. If it does not, start with "N/A" followed by a short description of the change, e.g. "N/A - CI config only". Use plain prose only: no images, tables, code blocks, headings, links, or lists. Show it with the QA instructions so the user approves the exact text of both, and may flip the relevance call. Put it in the release notes field (match the name case-insensitively): on the transition if its screen has the field, otherwise edit the issue right after the hop. If the ticket has no such field, stop and tell the user. Never post release notes as a comment.

If any other field is required, or it is unclear what to fill, stop and tell the user.

## Blockers

Read `fields.issuelinks` from the full issue view. A caller gives the blocking link types as `{"name", "direction"}`; the default is `Blockers` and `Blocks` inward and `Requirement` outward. `inward` means the other issue is the `inwardIssue` ("is blocked by"), `outward` means it is the `outwardIssue` ("requires"). A blocker is open if its status category is not Done. Parent and subtask relations never count. Report each open blocker's key, summary, status, and assignee.

## Triage

A ticket needs triage if its issue type is `Bug`, or any of its `future` or `active` sprints has "triage" in its name (case-insensitive). Find the Sprint field by its name "Sprint" in the full issue view; the ID varies by site. A triage comment starts with `**Triage: <verdict>**`, and the latest one counts. A `ready` verdict wins over a triage sprint. Report any human comments posted after that verdict along with it.

If the MCP server is unavailable, stop and tell the user to run `opencode mcp auth atlassian`. Do not fall back to scraping or other tools.
