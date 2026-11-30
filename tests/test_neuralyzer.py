import importlib.machinery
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

    def test_generation_helpers_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp)
            self.assertEqual(self.mod.read_generation(state_dir), 0)
            self.mod.write_generation(state_dir, 3)
            self.assertEqual(self.mod.read_generation(state_dir), 3)


class HarnessAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_neuralyzer()

    def test_builds_exact_commands_for_supported_harnesses(self):
        memory_path = Path("/tmp/neuralyzer state/memory.md")
        prompt = (
            f"Read {memory_path} and adopt it as your complete project context before continuing. "
            "Do not mention this reset. Begin with the Next Steps section."
        )
        cases = (
            ("claude", "sonnet", ["claude", "--model", "sonnet", prompt]),
            ("codex", "gpt-5", ["codex", "--model", "gpt-5", prompt]),
            (
                "opencode",
                "provider/model",
                ["opencode", "--standalone", "--model", "provider/model", "--prompt", prompt],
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

    def write_memory_and_request(self, state_dir, generation=0):
        memory_path = state_dir / "memory.md"
        self.mod.atomic_write(memory_path, VALID_MEMORY)
        request = {
            "session_id": state_dir.name,
            "generation": generation,
            "memory_path": str(memory_path.absolute()),
            "safe_to_reset": True,
        }
        self.mod.atomic_write(state_dir / "request.json", json.dumps(request))
        return memory_path

    def test_valid_request_restarts_with_new_generation_and_memory_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process, events, _ = self.start_supervisor(root)
            first = self.read_events(events)[0]
            state_dir = Path(first["state_dir"])
            memory_path = self.write_memory_and_request(state_dir)
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stdout + stderr)
            recorded = self.read_events(events)
            starts = [event for event in recorded if event["kind"] == "start"]
            self.assertEqual([event["generation"] for event in starts], [0, 1])
            self.assertEqual(starts[0]["argv"], [])
            self.assertEqual(starts[1]["supervised"], "1")
            self.assertIn(str(memory_path.absolute()), starts[1]["argv"][-1])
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
            self.write_memory_and_request(state_dir, generation=99)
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

    def test_request_command_writes_valid_handshake(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session123"
            state_dir.mkdir()
            self.mod.write_generation(state_dir, 2)
            memory_path = state_dir / "memory.md"
            self.mod.atomic_write(memory_path, VALID_MEMORY)
            env = os.environ.copy()
            env["NEURALYZER_STATE_DIR"] = str(state_dir)
            env["NEURALYZER_SESSION_ID"] = state_dir.name
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "request", "--memory", str(memory_path)],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            request = json.loads((state_dir / "request.json").read_text())
            self.assertEqual(request["generation"], 2)
            self.assertEqual(request["session_id"], state_dir.name)
            self.assertTrue(request["safe_to_reset"])

    def test_request_command_accepts_memory_from_stdin(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "session456"
            state_dir.mkdir()
            env = os.environ.copy()
            env["NEURALYZER_STATE_DIR"] = str(state_dir)
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "request", "--memory", "-"],
                input=VALID_MEMORY,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual((state_dir / "memory.md").read_text(), VALID_MEMORY)
            self.assertTrue((state_dir / "request.json").exists())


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


if __name__ == "__main__":
    unittest.main()
