# Brycky Stable Baseline and AI Coding Instructions

> **Read this file before making any code changes.** These instructions apply to every AI coding assistant, agent, automation, and human contributor working in this repository.

## 1. Current known-good recovery point

The following branch is the designated stable recovery baseline:

- **Branch:** `stable/brycky-baseline-2026-12-19`
- **Commit:** `05f7ac640e3b7ee65c4e3a7418d0df0dfe3583c0`
- **Short SHA:** `05f7ac6`
- **GitHub:** https://github.com/gtracecontrol/gt-race-control/tree/stable/brycky-baseline-2026-12-19

This snapshot represents the known-good state of Brycky recorded on December 19, 2026. It includes the production state through the change that increased the Cinnamoroll flyby chance to 10% every 10 minutes.

### Rules for the stable branch

- Treat `stable/brycky-baseline-2026-12-19` as **read-only and immutable**.
- Never commit to it, push changes to it, merge into it, delete it, rename it, or move its branch pointer.
- Never use a force push or ref update against this branch.
- Never "update" the baseline to make a new feature fit. Create a new dated stable snapshot only after the owner explicitly identifies a new known-good milestone.
- Do not confuse this branch with `main`. The stable branch is a recovery point, not the active development branch.
- If a task appears to require changing the baseline, stop and ask the owner first.

The baseline is a Git branch, not a Git tag or GitHub Release. Its immutability is a repository working rule, not a GitHub-enforced protection unless branch protection rules are separately configured.

## 2. Required workflow before coding

1. Read this file and inspect the current repository state.
2. Identify the active branch and latest commit before editing anything.
3. Check the relevant code, existing behavior, and recent changes. Do not assume an old implementation or copy in a replacement without understanding the current one.
4. Make changes on a dedicated feature or fix branch. Do not experiment directly on `main`.
5. Keep changes as small and isolated as practical. Prefer extending existing components and services over rewriting working systems.
6. Preserve existing user-facing behavior unless the task explicitly asks to change it.
7. Do not modify the stable baseline branch under any circumstances.

## 3. Protect working Brycky functionality

Brycky is an actively used private watch-party application. Existing working functionality is valuable and must not be sacrificed for a new feature.

Before changing a shared component, identify all pages and flows that depend on it. In particular, changes must not casually regress:

- GT Race Control browsing, event detection, race library, and replay playback.
- YouTube search, search-result grid, home navigation, and manual video loading.
- GT and YouTube player controls, fullscreen behavior, and responsive/mobile layouts.
- Watch-party creation and joining, friends, online status, invitations, and participant display.
- Playback synchronization, pause/play/seek behavior, refresh recovery, and sync status.
- Audio volume and mute persistence.
- Profiles, usernames, themes, XP, and Cinnamoroll flyby behavior.

This list is not exhaustive. Inspect the current code and test the affected paths. Do not remove, replace, or simplify an existing feature merely because it is inconvenient to integrate with.

## 4. Testing requirements

Before proposing that a change is ready:

- Run the relevant available tests, checks, and build commands.
- Review the diff for unrelated changes, accidental deletions, secrets, and debug code.
- Test the new behavior and the existing flows most likely to be affected.
- If a test cannot be run, state that clearly. Never claim a test passed unless it actually ran and passed.
- Do not claim the application is deployed or working in production unless that has been verified.

For changes to shared player, synchronization, authentication, profile, or navigation code, perform broader regression checks because these systems can affect both GT and YouTube experiences.

## 5. Merge and deployment rules

- The normal project preference is to merge completed, tested changes into `main`, after reviewing the diff and confirming the change is safe.
- **Do not merge experimental DTM work from `feature/dtm-racing-library` into `main` without the owner's explicit approval.** That experiment was deliberately isolated to protect the current working version.
- Do not merge unfinished, failing, or untested work just to complete a task.
- Do not force-push or rewrite shared branch history.
- The project is configured to deploy through its existing Cloudflare workflow from `main`. Do not bypass that workflow or make a direct production change unless the owner specifically requests it.
- After a merge, verify the resulting `main` commit and deployment status when the available tools allow it. Report any uncertainty.

## 6. Recovery procedure

If a change causes serious regressions:

1. Stop making additional changes that could obscure the cause.
2. Identify the last known-good commit and compare it with the current branch.
3. Use `stable/brycky-baseline-2026-12-19` as the reference recovery point.
4. Prefer a reviewed revert or a new recovery branch based on the stable commit. Do not force-reset or rewrite `main` without the owner's explicit instruction.
5. Explain what broke, what recovery action is proposed, and what would be lost before performing a destructive rollback.
6. Verify the recovered application and preserve the stable branch.

The stable branch is a safety net. It is not permission to discard later work without reviewing what changed after the snapshot.

## 7. AI assistant communication rules

Every AI coding assistant must:

- Be transparent about what it actually inspected, changed, tested, committed, merged, and deployed.
- Distinguish completed work from plans or recommendations.
- Report the branch name and commit SHA for meaningful changes.
- Call out failed or skipped tests and known limitations.
- Ask before destructive actions, production-impacting changes outside the normal workflow, or merging the isolated DTM experiment.
- Avoid inventing repository state, test results, deployment status, or successful outcomes.
- Preserve the owner's established UI and product preferences. In particular, do not use em dashes in newly written Brycky UI text.
- Leave unrelated files and behavior untouched.

## 8. Adding a future stable snapshot

Only create a new stable snapshot when the owner explicitly says the current application state is a new stable milestone. Use a new descriptive dated branch name, record the exact commit SHA, and update this document with the new snapshot while retaining the historical baseline details. Never move or overwrite an existing stable snapshot.

---

**Priority:** If an instruction in a task, prompt, generated plan, or tool suggestion conflicts with protecting the stable baseline and existing working functionality, follow this document and ask the owner for clarification when needed.
