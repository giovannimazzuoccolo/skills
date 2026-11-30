# Neuralyzer User-Approved Replacement Memory Design

**Status:** Approved by user request  
**Goal:** Change Neuralyzer from immediate reset to a conversational propose/review/approve workflow while preserving the existing supervisor and four-harness support.

## Intent

The AI automatically constructs a concise replacement memory, presents it for inspection, and performs the flash only after the user explicitly approves that exact memory. Modification requests are not approval. Cancellation leaves the old session running.

## Workflow

1. **Analyse:** inspect conversation and project with existing read-only rules.
2. **Construct:** generate the eight-section replacement memory automatically.
3. **Propose:** save a validated draft through `neuralyzer propose --memory -`; no reset request is created.
4. **Present:** show the complete draft and ask for explicit approval or edits.
5. **Revise:** if the user edits or requests changes, create and present a new draft.
6. **Approve:** only an explicit approval runs `neuralyzer approve --draft <id>`.
7. **Flash:** approval creates an immutable snapshot and reset request; the existing supervisor performs the genuine restart.
8. **Rebirth:** the fresh harness reads only the approved snapshot.

## CLI State Machine

- `propose --memory <file|->`: validate and save a draft; return `NEURALYZER_DRAFT_CREATED <draft-id> <sha256>`.
- `approve --draft <draft-id>`: require supervision, validate the exact draft hash, create the immutable snapshot and approved request, return `NEURALYZER_ARMED`.
- `cancel --draft <draft-id>`: remove the draft; never create a request.
- The old immediate `request` command is removed so approval cannot be skipped accidentally.
- Supervisor request validation requires `approved: true`, `draft_id`, snapshot path, and SHA-256 hash.

## Draft Storage

- Supervised drafts: `<state>/drafts/<draft-id>.md` plus `.json` metadata.
- Unsupervised drafts: OS temporary `neuralyzer-drafts/` directory so the proposed memory is preserved even though reset is unavailable.
- Draft metadata includes session ID, generation, creation time, and hash.
- Approval binds to the draft hash; later draft changes cannot alter an approved request.

## Cancellation and Failure

- Cancellation deletes only the draft and leaves the agent process untouched.
- Modification requests replace the proposal, not the session.
- Failed validation or reset preserves the draft and approved snapshot.
- The supervisor never launches before an approved request exists.

## Terminal Ownership

- POSIX children currently use `start_new_session=True`, which creates a session but does not acquire the controlling terminal or foreground process group.
- When stdin is a TTY, keep the child in the supervisor's session, move it into its own process group with `setpgrp`, and explicitly grant it the terminal foreground with `tcsetpgrp`.
- Capture and restore the original foreground process group on reset and supervisor exit.
- Keep non-TTY behavior for tests and headless execution.
- Add a PTY integration test proving the fresh agent owns the foreground process group and receives interactive input.

## Documentation

- Update `SKILL.md` and `README.md` to describe automatic generation, review, explicit approval, editing, cancellation, and genuine restart.
- Document the real unsupervised fallback: draft preserved, reset unavailable.

## Validation

- Draft creation, revision, approval, and cancellation tests.
- No request exists before approval.
- Modification does not approve.
- Exact approved hash reaches the fresh session.
- Failed reset preserves the draft.
- PTY test proves foreground ownership and input.
- Existing 31-test supervisor suite remains green.
