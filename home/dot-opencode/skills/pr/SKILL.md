---
name: pr
description: Describes how to write pull/merge requests. Use when asked to write or edit a pull request or merge request description. This skill is not relevant to commit messages.
---

# Pull Request + Merge Request Style Guide

## Overview

A good pull request description is a Markdown document that tells the story of the accompanying git diff. It is intended for human consumption and should use plain language, read clearly and be easy to follow.

## When to Use

Use this skill any time you are tasked with creating a pull request on GitHub. The output will be a markdown document that follows the style guide and meets the accompanying verification.

## Structure

A good pull request tells the story of the change and is intended to add color and context that is not or cannot be conveyed in the source code.

It should aim to be concise and use paragraphs and prose where appropriate rather than bullet points to improve readability and tell the story. Bullet points can be used for lists when semantically appropriate.

Code examples and diagrams (using mermaid) are preferred over prose to communicate your message.

It should use the following `##` section headers, in this order, with a short paragraph or two under each:

 1. `## Summary`: the problem the change solves and why. Reference issues, PRs or documents if relevant.
 2. `## Change`: how the change solves the problem, how the reader can manually verify it (e.g. a code example or a command to run locally), and any documentation or README changes that cover it.
 3. `## Tests`: the testing strategy.
 4. `## Blast Radius`: start with the risk in plain words as the first sentence, `Risk: low.`, `Risk: medium.` or `Risk: high.`, followed by a short reason. Then say what else could break or behave differently because of this change, such as other callers, features, platforms, data, deployments or users, and how a failure would show up. If the change is isolated, say so in one sentence and why.
 5. `## Follow-ups`: any follow up code changes required.

Summary, Change and Blast Radius are always present. Omit Tests and Follow-ups when not relevant. Do not add other headings.

If the work belongs to a ticket, say so in the first paragraph of the Summary and link to it. Use the ticket URL and phrasing supplied in the briefing. Without a briefing, take the Jira site from `site` in `~/.jira/config.json` (see the `jira` skill) and use `Implements [PROJ-123](https://<site>/browse/PROJ-123).` when the PR delivers the whole ticket, and `Part of [PROJ-123](...)` only when it delivers part of it. Name a parent ticket separately, e.g. `Implements [owner/repo#123](https://<host>/owner/repo/issues/123), part of [owner/repo#100](...).` Link every ticket key the description mentions, including follow-ups such as "a separate follow-up, [PROJ-130](...)". When a follow-up has no ticket yet, say so rather than leaving it vague. Find the ticket key in the branch name, the commit messages, or the task you were given. If there is no ticket, leave this out rather than inventing one.

## Style guide

It is important to follow these rules when writing a pull request description.

### At all times keep the use of language simple. Use plain English

**Good**: Clear

> We've updated the `readFile()` method to support streaming data so that the caller can read a file without buffering content into memory.

**Bad**: Verbose and technical jargon

> The `readFile()` function has an overload that when used returns a `ReadableStream()` object that emits chunks of `UInt8Array` type that can be used by the caller to stream bytes instead of base64 strings which are held in memory.

### Avoid technical terms or jargon

**Good**:

> The daemon now flushes pending writes before it tears down the mount.

**Bad**:

> The daemon now performs a synchronous fsync barrier against the underlying inode cache before invoking the FUSE unmount ioctl.

### Never use acronyms, always use the full word unless it's extremely common like API, RPC or HTTP

**Good:**

> We've updated the durable object (DO) to use RPC to reduce the time-to-first-byte (TTFB)

**Bad:**

> We've updated the DO to use RPC to reduce TTFB.

### Keep it high level

Describe what the code cannot. Architecture, design decisions, important trade-offs are the important details. Do not attempt to describe what the code is doing, the code itself can do that.

**Good:**

> This change extends the same call site to accept a name option. When set, the SDK provisions a named Cloudflare Tunnel under a zone the user controls and binds <name>.<zone> to the local port. Quick and named tunnels share the same entry point, the same TunnelInfo shape (now a discriminated union keyed on name), and the same destroy() semantics

**Bad:**

> This change extends `tunnels.ts` to update the `get()` method to accept a name option `{ name: "bill" }`. When set, the SDK provisions a named Cloudflare Tunnel via `cloudflared` running via `Bun.spawn()` under a zone the user controls and binds <name>.<zone> to the local port. Quick and named tunnels share the same entry point `sandbox.tunnels`, the same `TunnelInfo` shape (now a discriminated union keyed on name `NamedTunnelInfo | QuickTunnelInfo`), and the same destroy() semantics.

### Use American English spelling at all times

e.g. color instead of colour.

### Never refer to agent conversations or chat history when writing plans, documentation or commit/pull requests

**Good:**

> Further work will be required to update the remaining file methods to support streaming data.

**Bad:**

> Streaming in `writeFile()` will be implemented as part of the P2 plan to update the remaining methods.

### Never reference local files or documents that are not contained within the commit history in the repository

**Good:**

> Further work will be required to update the remaining file methods to support streaming data.

**Bad:**

> The plan for the `writeFile()` changes as detailed in P2 in PLAN.md

# Markdown

Format the pull request using Github flavored markdown, do not use hard line breaks. Use US English spelling.

 - Use code fences to wrap class, variable names etc when referencing code.
 - Use `<detail>` elements to hide verbose code examples or log output.

## Anti-Patterns to Avoid

| Anti-Pattern                            | Problem                                                                                             | Fix                                                                                                           |
| --------------------------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Including lists of code changes         | The description is always accompanied by a diff there is no need to include a list of file changes. | Remove the list and include any relevant filenames as part of the implementation overview.                    |
| Extra headings                          | Makes the description overly verbose. It is intended to be short and concise.                       | Use only the headers listed in Structure. Fold anything else into those sections.                             |
| Referencing agent conversation or files | The reviewer has no context about these conversations so they are irrelevant.                       | Ensure the context is covered in the pull request and the text is comprehensible on it's own.                 |

## Verification

After completing any pull request description:

Review the content and ask "can this be shorter?". Then make it shorter. Do this twice. Use code blocks and diagrams where appropriate to simplify prose.

Finally, ensure the folowing requirements are met:

 - [ ] The ticket, if there is one, is linked in the first paragraph of the Summary.
 - [ ] Code braces are used to wrap code e.g. `req.fetch()` or `MyClass`.
 - [ ] The only headings are `## Summary`, `## Change`, `## Tests`, `## Blast Radius` and `## Follow-ups`, in that order, with Summary, Change and Blast Radius present.
 - [ ] There are no lists of file changes in the document.
 - [ ] There are no references to agent conversation or files in the document.
 - [ ] There are no references to files that are not part of the git history.
 - [ ] The Blast Radius section opens with `Risk: low.`, `Risk: medium.` or `Risk: high.`.
 - [ ] The blast radius is stated, based on the code that uses the changed behavior, not guessed.
 - [ ] There are no empty sections, or paragraphs that say nothing useful e.g. "There are no documentation changes"
