# 🧠⚡ Neuralyzer

Forget the conversation. Keep the context that matters.

Neuralyzer is a Men in Black–inspired Agent Skill that genuinely restarts a supported coding harness with a clean, verified project memory.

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

1. The skill extracts current project reality.
2. It verifies important claims with read-only checks.
3. It writes a clean memory using the eight-section template.
4. It validates the memory and arms the supervisor.
5. The supervisor gracefully stops the old harness process.
6. A fresh harness starts with only the memory-file prompt.

```text
⚡ NEURALYZED — fresh session, clean memory
```

## Safety

- Original session history is preserved.
- Project files are never modified.
- Active background work blocks reset.
- Unsupervised sessions return `NEURALYZER_RESET_UNAVAILABLE`.
- Unsupported harnesses return `NEURALYZER_UNSUPPORTED_HARNESS`.
- Memory never passes through command-line arguments.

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
