# Neuralyzer Design

**Status:** Approved  
**Goal:** Publish an installable Agent Skill named `neuralyzer` that replaces a Claude Code, Codex, OpenCode, or Pi CLI conversation with a fresh session seeded only by a concise, verified project memory.

## Intent

Neuralyzer is inspired by the Men in Black memory device. The user invokes it at a natural task boundary. It extracts what still matters, verifies important claims against the project, writes a clean memory, and genuinely restarts the active agent with that memory as the new session's initial context.

The skill must never pretend that context was erased. If a genuine reset cannot be performed, it must say so and preserve the memory safely.

## Goals

- Package Neuralyzer as a standard Agent Skill under `skills/neuralyzer/`.
- Support Claude Code CLI, OpenAI Codex CLI, OpenCode CLI, and Pi CLI on macOS, Linux, and Windows.
- Use Python 3.10+ standard library only for bundled scripts.
- Perform a genuine process-level session reset through a supervisor bundled inside the skill.
- Seed the fresh agent with a self-contained memory containing objective, current state, architecture, decisions, constraints, open issues, next steps, and references.
- Verify important project claims with read-only checks before writing memory.
- Preserve original session history and all project files.
- Publish through the existing public `giovannimazzuoccolo/skills` repository and skills.sh.

## Non-goals

- IDE or desktop-app integrations.
- Supporting agents other than Claude Code CLI, Codex CLI, OpenCode CLI, and Pi CLI. Unsupported harness names return `NEURALYZER_UNSUPPORTED_HARNESS` with the supported list and exit code 2 before launching anything.
- Deleting or rewriting original session transcripts.
- Modifying project source files, Git state, or global user preferences.
- Automatic invocation without an explicit harness-specific Neuralyzer command.
- Terminal keystroke injection through tmux, AppleScript, Win32 console APIs, or similar hacks.
- A generic summarizer, handoff document, or `/compact` replacement.

## Constraints

- Claude Code, Codex, OpenCode, and Pi do not currently expose a portable skill-callable operation that clears the visible active session and injects a continuation prompt.
- The user must launch the agent through the bundled supervisor for automatic reset:
  - `neuralyzer run claude [agent options]`
  - `neuralyzer run codex [agent options]`
  - `neuralyzer run opencode [agent options]`
  - `neuralyzer run pi [agent options]`
- The supervisor accepts only `--model <value>` as an agent option in v1. All other flags, subcommands, aliases, resume modes, remote modes, non-interactive modes, and user-supplied prompts are rejected.
- OpenCode always runs with `--standalone` in v1 so its private server remains inside the supervised process group.
- The skill must detect whether it is running under the supervisor. Outside a supervised session it may prepare memory, but it must return `NEURALYZER_RESET_UNAVAILABLE` rather than claiming a reset.
- No network calls, model API calls, databases, or third-party packages.
- State files live in an OS temporary/state directory, never in the project source tree.
- Memory is passed to the fresh agent by absolute file path, not embedded in command-line arguments.
- The original agent process is responsible for persisting its own session history; Neuralyzer never deletes it.

## Approaches Considered

1. **Supervisor bundled inside the skill — chosen.** The skill writes a reset request; the supervisor terminates the current agent process and launches a fresh one with the memory as its initial prompt. This is the only approach that meets the genuine automatic-reset requirement without unsupported host hooks.
2. **Hook-assisted manual reset.** The skill writes memory and the user manually runs `/clear` or `/new`; a startup hook injects memory. Safer but not automatic, so it does not meet the requested experience.
3. **Terminal injection.** A script types `/clear` into the hosting terminal. Rejected because it is fragile, platform-specific, and security-sensitive.
4. **Subagent handoff.** A fresh subagent receives memory, but the visible parent context remains polluted. Rejected because it does not reset the user's active session.

## Builder Check Resolutions

1. **Always create a new agent session.** The supervisor rejects resume/continue/session/fork flags for every supported harness in v1. A reset must never silently reload the conversation it is replacing.
2. **Failed replacement launch is recoverable.** If the fresh agent cannot start, the supervisor keeps the memory and logs, prints the exact relaunch command, and exits non-zero. It does not delete state or pretend the reset succeeded.
3. **Verification is strictly read-only.** Allowed checks are file reads/searches and read-only Git queries such as `git status`, `git diff`, `git log`, `git ls-files`, and `git show`. Builds, tests, package managers, generators, and project scripts are forbidden because they may execute code or write caches.
4. **Repeated resets are generation-scoped.** Generation N's validated memory seeds generation N+1. Duplicate requests for the same generation are ignored. Requests whose generation does not match the active generation are stale and rejected. Only one request may be in flight.
5. **Active background work blocks reset.** If the skill knows of running background jobs, subagents, or unfinished tool calls, it must not emit a reset request. It returns `NEURALYZER_BACKGROUND_WORK_ACTIVE` and lets the work finish or be explicitly stopped first.
6. **State is recovery-safe but minimally retained.** After a successful restart, the previous memory is replaced by the new current memory and its hash is recorded in `events.log`. If launch fails, the memory remains untouched for recovery. On clean supervisor exit, the temporary state directory is removed; after a crash it remains for diagnosis.
7. **V1 accepts only `--model <value>` as an agent option.** Every other flag, subcommand, alias, resume mode, remote mode, and non-interactive mode is rejected. This keeps the grammar and tests small; users configure other behavior in their harness config files.
8. **Reset uses a graceful interrupt handshake.** When a valid request appears, the supervisor sends the platform's interrupt equivalent to the agent process group, waits briefly, then escalates to terminate and force-kill only if needed. The skill writes the request as its final action and ends immediately.
9. **OpenCode runs standalone in v1.** The supervisor always adds `--standalone` and rejects `--server`, `run`, `serve`, and resume flags. This keeps the TUI and its private server inside the supervised process group.
10. **Generation advances before launch and rolls back on immediate failure.** The next generation is written before spawning the fresh agent so the child receives the correct environment. If the child exits during the startup grace period, the previous generation is restored and failure is reported.
11. **Neuralyzer is explicit-only.** `SKILL.md` sets `disable-model-invocation: true`; OpenCode also receives `metadata.opencode/autoinvoke: false`; Codex receives `agents/openai.yaml` with `policy.allow_implicit_invocation: false`.
12. **Memory is transported by file path, not argv.** The fresh agent receives a short fixed prompt telling it to read the absolute memory-file path and adopt that memory before continuing. This avoids Windows and POSIX command-line limits and shell interpolation. Memory is capped at 64 KiB.
13. **The supervisor launch directory is authoritative.** V1 does not track in-session directory changes; reset returns to the directory from which `neuralyzer run` was started.

## Architecture

### Skill package

```text
skills/neuralyzer/
├── SKILL.md
├── README.md
├── agents/
│   └── openai.yaml
├── scripts/
│   └── neuralyzer
└── references/
    └── memory-template.md
```

- `SKILL.md` contains triggering rules, extraction instructions, verification requirements, memory-generation rules, and the reset handshake.
- `scripts/neuralyzer` is an executable Python 3 script containing validation, state management, the supervisor, and thin adapters for all four harnesses.
- `references/memory-template.md` defines the canonical memory structure.
- `README.md` documents installation, supervised launch, invocation, fallback behavior, and safety limits.

### Supervisor state

Each supervised run gets a unique state directory under the OS temporary directory:

```text
<temp>/neuralyzer/<session-id>/
├── agent.json
├── generation
├── memory.md
├── request.json
└── events.log
```

The supervisor exports:

- `NEURALYZER_SUPERVISED=1`
- `NEURALYZER_STATE_DIR`
- `NEURALYZER_SESSION_ID`
- `NEURALYZER_AGENT`
- `NEURALYZER_GENERATION`

### Reset handshake

1. The user invokes `/neuralyzer` in Claude Code, `$neuralyzer` in Codex, `@neuralyzer` in OpenCode, or `/skill:neuralyzer` in Pi.
2. The skill confirms it is supervised and reads the current state directory.
3. It analyzes the conversation and performs bounded, read-only project verification.
4. It writes `memory.md` atomically using the canonical template.
5. It runs the bundled validator. Invalid memory blocks the reset.
6. It writes `request.json` atomically with the session ID, generation, timestamp, memory path, and `safe_to_reset: true`.
7. The skill ends its turn immediately.
8. The supervisor detects the request, validates it, interrupts the current agent process group, waits for graceful shutdown, and escalates only if necessary.
9. It archives the previous generation metadata, clears `request.json`, advances the generation, and starts a fresh agent process with the same `--model` option and a short fixed prompt pointing to `memory.md`.
10. The supervisor prints a short Neuralyzer flash banner. If the fresh process exits during the startup grace period, it restores the previous generation and reports launch failure with the memory path and relaunch command.

### Agent adapters

| Harness | Fresh-session launch | Rejected in v1 |
| --- | --- | --- |
| Claude Code | `claude --model <value> "<memory-prompt>"` | Everything except `--model <value>` |
| Codex CLI | `codex --model <value> "<memory-prompt>"` | Everything except `--model <value>` |
| OpenCode | `opencode mini --standalone --model <value> --prompt "<memory-prompt>"` | Everything except `--model <value>` |
| Pi | `pi --model <value> "<memory-prompt>"` | Everything except `--model <value>` |

`<memory-prompt>` is a fixed short instruction to read the absolute `memory.md` path and adopt it before continuing.

- The supervisor preserves the launch working directory and only the optional `--model` value.
- OpenCode's shared background service is not stopped; only the TUI client is restarted, so existing sessions remain intact.
- Pi creates a new JSONL session for the fresh process; the original session file remains untouched.
- POSIX process groups receive SIGINT, then SIGTERM after a short grace period, then SIGKILL if needed. Windows jobs receive CTRL_BREAK_EVENT, then terminate, then `taskkill /T /F` if needed.
- The supervisor restores cursor visibility and exits the alternate screen before relaunching.

## Memory Contract

The memory must be self-contained and written as current reality, not history.

Required sections:

- Objective
- Current State
- Architecture
- Decisions
- Constraints
- Open Issues
- Next Steps
- References

Rules:

- No references to the previous conversation.
- No phrases such as “earlier we discussed,” “previously the user decided,” or similar historical narration.
- Discussed but unimplemented ideas must not be described as existing features.
- Conflicting decisions resolve to the latest verified decision.
- Easily rediscovered facts are omitted unless their interpretation matters.
- Unknowns remain explicit; the skill never invents facts.
- Secrets and credentials are excluded.
- The validator enforces required headings, a 64 KiB maximum size, banned historical phrasing, and request/session consistency.
- The fresh agent receives an immutable generation-specific memory snapshot path in a fixed prompt; memory content never passes through argv.
- Requests carry a request ID, timestamp, snapshot path, and SHA-256 hash. Duplicate or in-flight requests are rejected.

## Safety and Reliability

- The skill performs no project writes and no Git mutations.
- The supervisor never deletes agent transcripts or project files.
- Reset requires an explicit user invocation and a valid request file.
- The skill must not request reset while known background jobs, subagents, or tool calls are active. Cross-harness detection is best-effort in v1; the supervisor's graceful interrupt is the final boundary.
- The supervisor terminates the whole local agent process group or Windows Job Object so child processes do not survive silently. OpenCode standalone mode keeps its private server in that group.
- State writes use atomic replace operations.
- Invalid, stale, or mismatched requests are ignored and logged.
- If the supervisor is absent or unavailable, the skill preserves the memory and reports that no reset occurred.
- The wrapper must fail clearly if the selected agent executable is missing.

## User Experience

### Install

```bash
npx skills add giovannimazzuoccolo/skills --skill neuralyzer -a claude-code -a codex -a opencode -a pi -g
```

### Start a supervised session

Use the installed skill path for the selected harness:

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

On Windows, invoke the same script with `py -3` if it is not directly executable.

### Invoke

- Claude Code: `/neuralyzer`
- Codex: `$neuralyzer`
- OpenCode: `@neuralyzer`
- Pi: `/skill:neuralyzer`

### Result

The terminal flashes, the old agent process exits, and a fresh agent starts with only the validated memory as its initial context. The original session remains available through the agent's normal resume mechanism.

## Validation

- Unit tests for memory validation, request validation, state isolation, atomic writes, and agent command construction for all four harnesses.
- Fake-agent integration tests prove the supervisor terminates generation N and launches generation N+1 with the exact memory prompt for Claude Code, Codex, OpenCode, and Pi command shapes.
- Tests prove every harness accepts only `--model <value>` and rejects all other flags, subcommands, aliases, and prompts.
- Tests prove OpenCode always receives `--standalone` and rejects remote/server modes.
- Tests prove the fixed memory prompt contains only the memory-file path, never memory content.
- Tests prove generation rollback when the replacement process exits during startup grace.
- Tests prove an unsupervised invocation cannot claim a reset.
- Tests prove invalid or stale requests do not reset the agent.
- Manual smoke tests on the current macOS host for any installed harness. OpenCode is installed; Claude Code, Codex, and Pi are not, so fake-agent integration tests are the required local proof for those three.
- `npx skills add . --list` must discover `neuralyzer` alongside the existing skills.
- The repository README and skills.sh page must list the new skill after publication.

## Publishing

- Add Neuralyzer to the repository README with a concise description and install command.
- Commit and push to `giovannimazzuoccolo/skills`.
- Create a `v1.1.0` release because this adds a new public skill.
- Verify remote Skills CLI discovery and the skills.sh repository page.

## Builder Decisions

- Exact flash banner wording and ANSI styling.
- Exact temp-directory naming and event-log format.
- Exact unit-test organization within the stdlib `unittest` framework.
- Whether to add a convenience shell alias in documentation; no automatic shell-profile modification.
