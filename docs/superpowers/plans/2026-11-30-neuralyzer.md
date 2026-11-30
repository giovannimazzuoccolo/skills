# Neuralyzer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add and publish a `neuralyzer` Agent Skill that genuinely resets Claude Code, Codex, OpenCode, and Pi CLI sessions through a bundled supervisor.

**Architecture:** A portable `SKILL.md` handles memory extraction and the reset handshake. A stdlib-only Python supervisor validates state, terminates the active harness process group, and launches a fresh harness with a fixed prompt pointing to a validated memory file.

**Tech Stack:** Python 3.10+ standard library, `unittest`, Agent Skills Markdown/YAML, existing Git/GitHub/Skills CLI tooling.

**Spec:** `docs/superpowers/specs/2026-11-30-neuralyzer-design.md`

## Global Constraints

- Supported harnesses: `claude`, `codex`, `opencode`, `pi`.
- Unsupported harness names return `NEURALYZER_UNSUPPORTED_HARNESS`, list supported harnesses, and exit 2 before launching anything.
- Python 3.10+ standard library only; no third-party packages or network calls.
- Only `--model <value>` is accepted as an agent option.
- OpenCode always receives `--standalone`; remote/server/run/serve modes are rejected.
- Memory is capped at 64 KiB and passed by absolute file path, never embedded in argv.
- `SKILL.md` sets `disable-model-invocation: true`; OpenCode also sets `metadata.opencode/autoinvoke: false`.
- State lives under the OS temporary directory and is never written into the project source tree.
- Original session history and project files are never deleted or modified.
- Reset returns to the supervisor's launch directory.
- Publication target: `giovannimazzuoccolo/skills`, release `v1.1.0`.

## Review Focus

- **Unsupported harness or unsafe flag launches an agent:** argument tests must prove only the four harnesses and `--model` are accepted.
- **Reset kills the agent before memory is durable:** supervisor tests must prove atomic request/memory writes and graceful interrupt ordering.
- **Fresh process silently resumes old context:** command-construction tests must reject every resume/continue/session/fork form.
- **Memory content leaks through argv or shell quoting:** command tests must assert only the memory path appears in the fixed prompt.
- **Replacement launch fails after the old process is gone:** supervisor tests must prove generation rollback and preserved recovery state.

---

### Task 1: Core Validation and State Utilities

**Files:**
- Create: `skills/neuralyzer/scripts/neuralyzer`
- Create: `tests/test_neuralyzer.py`

**Interfaces:**
- Produces: `validate_memory(text: str) -> list[str]`, `atomic_write(path: Path, content: str) -> None`, `read_generation(state_dir: Path) -> int`, `write_generation(state_dir: Path, generation: int) -> None`.

- [ ] **Step 1: Write failing tests for memory validation and atomic state writes**

Add `unittest` cases asserting:
- A memory containing all eight required headings is valid.
- Missing headings return errors.
- Historical phrases such as “earlier we discussed” and “previously the user decided” return errors.
- Memory larger than 64 KiB returns an error.
- `atomic_write` creates a file and fully replaces existing content.

Run: `python3 -m unittest tests.test_neuralyzer -v`
Expected: FAIL because the script/functions do not exist.

- [ ] **Step 2: Implement the executable script skeleton and core functions**

Create `skills/neuralyzer/scripts/neuralyzer` with a Python shebang, required heading constants, the 64 KiB limit, validation, atomic replace writes, and generation helpers.

- [ ] **Step 3: Run the core tests**

Run: `python3 -m unittest tests.test_neuralyzer -v`
Expected: all core tests pass.

- [ ] **Step 4: Commit**

```bash
git add skills/neuralyzer/scripts/neuralyzer tests/test_neuralyzer.py
git commit -m "Add Neuralyzer core validation and state utilities"
```

---

### Task 2: Harness Adapters and Argument Contract

**Files:**
- Modify: `skills/neuralyzer/scripts/neuralyzer`
- Modify: `tests/test_neuralyzer.py`

**Interfaces:**
- Consumes: core utilities from Task 1.
- Produces: `RunConfig`, `parse_run_args(argv: Sequence[str]) -> RunConfig`, `build_command(config: RunConfig, memory_path: Path) -> list[str]`, `NeuralyzerError`.

- [ ] **Step 1: Write failing adapter tests**

Add parameterized tests asserting exact commands:
- `claude --model sonnet "<memory-prompt>"`
- `codex --model gpt-5 "<memory-prompt>"`
- `opencode --standalone --model provider/model --prompt "<memory-prompt>"`
- `pi --model sonnet "<memory-prompt>"`

Add rejection tests for unsupported harnesses, extra flags, subcommands, aliases, resume/continue/session/fork forms, remote modes, non-interactive modes, and positional prompts. Assert the fixed prompt contains the absolute memory path and not memory content. Add a Windows helper test proving `.cmd` shims use `cmd.exe /d /s /c` with `list2cmdline` quoting and no shell interpolation.

Run: `python3 -m unittest tests.test_neuralyzer -v`
Expected: adapter tests fail because parsing/builders are missing.

- [ ] **Step 2: Implement strict argument parsing and command construction**

Implement a four-entry harness registry, a strict `--model` parser, `NEURALYZER_UNSUPPORTED_HARNESS`, and the fixed memory-file prompt.

- [ ] **Step 3: Run all tests**

Run: `python3 -m unittest discover -s tests -v`
Expected: all tests pass.

- [ ] **Step 4: Commit**

```bash
git add skills/neuralyzer/scripts/neuralyzer tests/test_neuralyzer.py
git commit -m "Add strict Neuralyzer harness adapters"
```

---

### Task 3: Supervisor and Reset Handshake

**Files:**
- Modify: `skills/neuralyzer/scripts/neuralyzer`
- Create: `tests/fake_agent.py`
- Modify: `tests/test_neuralyzer.py`

**Interfaces:**
- Consumes: `RunConfig`, `build_command`, validation/state helpers.
- Produces: `Supervisor(config: RunConfig, state_dir: Path).run() -> int`, request validation, graceful process-group shutdown, generation rollback, and cleanup.

- [ ] **Step 1: Write failing supervisor integration tests**

Create a fake agent executable that records argv/environment, waits for termination, and can be configured to fail on a specific generation. Add tests proving:
- A valid request terminates generation N and launches N+1 with the fixed memory prompt.
- The child receives `NEURALYZER_GENERATION=N+1`.
- Duplicate and stale requests are ignored.
- A replacement that exits during startup grace restores the previous generation and preserves memory.
- Clean supervisor exit removes the state directory.

Run: `python3 -m unittest discover -s tests -v`
Expected: supervisor tests fail because `Supervisor` is missing.

- [ ] **Step 2: Implement the supervisor loop and platform process control**

Implement state initialization, environment export, request polling, request validation, POSIX/Windows graceful interruption, generation advance/rollback, terminal restoration, relaunch, logging, and cleanup.

- [ ] **Step 3: Run all tests**

Run: `python3 -m unittest discover -s tests -v`
Expected: all tests pass, including fake-agent reset integration.

- [ ] **Step 4: Commit**

```bash
git add skills/neuralyzer/scripts/neuralyzer tests/fake_agent.py tests/test_neuralyzer.py
git commit -m "Add Neuralyzer supervisor reset lifecycle"
```

---

### Task 4: Skill Instructions and Documentation

**Files:**
- Create: `skills/neuralyzer/SKILL.md`
- Create: `skills/neuralyzer/references/memory-template.md`
- Create: `skills/neuralyzer/README.md`
- Modify: `README.md`
- Modify: `tests/test_neuralyzer.py`

**Interfaces:**
- Consumes: script CLI and memory contract from Tasks 1–3.
- Produces: installable skill content, canonical memory template, user documentation, and catalog README entry.

- [ ] **Step 1: Write failing content tests**

Add tests asserting:
- `SKILL.md` has `name: neuralyzer`, `disable-model-invocation: true`, and OpenCode autoinvoke metadata.
- The skill references `scripts/neuralyzer` and `references/memory-template.md`.
- The memory template contains all eight required headings.
- The root README lists Neuralyzer and its install command.

Run: `python3 -m unittest discover -s tests -v`
Expected: content tests fail because files/content are missing.

- [ ] **Step 2: Write the skill, template, and READMEs**

Implement the extraction workflow, read-only verification rules, background-work guard, atomic memory/request handshake, honest unsupported-mode behavior, four-harness launch instructions, and MIB-style flash banner copy. Add Neuralyzer to the root catalog README.

- [ ] **Step 3: Run tests and Skills CLI discovery**

Run:

```bash
python3 -m unittest discover -s tests -v
npx --yes skills add . --list
```

Expected: all tests pass and CLI lists `cold-shower`, `what-macgyver-will-do`, and `neuralyzer`.

- [ ] **Step 4: Commit**

```bash
git add skills/neuralyzer README.md tests/test_neuralyzer.py
git commit -m "Add Neuralyzer skill instructions and documentation"
```

---

### Task 5: Verify and Publish v1.1.0

**Files:**
- Modify: Git history and GitHub release only

**Interfaces:**
- Consumes: committed implementation from Tasks 1–4.
- Produces: public GitHub update, skills.sh discovery, and `v1.1.0` release.

- [ ] **Step 1: Run full verification**

Run:

```bash
python3 -m unittest discover -s tests -v
git diff --check
npx --yes skills add . --list
git status --short
```

Expected: tests pass, diff check is clean, all three skills are discovered, and working tree is clean.

- [ ] **Step 2: Push main**

Run: `git push origin main`
Expected: push succeeds.

- [ ] **Step 3: Create release v1.1.0**

Run:

```bash
gh release create v1.1.0 --target main --title "v1.1.0" --generate-notes
```

Expected: release is created.

- [ ] **Step 4: Verify remote discovery and release**

Run:

```bash
npx --yes skills add giovannimazzuoccolo/skills --list
gh release view v1.1.0 --repo giovannimazzuoccolo/skills --json tagName,targetCommitish,url
```

Expected: remote CLI lists all three skills and release targets `main`.
