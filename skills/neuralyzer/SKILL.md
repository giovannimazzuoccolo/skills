---
name: neuralyzer
description: Use when the user explicitly invokes /neuralyzer, $neuralyzer, @neuralyzer, or /skill:neuralyzer to erase conversational noise and restart a supported coding harness with a clean, verified project memory.
disable-model-invocation: true
metadata:
  opencode/autoinvoke: false
---

# Neuralyzer

Forget what happened. Remember what matters. Believe this is where we started.

Neuralyzer replaces the active conversation with a fresh harness session seeded only by a concise memory of current project reality. It does not merely summarize the chat, and it never pretends a reset occurred.

## Supported harnesses

- Claude Code: `/neuralyzer`
- Codex: `$neuralyzer`
- OpenCode: `@neuralyzer`
- Pi: `/skill:neuralyzer`

The harness must have been launched through `scripts/neuralyzer run <harness>`. If `NEURALYZER_SUPERVISED` is not `1` or `NEURALYZER_STATE_DIR` is missing, preserve the memory in an OS temporary file and return `NEURALYZER_RESET_UNAVAILABLE` with the exact supervised launch command. Do not claim the context was erased.

## Non-negotiable guards

- If known background jobs, subagents, or tool calls are still active, return `NEURALYZER_BACKGROUND_WORK_ACTIVE` and do not arm a reset.
- Never modify project source files, Git state, global preferences, or session history.
- Never delete the original conversation.
- Never invent facts. Unknowns stay explicit.
- Never run builds, tests, package managers, generators, or project scripts during verification.

Allowed verification is limited to file reads/searches and read-only Git queries such as `git status`, `git diff`, `git log`, `git ls-files`, and `git show`.

## Procedure

1. **Confirm supervision.** Check `NEURALYZER_SUPERVISED=1`, `NEURALYZER_STATE_DIR`, `NEURALYZER_SESSION_ID`, `NEURALYZER_AGENT`, and `NEURALYZER_GENERATION`.
2. **Check for active work.** If work is still running, stop with `NEURALYZER_BACKGROUND_WORK_ACTIVE`.
3. **Extract current reality.** Identify the objective, implemented state, architecture, final decisions, constraints, open issues, next steps, and references.
4. **Verify load-bearing claims.** Use only the allowed read-only checks. Prefer evidence over conversation memory.
5. **Discard noise.** Drop failed approaches, abandoned ideas, repeated explanations, logs, temporary details, speculation, and anything easily rediscovered without interpretation.
6. **Write the new memory.** Use `references/memory-template.md`. Write as current fact, never as history.
7. **Validate and arm.** Pipe the memory into the bundled script. It writes `memory.md` atomically, validates it, and writes the reset request.

```bash
python3 <skill-dir>/scripts/neuralyzer request --memory - <<'MEMORY'
# Project Memory

## Objective
...
MEMORY
```

On Windows, use `py -3` instead of `python3`.

8. **End immediately.** If the command prints `NEURALYZER_ARMED`, run no more tools and end the turn. The supervisor performs the reset.

## Memory rules

The memory must:

- Be self-contained and concise.
- Describe current reality, not the path taken.
- Contain all eight required headings.
- Avoid phrases such as “earlier we discussed,” “previously the user decided,” or “in the previous conversation.”
- Never present discussed but unimplemented ideas as existing features.
- Keep the latest verified decision when older decisions conflict.
- Exclude secrets and credentials.
- Stay below 64 KiB.

## Failure behavior

- Invalid memory: fix the validation errors and try again.
- Unsupervised session: preserve memory and report `NEURALYZER_RESET_UNAVAILABLE`.
- Active background work: report `NEURALYZER_BACKGROUND_WORK_ACTIVE`.
- Unsupported harness: report `NEURALYZER_UNSUPPORTED_HARNESS`.
- Any other failure: report the exact error. Never imply that a reset succeeded.

The supervisor prints the flash banner only after a genuine fresh process has started:

```text
⚡ NEURALYZED — fresh session, clean memory
```
