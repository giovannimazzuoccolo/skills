# Neuralyzer Approval Workflow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Require explicit user approval of an automatically generated replacement memory before Neuralyzer resets a supervised harness.

**Architecture:** Split the current immediate request path into `propose`, `approve`, and `cancel`. Drafts are immutable by hash; approval creates the existing snapshot/request handshake. POSIX children acquire the controlling terminal and foreground process group, with PTY integration coverage.

**Tech Stack:** Python 3.10+ standard library, `unittest`, POSIX PTY/termios, existing Agent Skills documentation.

**Spec:** `docs/superpowers/specs/2026-11-30-neuralyzer-approval-design.md`

## Global Constraints

- Preserve Claude Code, Codex, OpenCode, and Pi support.
- Preserve the existing supervisor, immutable snapshots, hashes, process-group/Job Object cleanup, and rollback behavior.
- No reset request may exist before explicit approval.
- Approval must bind to the exact draft SHA-256.
- Modification requests and cancellation must leave the old agent running.
- Memory content never passes through argv.
- Unsupervised mode preserves a draft but cannot approve or reset.
- Original session history and project files remain untouched.
- No third-party dependencies.

## Review Focus

- **Draft is treated as approval:** tests must prove `propose` creates no request and the agent keeps running.
- **Approved hash differs from displayed draft:** tests must prove approval rejects changed drafts and the fresh session reads the exact approved snapshot.
- **Cancellation terminates the agent:** tests must prove `cancel` removes only the draft and the original process remains alive.
- **Failed reset loses the proposal:** tests must prove drafts and approved snapshots survive validation and launch failures.
- **Fresh TUI cannot receive terminal input:** PTY tests must prove foreground ownership and interactive input after reset.

---

### Task 1: Draft Lifecycle CLI

**Files:**
- Modify: `skills/neuralyzer/scripts/neuralyzer`
- Modify: `tests/test_neuralyzer.py`

**Interfaces:**
- Produces: `propose_command(memory_value: str) -> int`, `approve_command(draft_id: str) -> int`, `cancel_command(draft_id: str) -> int`, draft metadata helpers.

- [ ] **Step 1: Write failing draft lifecycle tests**

Add tests proving:
- `propose --memory -` validates and saves a draft, prints `NEURALYZER_DRAFT_CREATED`, and creates no `request.json`.
- A second proposal creates a distinct draft and does not approve the first.
- `cancel --draft <id>` removes the draft and creates no request.
- Unsupervised `propose` preserves a draft in the OS temporary draft directory and reports reset unavailable only when approval is attempted.
- Invalid proposals do not overwrite an existing valid draft.

Run: `python3 -m unittest discover -s tests -v`
Expected: draft tests fail because the commands do not exist.

- [ ] **Step 2: Implement draft storage and commands**

Implement supervised and unsupervised draft directories, atomic draft/metadata writes, hash calculation, `propose`, `cancel`, and strict draft-ID parsing. Remove the immediate `request` command.

- [ ] **Step 3: Run all tests**

Run: `python3 -m unittest discover -s tests -v`
Expected: all draft lifecycle tests pass.

- [ ] **Step 4: Commit**

```bash
git add skills/neuralyzer/scripts/neuralyzer tests/test_neuralyzer.py
git commit -m "Add Neuralyzer draft proposal and cancellation flow"
```

---

### Task 2: Approval-Bound Reset Handshake

**Files:**
- Modify: `skills/neuralyzer/scripts/neuralyzer`
- Modify: `tests/test_neuralyzer.py`

**Interfaces:**
- Consumes: draft lifecycle from Task 1.
- Produces: approved request metadata with `approved: true`, `draft_id`, snapshot path, and hash; supervisor rejects unapproved requests.

- [ ] **Step 1: Write failing approval tests**

Add tests proving:
- `approve --draft <id>` requires supervision and creates an approved request bound to the draft hash.
- No request exists after proposal alone.
- Modifying a draft after proposal causes approval to fail without creating a request.
- Approval of an unknown or stale draft fails.
- Supervisor integration launches generation N+1 only after approval and the fresh prompt points to the approved snapshot.
- Failed reset preserves both draft and approved snapshot.

Run: `python3 -m unittest discover -s tests -v`
Expected: approval tests fail because `approve` and supervisor approval checks are missing.

- [ ] **Step 2: Implement approval and supervisor enforcement**

Create the immutable snapshot from the validated draft, write approved request metadata, require `approved: true` and `draft_id` in `validate_request`, and preserve drafts/snapshots on rollback.

- [ ] **Step 3: Run all tests**

Run: `python3 -m unittest discover -s tests -v`
Expected: all approval and supervisor tests pass.

- [ ] **Step 4: Commit**

```bash
git add skills/neuralyzer/scripts/neuralyzer tests/test_neuralyzer.py
git commit -m "Bind Neuralyzer reset requests to explicit draft approval"
```

---

### Task 3: POSIX Terminal Ownership

**Files:**
- Modify: `skills/neuralyzer/scripts/neuralyzer`
- Modify: `tests/fake_agent.py`
- Modify: `tests/test_neuralyzer.py`

**Interfaces:**
- Consumes: supervisor spawn/reset lifecycle.
- Produces: controlling-terminal acquisition, foreground process-group restoration, and PTY test helpers.

- [ ] **Step 1: Write failing PTY tests**

Add a POSIX PTY integration test where the fake agent records `os.getpgrp()` and `os.tcgetpgrp(0)`, then reads a line from stdin. Assert the fresh agent owns the foreground process group and records the exact line sent through the PTY.

Run: `python3 -m unittest tests.test_neuralyzer.TerminalIntegrationTests -v`
Expected: FAIL because the current child does not acquire the controlling terminal.

- [ ] **Step 2: Implement terminal setup and restoration**

Replace `start_new_session=True` with a child-side `setsid` + `TIOCSCTTY` + `tcsetpgrp` routine when stdin is a TTY. Capture the original foreground process group and restore it before relaunch and on supervisor exit. Keep the existing non-TTY path.

- [ ] **Step 3: Run all tests**

Run: `python3 -m unittest discover -s tests -v`
Expected: all tests pass, including interactive PTY input after reset.

- [ ] **Step 4: Commit**

```bash
git add skills/neuralyzer/scripts/neuralyzer tests/fake_agent.py tests/test_neuralyzer.py
git commit -m "Preserve interactive terminal ownership across Neuralyzer resets"
```

---

### Task 4: Skill and README Workflow

**Files:**
- Modify: `skills/neuralyzer/SKILL.md`
- Modify: `skills/neuralyzer/README.md`
- Modify: `README.md`
- Modify: `tests/test_neuralyzer.py`

**Interfaces:**
- Consumes: propose/approve/cancel CLI from Tasks 1–2.
- Produces: conversational review workflow and accurate fallback documentation.

- [ ] **Step 1: Write failing content tests**

Add assertions that `SKILL.md` and the skill README describe automatic generation, complete proposal presentation, explicit approval, edits, cancellation, no automatic reset, and genuine restart rather than compaction. Assert the old immediate `request` command is absent.

Run: `python3 -m unittest discover -s tests -v`
Expected: content tests fail.

- [ ] **Step 2: Update documentation**

Rewrite the procedure around Agent K: analyse, construct, propose, present, revise, approve, flash, rebirth. Document unsupervised draft preservation and mandatory approval.

- [ ] **Step 3: Run tests and CLI discovery**

Run:

```bash
python3 -m unittest discover -s tests -v
npx --yes skills add . --list
```

Expected: all tests pass and all three skills are discovered.

- [ ] **Step 4: Commit**

```bash
git add skills/neuralyzer/SKILL.md skills/neuralyzer/README.md README.md tests/test_neuralyzer.py
git commit -m "Document Neuralyzer replacement memory approval workflow"
```

---

### Task 5: Verify and Publish v1.2.0

**Files:**
- Modify: Git history and GitHub release only

**Interfaces:**
- Consumes: committed approval workflow and terminal fixes.
- Produces: public update and `v1.2.0` release.

- [ ] **Step 1: Run full verification**

Run:

```bash
python3 -m unittest discover -s tests -v
git diff --check
npx --yes skills add . --list
git status --short
```

Expected: tests pass, diff is clean, all skills are discovered, and the working tree is clean.

- [ ] **Step 2: Push and release**

Run:

```bash
git push origin main
gh release create v1.2.0 --target main --title "v1.2.0" --generate-notes
```

Expected: push and release succeed.

- [ ] **Step 3: Verify remote discovery**

Run: `npx --yes skills add giovannimazzuoccolo/skills --list`
Expected: all three skills are listed.
