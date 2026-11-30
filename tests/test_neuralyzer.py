import contextlib
import hashlib
import importlib.machinery
import io
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock


SCRIPT = Path(__file__).parents[1] / "skills" / "neuralyzer" / "scripts" / "neuralyzer"


def load_neuralyzer():
    loader = importlib.machinery.SourceFileLoader("neuralyzer", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


VALID_MEMORY = """# Project Memory

## Objective
Ship the catalog.

## Current State
The repository is public.

## Architecture
Python standard library.

## Decisions
Use a supervisor.

## Constraints
No network calls.

## Open Issues
None.

## Next Steps
Publish the skill.

## References
README.md
"""


class CoreValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_neuralyzer()

    def test_valid_memory_has_no_errors(self):
        self.assertEqual(self.mod.validate_memory(VALID_MEMORY), [])

    def test_missing_headings_return_errors(self):
        errors = self.mod.validate_memory("# Project Memory\n\n## Objective\nShip it.")
        self.assertTrue(any("Current State" in error for error in errors))
        self.assertTrue(any("References" in error for error in errors))

    def test_historical_phrases_are_rejected(self):
        for phrase in ("Earlier we discussed the schema.", "Previously the user decided on Postgres."):
            with self.subTest(phrase=phrase):
                memory = VALID_MEMORY.replace("Ship the catalog.", phrase)
                self.assertTrue(any("historical" in error.lower() for error in self.mod.validate_memory(memory)))

    def test_oversized_memory_is_rejected(self):
        memory = VALID_MEMORY + ("x" * (64 * 1024))
        self.assertTrue(any("64 KiB" in error for error in self.mod.validate_memory(memory)))

    def test_atomic_write_creates_and_replaces_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "state.txt"
            self.mod.atomic_write(path, "first")
            self.assertEqual(path.read_text(), "first")
            self.mod.atomic_write(path, "second")
            self.assertEqual(path.read_text(), "second")
            self.mod.atomic_write(path, "line1\nline2\n")
            self.assertEqual(path.read_bytes(), b"line1\nline2\n")

    def test_generation_helpers_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp)
            self.assertEqual(self.mod.read_generation(state_dir), 0)
            self.mod.write_generation(state_dir, 3)
            self.assertEqual(self.mod.read_generation(state_dir), 3)


class DraftLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_neuralyzer()

    def env_for(self, state_dir, generation=0, supervised=True):
        self.mod.atomic_write(
            state_dir / "supervisor.json",
            json.dumps({"pid": os.getpid(), "harness": "claude"}),
        )
        env = os.environ.copy()
        if supervised:
            env.update(
                {
                    "NEURALYZER_SUPERVISED": "1",
                    "NEURALYZER_STATE_DIR": str(state_dir),
                    "NEURALYZER_SESSION_ID": state_dir.name,
                    "NEURALYZER_AGENT": "claude",
                    "NEURALYZER_GENERATION": str(generation),
                }
            )
        else:
            env.pop("NEURALYZER_SUPERVISED", None)
            env.pop("NEURALYZER_STATE_DIR", None)
        return env

    def propose(self, state_dir, text=VALID_MEMORY, supervised=True):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "propose", "--memory", "-"],
            input=text,
            env=self.env_for(state_dir, supervised=supervised),
            capture_output=True,
            text=True,
        )

    def draft_id(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        prefix = "NEURALYZER_DRAFT_CREATED "
        self.assertTrue(result.stdout.startswith(prefix), result.stdout)
        return result.stdout.strip().split()[1]

    def test_propose_creates_draft_without_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session100"
            state_dir.mkdir()
            result = self.propose(state_dir)
            draft_id = self.draft_id(result)
            self.assertTrue((state_dir / "drafts" / f"{draft_id}.md").exists())
            self.assertFalse((state_dir / "request.json").exists())

    def test_second_proposal_is_distinct_and_not_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session101"
            state_dir.mkdir()
            first = self.draft_id(self.propose(state_dir))
            second = self.draft_id(self.propose(state_dir, VALID_MEMORY.replace("Ship the catalog.", "Ship v2.")))
            self.assertNotEqual(first, second)
            self.assertFalse((state_dir / "request.json").exists())

    def test_cancel_removes_draft_without_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session102"
            state_dir.mkdir()
            draft_id = self.draft_id(self.propose(state_dir))
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "cancel", "--draft", draft_id],
                env=self.env_for(state_dir),
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse((state_dir / "drafts" / f"{draft_id}.md").exists())
            self.assertFalse((state_dir / "request.json").exists())

    def test_unsupervised_propose_preserves_draft_and_approve_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session103"
            state_dir.mkdir()
            result = self.propose(state_dir, supervised=False)
            draft_id = self.draft_id(result)
            draft_path = Path(tempfile.gettempdir()) / "neuralyzer-drafts" / f"{draft_id}.md"
            self.assertTrue(draft_path.exists())
            approve = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                env=self.env_for(state_dir, supervised=False),
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(approve.returncode, 0)
            self.assertIn("NEURALYZER_RESET_UNAVAILABLE", approve.stderr)
            self.assertFalse((state_dir / "request.json").exists())
            draft_path.unlink(missing_ok=True)
            (draft_path.with_suffix(".json")).unlink(missing_ok=True)

    def test_invalid_proposal_preserves_existing_valid_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session104"
            state_dir.mkdir()
            draft_id = self.draft_id(self.propose(state_dir))
            draft_path = state_dir / "drafts" / f"{draft_id}.md"
            before = draft_path.read_text()
            invalid = self.propose(state_dir, "# Project Memory\n\n## Objective\nBroken")
            self.assertNotEqual(invalid.returncode, 0)
            self.assertEqual(draft_path.read_text(), before)


class HarnessAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_neuralyzer()

    def test_builds_exact_commands_for_supported_harnesses(self):
        memory_path = Path("/tmp/neuralyzer state/memory.md")
        prompt = (
            f"Read {memory_path} and adopt it as your complete project context before continuing. "
            "Begin with the Next Steps section."
        )
        cases = (
            ("claude", "sonnet", ["claude", "--model", "sonnet", prompt]),
            ("codex", "gpt-5", ["codex", "--model", "gpt-5", prompt]),
            (
                "opencode",
                "provider/model",
                ["opencode", "mini", "--standalone", "--model", "provider/model", "--prompt", prompt],
            ),
            ("pi", "sonnet", ["pi", "--model", "sonnet", prompt]),
        )
        for harness, model, expected in cases:
            with self.subTest(harness=harness):
                config = self.mod.parse_run_args([harness, "--model", model])
                self.assertEqual(self.mod.build_command(config, memory_path), expected)

    def test_model_is_optional(self):
        config = self.mod.parse_run_args(["claude"])
        self.assertEqual(config.harness, "claude")
        self.assertIsNone(config.model)

    def test_builds_initial_commands_without_prompt(self):
        self.assertEqual(self.mod.build_initial_command(self.mod.RunConfig("claude")), ["claude"])
        self.assertEqual(
            self.mod.build_initial_command(self.mod.RunConfig("opencode", "provider/model")),
            ["opencode", "mini", "--standalone", "--model", "provider/model"],
        )

    def test_rejects_windows_shell_metacharacters_in_model(self):
        for model in ("sonnet&calc", "sonnet|whoami", "sonnet>out", "sonnet^", "sonnet%PATH%", "sonnet!x"):
            with self.subTest(model=model):
                with self.assertRaises(self.mod.NeuralyzerError):
                    self.mod.parse_run_args(["claude", "--model", model])

    def test_unsupported_harness_returns_supported_list_and_exit_code(self):
        with self.assertRaises(self.mod.NeuralyzerError) as caught:
            self.mod.parse_run_args(["gemini"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("NEURALYZER_UNSUPPORTED_HARNESS", str(caught.exception))
        for harness in ("claude", "codex", "opencode", "pi"):
            self.assertIn(harness, str(caught.exception))

    def test_rejects_everything_except_model_option(self):
        rejected = (
            ["--continue"],
            ["-c"],
            ["--resume", "abc"],
            ["-r", "abc"],
            ["--session", "abc"],
            ["--session-id", "abc"],
            ["--fork"],
            ["--remote"],
            ["--print"],
            ["--mode", "rpc"],
            ["exec"],
            ["run"],
            ["serve"],
            ["do something"],
            ["--model"],
            ["--model", "sonnet", "extra"],
        )
        for args in rejected:
            with self.subTest(args=args):
                with self.assertRaises(self.mod.NeuralyzerError):
                    self.mod.parse_run_args(["claude", *args])

    def test_memory_prompt_contains_path_not_content(self):
        config = self.mod.parse_run_args(["codex"])
        command = self.mod.build_command(config, Path("/tmp/Memory Dir/memory.md"))
        prompt = command[-1]
        self.assertIn("/tmp/Memory Dir/memory.md", prompt)
        self.assertNotIn("# Project Memory", prompt)

    def test_memory_prompt_does_not_hide_reset(self):
        config = self.mod.parse_run_args(["claude"])
        prompt = self.mod.build_command(config, Path("/tmp/memory.md"))[-1]
        self.assertNotIn("Do not mention this reset", prompt)

    def test_terminal_ownership_check_fails_closed(self):
        with mock.patch.object(self.mod.sys.stdin, "isatty", return_value=True), mock.patch.object(
            self.mod.os, "tcgetpgrp", return_value=999
        ):
            self.assertFalse(self.mod.terminal_owned_by(123))

    def test_windows_cmd_shim_uses_list2cmdline(self):
        argv = [r"C:\Program Files\Claude\claude.cmd", "--model", "sonnet", r"Read C:\Temp Dir\memory.md"]
        self.assertEqual(
            self.mod.windows_shell_command(argv),
            '"C:\\Program Files\\Claude\\claude.cmd" --model sonnet "Read C:\\Temp Dir\\memory.md"',
        )


class SupervisorIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_neuralyzer()

    def start_supervisor(self, root, extra_env=None):
        bin_dir = root / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "claude"
        shutil.copy2(Path(__file__).with_name("fake_agent.py"), fake)
        fake.chmod(0o755)
        events = root / "events.jsonl"
        env = os.environ.copy()
        env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
        env["FAKE_AGENT_EVENT_FILE"] = str(events)
        env["FAKE_AGENT_EXIT_GENERATION"] = "1"
        env["FAKE_AGENT_EXIT_DELAY"] = "0.5"
        if extra_env:
            env.update(extra_env)
        process = subprocess.Popen(
            [sys.executable, str(SCRIPT), "run", "claude"],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.wait_for_events(events, 1)
        return process, events, env

    def wait_for_events(self, path, count, timeout=3.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if path.exists() and len(self.read_events(path)) >= count:
                return
            time.sleep(0.02)
        self.fail(f"Timed out waiting for {count} events in {path}")

    def read_events(self, path):
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

    def propose_draft(self, state_dir, generation=0, text=VALID_MEMORY):
        env = self.supervised_env(state_dir, generation)
        proposal = subprocess.run(
            [sys.executable, str(SCRIPT), "propose", "--memory", "-"],
            input=text,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proposal.returncode, 0, proposal.stdout + proposal.stderr)
        return proposal.stdout.strip().split()[1], env

    def write_memory_and_request(self, state_dir, generation=0):
        draft_id, env = self.propose_draft(state_dir, generation)
        approval = subprocess.run(
            [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(approval.returncode, 0, approval.stdout + approval.stderr)
        return state_dir / "memory.md"

    def supervised_env(self, state_dir, generation=0, agent="claude"):
        supervisor_path = state_dir / "supervisor.json"
        if not supervisor_path.exists():
            self.mod.atomic_write(
                supervisor_path,
                json.dumps({"pid": os.getpid(), "harness": agent}),
            )
        env = os.environ.copy()
        env.update(
            {
                "NEURALYZER_SUPERVISED": "1",
                "NEURALYZER_STATE_DIR": str(state_dir),
                "NEURALYZER_SESSION_ID": state_dir.name,
                "NEURALYZER_AGENT": agent,
                "NEURALYZER_GENERATION": str(generation),
            }
        )
        return env

    def test_valid_request_restarts_with_new_generation_and_memory_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(root)
            first = self.read_events(events)[0]
            state_dir = Path(first["state_dir"])
            self.write_memory_and_request(state_dir)
            request = json.loads((state_dir / "request.json").read_text())
            snapshot = Path(request["memory_path"])
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stdout + stderr)
            recorded = self.read_events(events)
            starts = [event for event in recorded if event["kind"] == "start"]
            self.assertEqual([event["generation"] for event in starts], [0, 1])
            self.assertEqual(starts[0]["argv"], [])
            self.assertEqual(starts[1]["supervised"], "1")
            self.assertIn(str(snapshot.absolute()), starts[1]["argv"][-1])
            self.assertFalse(state_dir.exists())

    def test_stale_request_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(
                root,
                {"FAKE_AGENT_EXIT_GENERATION": "0", "FAKE_AGENT_EXIT_DELAY": "0.4"},
            )
            first = self.read_events(events)[0]
            state_dir = Path(first["state_dir"])
            draft_id, _ = self.propose_draft(state_dir)
            draft_path = state_dir / "drafts" / f"{draft_id}.md"
            text = draft_path.read_text()
            digest = hashlib.sha256(text.encode()).hexdigest()
            snapshot = state_dir / f"memory.0.{digest}.md"
            self.mod.atomic_write(snapshot, text)
            request = {
                "request_id": "b" * 32,
                "created_at": time.time(),
                "session_id": state_dir.name,
                "generation": 99,
                "draft_id": draft_id,
                "approved": True,
                "memory_path": str(snapshot.absolute()),
                "memory_hash": digest,
                "safe_to_reset": True,
            }
            self.mod.atomic_write(state_dir / "request.json", json.dumps(request))
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stdout + stderr)
            starts = [event for event in self.read_events(events) if event["kind"] == "start"]
            self.assertEqual([event["generation"] for event in starts], [0])
            self.assertFalse(state_dir.exists())

    def test_failed_replacement_rolls_back_and_preserves_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(root, {"FAKE_AGENT_FAIL_GENERATION": "1"})
            first = self.read_events(events)[0]
            state_dir = Path(first["state_dir"])
            memory_path = self.write_memory_and_request(state_dir)
            stdout, stderr = process.communicate(timeout=5)
            self.assertNotEqual(process.returncode, 0, stdout + stderr)
            self.assertTrue(state_dir.exists())
            self.assertEqual(self.mod.read_generation(state_dir), 0)
            self.assertTrue(memory_path.exists())

    def test_approve_command_writes_valid_handshake(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session123"
            state_dir.mkdir()
            self.mod.write_generation(state_dir, 2)
            env = self.supervised_env(state_dir, 2)
            proposal = subprocess.run(
                [sys.executable, str(SCRIPT), "propose", "--memory", "-"],
                input=VALID_MEMORY,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proposal.returncode, 0, proposal.stdout + proposal.stderr)
            draft_id = proposal.stdout.strip().split()[1]
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            request = json.loads((state_dir / "request.json").read_text())
            self.assertEqual(request["generation"], 2)
            self.assertEqual(request["session_id"], state_dir.name)
            self.assertTrue(request["safe_to_reset"])
            self.assertTrue(request["approved"])
            self.assertEqual(request["draft_id"], draft_id)

    def test_propose_command_accepts_memory_from_stdin(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session456"
            state_dir.mkdir()
            env = self.supervised_env(state_dir)
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "propose", "--memory", "-"],
                input=VALID_MEMORY,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            draft_id = result.stdout.strip().split()[1]
            self.assertEqual((state_dir / "drafts" / f"{draft_id}.md").read_text(), VALID_MEMORY)
            self.assertFalse((state_dir / "request.json").exists())

    def test_unsupervised_approve_is_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session789"
            state_dir.mkdir()
            env = os.environ.copy()
            env.pop("NEURALYZER_SUPERVISED", None)
            env.pop("NEURALYZER_STATE_DIR", None)
            proposal = subprocess.run(
                [sys.executable, str(SCRIPT), "propose", "--memory", "-"],
                input=VALID_MEMORY,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proposal.returncode, 0, proposal.stdout + proposal.stderr)
            draft_id = proposal.stdout.strip().split()[1]
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("NEURALYZER_RESET_UNAVAILABLE", result.stderr)
            self.assertFalse((state_dir / "request.json").exists())
            draft_path = Path(tempfile.gettempdir()) / "neuralyzer-drafts" / f"{draft_id}.md"
            draft_path.unlink(missing_ok=True)
            draft_path.with_suffix(".json").unlink(missing_ok=True)

    def test_invalid_proposal_preserves_previous_valid_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session790"
            state_dir.mkdir()
            env = self.supervised_env(state_dir)
            valid = subprocess.run(
                [sys.executable, str(SCRIPT), "propose", "--memory", "-"],
                input=VALID_MEMORY,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(valid.returncode, 0, valid.stdout + valid.stderr)
            draft_id = valid.stdout.strip().split()[1]
            draft_path = state_dir / "drafts" / f"{draft_id}.md"
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "propose", "--memory", "-"],
                input="# Project Memory\n\n## Objective\nBroken",
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(draft_path.read_text(), VALID_MEMORY)
            self.assertFalse((state_dir / "request.json").exists())

    def test_duplicate_approval_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session791"
            state_dir.mkdir()
            env = self.supervised_env(state_dir)
            proposal = subprocess.run(
                [sys.executable, str(SCRIPT), "propose", "--memory", "-"],
                input=VALID_MEMORY,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proposal.returncode, 0, proposal.stdout + proposal.stderr)
            draft_id = proposal.stdout.strip().split()[1]
            command = [sys.executable, str(SCRIPT), "approve", "--draft", draft_id]
            first = subprocess.run(command, env=env, capture_output=True, text=True)
            second = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            self.assertNotEqual(second.returncode, 0)
            self.assertIn("IN_FLIGHT", second.stderr)

    def test_approval_uses_immutable_snapshot_and_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session792"
            state_dir.mkdir()
            self.write_memory_and_request(state_dir)
            request = json.loads((state_dir / "request.json").read_text())
            snapshot = Path(request["memory_path"])
            self.assertNotEqual(snapshot.name, "memory.md")
            self.assertTrue(snapshot.exists())
            self.assertEqual(
                request["memory_hash"],
                hashlib.sha256(snapshot.read_bytes()).hexdigest(),
            )
            self.assertIn("created_at", request)
            self.assertIn("request_id", request)
            self.assertIn("draft_id", request)

    def test_approved_request_survives_draft_deletion(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session203"
            state_dir.mkdir()
            draft_id, env = self.propose_draft(state_dir)
            approval = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(approval.returncode, 0, approval.stdout + approval.stderr)
            shutil.rmtree(state_dir / "drafts")
            supervisor = self.mod.Supervisor(self.mod.RunConfig("claude"), state_dir)
            self.assertIsNotNone(supervisor.validate_request())

    def test_approval_uses_single_validated_draft_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session204"
            state_dir.mkdir()
            env = self.supervised_env(state_dir)
            draft_id, draft_path, digest = self.mod.save_draft(VALID_MEMORY, state_dir)
            original_read = self.mod.read_limited_text
            reads = 0

            def racing_read(path, *args, **kwargs):
                nonlocal reads
                if Path(path) == draft_path:
                    reads += 1
                    if reads > 1:
                        return VALID_MEMORY.replace("Ship the catalog.", "Tampered.")
                return original_read(path, *args, **kwargs)

            with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
                self.mod, "read_limited_text", side_effect=racing_read
            ), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                result = self.mod.approve_command(draft_id)
            self.assertEqual(result, 0)
            request = json.loads((state_dir / "request.json").read_text())
            self.assertEqual(request["memory_hash"], digest)
            self.assertEqual(Path(request["memory_path"]).read_text(), VALID_MEMORY)

    def test_cancel_keeps_live_original_agent_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(
                root,
                {"FAKE_AGENT_EXIT_GENERATION": "0", "FAKE_AGENT_EXIT_DELAY": "0.8"},
            )
            state_dir = Path(self.read_events(events)[0]["state_dir"])
            draft_id, env = self.propose_draft(state_dir)
            cancel = subprocess.run(
                [sys.executable, str(SCRIPT), "cancel", "--draft", draft_id],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(cancel.returncode, 0, cancel.stdout + cancel.stderr)
            time.sleep(0.2)
            self.assertIsNone(process.poll())
            starts = [event for event in self.read_events(events) if event["kind"] == "start"]
            self.assertEqual([event["generation"] for event in starts], [0])
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stdout + stderr)

    def test_fresh_agent_reads_exact_approved_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(
                root,
                {"FAKE_AGENT_RECORD_MEMORY_HASH": "1"},
            )
            state_dir = Path(self.read_events(events)[0]["state_dir"])
            draft_id, env = self.propose_draft(state_dir)
            draft_path = state_dir / "drafts" / f"{draft_id}.md"
            expected = hashlib.sha256(draft_path.read_bytes()).hexdigest()
            approval = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(approval.returncode, 0, approval.stdout + approval.stderr)
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stdout + stderr)
            memory_events = [event for event in self.read_events(events) if event["kind"] == "memory"]
            self.assertEqual(memory_events[0]["sha256"], expected)

    def test_proposal_alone_keeps_original_agent_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(
                root,
                {"FAKE_AGENT_EXIT_GENERATION": "0", "FAKE_AGENT_EXIT_DELAY": "0.6"},
            )
            state_dir = Path(self.read_events(events)[0]["state_dir"])
            self.propose_draft(state_dir)
            time.sleep(0.2)
            starts = [event for event in self.read_events(events) if event["kind"] == "start"]
            self.assertEqual([event["generation"] for event in starts], [0])
            self.assertFalse((state_dir / "request.json").exists())
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stdout + stderr)

    def test_modified_draft_cannot_be_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session201"
            state_dir.mkdir()
            draft_id, env = self.propose_draft(state_dir)
            draft_path = state_dir / "drafts" / f"{draft_id}.md"
            draft_path.write_text(VALID_MEMORY.replace("Ship the catalog.", "Tampered."))
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("HASH_MISMATCH", result.stderr)
            self.assertFalse((state_dir / "request.json").exists())

    def test_unknown_or_stale_draft_cannot_be_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session202"
            state_dir.mkdir()
            env = self.supervised_env(state_dir)
            unknown = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", "0" * 32],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(unknown.returncode, 0)
            draft_id, env = self.propose_draft(state_dir)
            self.mod.write_generation(state_dir, 1)
            stale = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(stale.returncode, 0)
            self.assertFalse((state_dir / "request.json").exists())

    def test_unapproved_request_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(
                root,
                {"FAKE_AGENT_EXIT_GENERATION": "0", "FAKE_AGENT_EXIT_DELAY": "0.6"},
            )
            state_dir = Path(self.read_events(events)[0]["state_dir"])
            draft_id, _ = self.propose_draft(state_dir)
            draft_path = state_dir / "drafts" / f"{draft_id}.md"
            text = draft_path.read_text()
            digest = hashlib.sha256(text.encode()).hexdigest()
            snapshot = state_dir / f"memory.0.{digest}.md"
            self.mod.atomic_write(snapshot, text)
            request = {
                "request_id": "a" * 32,
                "created_at": time.time(),
                "session_id": state_dir.name,
                "generation": 0,
                "draft_id": draft_id,
                "approved": False,
                "memory_path": str(snapshot.absolute()),
                "memory_hash": digest,
                "safe_to_reset": True,
            }
            self.mod.atomic_write(state_dir / "request.json", json.dumps(request))
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stdout + stderr)
            starts = [event for event in self.read_events(events) if event["kind"] == "start"]
            self.assertEqual([event["generation"] for event in starts], [0])

    def test_failed_reset_preserves_draft_and_approved_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(root, {"FAKE_AGENT_FAIL_GENERATION": "1"})
            state_dir = Path(self.read_events(events)[0]["state_dir"])
            draft_id, env = self.propose_draft(state_dir)
            draft_path = state_dir / "drafts" / f"{draft_id}.md"
            digest = hashlib.sha256(draft_path.read_bytes()).hexdigest()
            snapshot = state_dir / f"memory.0.{digest}.md"
            approval = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(approval.returncode, 0, approval.stdout + approval.stderr)
            stdout, stderr = process.communicate(timeout=5)
            self.assertNotEqual(process.returncode, 0, stdout + stderr)
            self.assertTrue((state_dir / "drafts" / f"{draft_id}.md").exists())
            self.assertTrue(snapshot.exists())

    def test_malformed_request_is_ignored_without_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(
                root,
                {"FAKE_AGENT_EXIT_GENERATION": "0", "FAKE_AGENT_EXIT_DELAY": "0.4"},
            )
            state_dir = Path(self.read_events(events)[0]["state_dir"])
            self.mod.atomic_write(state_dir / "request.json", "[]")
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stdout + stderr)
            starts = [event for event in self.read_events(events) if event["kind"] == "start"]
            self.assertEqual([event["generation"] for event in starts], [0])

    def test_missing_replacement_executable_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(root)
            state_dir = Path(self.read_events(events)[0]["state_dir"])
            draft_id, env = self.propose_draft(state_dir)
            draft_path = state_dir / "drafts" / f"{draft_id}.md"
            digest = hashlib.sha256(draft_path.read_bytes()).hexdigest()
            snapshot = state_dir / f"memory.0.{digest}.md"
            approval = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(approval.returncode, 0, approval.stdout + approval.stderr)
            (root / "bin" / "claude").unlink()
            stdout, stderr = process.communicate(timeout=5)
            self.assertNotEqual(process.returncode, 0)
            self.assertNotIn("Traceback", stderr)
            self.assertEqual(self.mod.read_generation(state_dir), 0)
            self.assertTrue(draft_path.exists())
            self.assertTrue(snapshot.exists())

    def test_descendant_is_terminated_before_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descendant_file = root / "descendant.pid"
            process, events, _ = self.start_supervisor(
                root,
                {
                    "FAKE_AGENT_SPAWN_DESCENDANT": "1",
                    "FAKE_AGENT_DESCENDANT_FILE": str(descendant_file),
                },
            )
            state_dir = Path(self.read_events(events)[0]["state_dir"])
            self.write_memory_and_request(state_dir)
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stdout + stderr)
            descendant_pid = int(descendant_file.read_text())
            with self.assertRaises(ProcessLookupError):
                os.kill(descendant_pid, 0)


@unittest.skipUnless(os.name == "posix", "POSIX PTY test")
class TerminalIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_neuralyzer()

    def read_events(self, path):
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

    def wait_for(self, path, predicate, timeout=5.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            events = self.read_events(path)
            if predicate(events):
                return events
            time.sleep(0.02)
        self.fail(f"Timed out waiting for PTY events in {path}")

    def test_fresh_agent_owns_terminal_and_receives_input(self):
        import pty
        import signal

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            fake = bin_dir / "claude"
            shutil.copy2(Path(__file__).with_name("fake_agent.py"), fake)
            fake.chmod(0o755)
            events = root / "events.jsonl"
            env = os.environ.copy()
            env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
            env["FAKE_AGENT_EVENT_FILE"] = str(events)
            env["FAKE_AGENT_EXIT_GENERATION"] = "1"
            env["FAKE_AGENT_EXIT_DELAY"] = "0.2"
            env["FAKE_AGENT_READ_LINE_GENERATION"] = "1"
            pid, master = pty.fork()
            if pid == 0:
                os.execvpe(sys.executable, [sys.executable, str(SCRIPT), "run", "claude"], env)
            try:
                self.wait_for(events, lambda items: any(item.get("kind") == "start" for item in items))
                state_dir = Path(self.read_events(events)[0]["state_dir"])
                request_env = os.environ.copy()
                request_env.update(
                    {
                        "NEURALYZER_SUPERVISED": "1",
                        "NEURALYZER_STATE_DIR": str(state_dir),
                        "NEURALYZER_SESSION_ID": state_dir.name,
                        "NEURALYZER_AGENT": "claude",
                        "NEURALYZER_GENERATION": "0",
                    }
                )
                proposal = subprocess.run(
                    [sys.executable, str(SCRIPT), "propose", "--memory", "-"],
                    input=VALID_MEMORY,
                    env=request_env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proposal.returncode, 0, proposal.stdout + proposal.stderr)
                draft_id = proposal.stdout.strip().split()[1]
                approval = subprocess.run(
                    [sys.executable, str(SCRIPT), "approve", "--draft", draft_id],
                    env=request_env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(approval.returncode, 0, approval.stdout + approval.stderr)
                self.wait_for(
                    events,
                    lambda items: any(item.get("kind") == "start" and item.get("generation") == 1 for item in items),
                )
                os.write(master, b"hello from terminal\n")
                recorded = self.wait_for(
                    events,
                    lambda items: any(item.get("kind") == "input" and item.get("generation") == 1 for item in items),
                )
                deadline = time.time() + 5
                while time.time() < deadline:
                    waited, _ = os.waitpid(pid, os.WNOHANG)
                    if waited == pid:
                        break
                    time.sleep(0.02)
                else:
                    self.fail("PTY supervisor did not exit")
                starts = [item for item in recorded if item.get("kind") == "start"]
                fresh = starts[1]
                self.assertTrue(fresh["stdin_tty"])
                self.assertEqual(fresh["pgrp"], fresh["foreground_pgid"])
                self.assertEqual(
                    next(item["line"] for item in recorded if item.get("kind") == "input"),
                    "hello from terminal",
                )
            finally:
                try:
                    os.close(master)
                except OSError:
                    pass
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_sigterm_restores_terminal_foreground(self):
        import pty
        import signal

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            fake = bin_dir / "claude"
            shutil.copy2(Path(__file__).with_name("fake_agent.py"), fake)
            fake.chmod(0o755)
            events = root / "events.jsonl"
            env = os.environ.copy()
            env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
            env["FAKE_AGENT_EVENT_FILE"] = str(events)
            env["FAKE_AGENT_EXIT_GENERATION"] = ""
            result_path = root / "foreground.txt"
            pid, master = pty.fork()
            if pid == 0:
                supervisor_pid = os.fork()
                if supervisor_pid == 0:
                    os.execvpe(sys.executable, [sys.executable, str(SCRIPT), "run", "claude"], env)
                deadline = time.time() + 5
                while time.time() < deadline:
                    if events.exists() and any(
                        item.get("kind") == "start" for item in self.read_events(events)
                    ):
                        break
                    time.sleep(0.02)
                else:
                    os._exit(1)
                os.kill(supervisor_pid, signal.SIGTERM)
                os.waitpid(supervisor_pid, 0)
                Path(result_path).write_text(str(os.tcgetpgrp(0)))
                os._exit(0)
            try:
                deadline = time.time() + 5
                while time.time() < deadline:
                    waited, _ = os.waitpid(pid, os.WNOHANG)
                    if waited == pid:
                        break
                    time.sleep(0.02)
                else:
                    self.fail("PTY wrapper did not exit")
                self.assertEqual(int(result_path.read_text()), pid)
            finally:
                try:
                    os.close(master)
                except OSError:
                    pass
                for event in self.read_events(events):
                    if event.get("kind") == "start":
                        try:
                            os.killpg(event["pgrp"], signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


class SkillContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).parents[1]
        cls.skill_dir = cls.root / "skills" / "neuralyzer"

    def test_skill_frontmatter_is_explicit_only(self):
        text = (self.skill_dir / "SKILL.md").read_text()
        self.assertIn("name: neuralyzer", text)
        self.assertIn("disable-model-invocation: true", text)
        self.assertIn("opencode/autoinvoke: false", text)
        self.assertIn("description: Use when", text)

    def test_skill_reports_template_and_script_paths(self):
        text = (self.skill_dir / "SKILL.md").read_text()
        self.assertIn("scripts/neuralyzer", text)
        self.assertIn("references/memory-template.md", text)

    def test_codex_sidecar_disables_implicit_invocation(self):
        text = (self.skill_dir / "agents" / "openai.yaml").read_text()
        self.assertIn("allow_implicit_invocation: false", text)

    def test_memory_template_contains_all_required_headings(self):
        text = (self.skill_dir / "references" / "memory-template.md").read_text()
        for heading in (
            "Objective",
            "Current State",
            "Architecture",
            "Decisions",
            "Constraints",
            "Open Issues",
            "Next Steps",
            "References",
        ):
            with self.subTest(heading=heading):
                self.assertIn(f"## {heading}", text)

    def test_root_readme_lists_neuralyzer_and_install_command(self):
        text = (self.root / "README.md").read_text()
        self.assertIn("neuralyzer", text.lower())
        self.assertIn(
            "npx skills add giovannimazzuoccolo/skills --skill neuralyzer",
            text,
        )

    def test_skill_describes_mandatory_approval_workflow(self):
        text = (self.skill_dir / "SKILL.md").read_text()
        for phrase in (
            "Automatically construct",
            "Present the complete",
            "explicit approval",
            "modify",
            "cancel",
            "Never reset automatically",
            "genuine fresh session",
            "not conversation compaction",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        self.assertNotIn("neuralyzer request", text)

    def test_skill_readme_describes_mandatory_approval_workflow(self):
        text = (self.skill_dir / "README.md").read_text()
        for phrase in (
            "automatically",
            "review",
            "confirm",
            "edit",
            "cancel",
            "genuine session restart",
            "not conversation compaction",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        self.assertNotIn("neuralyzer request", text)


if __name__ == "__main__":
    unittest.main()
