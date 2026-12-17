---
name: address-pr-comments
description: Work through review comments on a pull request: sort them into fixes, replies, and questions for the user, make the fixes, push, and post replies. Use when a PR has review feedback to address.
---

# Skill: address-pr-comments

Input: a PR (URL or number, from the current repo if none is given), and optional notes from the user. Work on the PR's head branch.

## Gather

Pull every unresolved review thread and comment: `gh pr view <pr> --comments` for conversation comments, and `gh api repos/<owner>/<repo>/pulls/<n>/comments` for inline review comments. Skip resolved threads and comments already answered by a later commit or reply. Put the user's notes first; they count as fix items.

## Sort

Sort each comment as **fix**, **reply**, or **ask human**:
- **Fix**: every requested change, including nits and optional suggestions.
- **Reply**: only a question that asks for no change, a remark that needs no action, or a comment the change already handles. Draft the reply. Never use a reply to decline a requested change.
- **Ask human**: a comment that contradicts the ticket or agreed plan, is out of scope, goes against a decision already made, conflicts with another comment, or is ambiguous. Treat anything uncertain as ask human.

Show the user the sorted list, with each comment's author, location, and a one-line summary. Ask about every ask-human item, then move each answer into fix or reply. If the scope truly changed, say so before fixing anything.

## Fix

Make every fix on the PR branch, with the user's answers. Load `tdd` for behavior changes and `deslop` before committing. Run `check` before pushing.

## Push and reply

Push to the same branch with an explicit destination (`git push origin <branch>:<branch>`), never a force-push. Post one PR comment summarising what changed. Then post each drafted reply on its own thread (`gh api repos/<owner>/<repo>/pulls/<n>/comments/<id>/replies` for inline threads). Load `unslop` before writing either. Do not resolve threads; the reviewer does that.
