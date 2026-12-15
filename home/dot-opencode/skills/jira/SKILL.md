---
name: jira
description: Read and update Jira tickets through the Atlassian MCP server. Use when a task needs to fetch an issue, comment, create or link issues, or change status.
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

If the MCP server is unavailable, stop and tell the user to run `opencode mcp auth atlassian`. Do not fall back to scraping or other tools.
