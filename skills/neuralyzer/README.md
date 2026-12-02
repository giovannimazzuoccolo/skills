# 🧠⚡ Neuralyzer

Forget the conversation. Keep the context that matters.

<img src="https://media.giphy.com/media/R7m04yMaGWVeE/giphy.gif" alt="Men in Black neuralyzer" width="420">

Neuralyzer is a Men in Black–inspired Agent Skill. It automatically builds a replacement project memory, lets you review and edit it, and performs a genuine session restart only after you confirm the exact memory.

This is not conversation compaction. The old session is terminated only after approval, and the fresh agent starts with only the approved memory.

## Install

```bash
npx skills add giovannimazzuoccolo/skills --skill neuralyzer -a claude-code -a codex -a opencode -a pi -g
```

Requires Python 3.10 or newer.

## Start a supervised session

Neuralyzer must supervise the harness process so it can perform a real reset.

```bash
# Claude Code
~/.claude/skills/neuralyzer/scripts/neuralyzer run claude

# Codex
~/.agents/skills/neuralyzer/scripts/neuralyzer run codex

# OpenCode
~/.config/opencode/skills/neuralyzer/scripts/neuralyzer run opencode

# Pi
~/.agents/skills/neuralyzer/scripts/neuralyzer run pi
```

Optional model selection:

```bash
~/.agents/skills/neuralyzer/scripts/neuralyzer run codex --model gpt-5
```

Only `--model` is accepted. Resume, remote, and non-interactive modes are rejected.

On Windows, invoke the script with `py -3` if needed.

## Invoke

- Claude Code: `/neuralyzer`
- Codex: `$neuralyzer`
- OpenCode: `@neuralyzer`
- Pi: `/skill:neuralyzer`

## What happens

1. **Analyse:** the skill inspects the conversation and project using read-only checks.
2. **Construct:** it automatically writes a complete eight-section replacement memory.
3. **Propose:** it saves the draft without resetting anything.
4. **Review:** it shows you the complete memory and asks for explicit approval or edits.
5. **Revise:** if you ask for changes, it updates the proposal and presents it again.
6. **Confirm:** only your explicit approval of the exact draft arms the reset.
7. **Flash:** the supervisor gracefully terminates the old harness and starts a fresh one.
8. **Rebirth:** the new agent reads only the approved memory file.

```text
⚡ NEURALYZED — fresh session, clean memory
```

You can cancel at any point before approval. The old session stays running and the draft is removed.

## Manual draft commands

The skill normally runs these for you:

```bash
# Save a proposal without resetting
neuralyzer propose --memory ./memory.md

# Approve the exact draft and arm the reset
neuralyzer approve --draft <draft-id>

# Cancel without touching the current session
neuralyzer cancel --draft <draft-id>
```

## Safety

- Original session history is preserved.
- Project files are never modified.
- Active background work blocks reset.
- Approval is mandatory; proposals never reset automatically.
- Unsupervised sessions preserve a draft in the OS temporary directory but return `NEURALYZER_RESET_UNAVAILABLE` on approval.
- Unsupported harnesses return `NEURALYZER_UNSUPPORTED_HARNESS`.
- Memory never passes through command-line arguments.
- Failed resets preserve the draft and approved snapshot.

## Layout

```text
neuralyzer/
├── SKILL.md
├── README.md
├── agents/
│   └── openai.yaml
├── scripts/
│   └── neuralyzer
└── references/
    └── memory-template.md
```
