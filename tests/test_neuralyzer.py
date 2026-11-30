import importlib.machinery
import importlib.util
import tempfile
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


if __name__ == "__main__":
    unittest.main()
