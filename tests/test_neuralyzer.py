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


if __name__ == "__main__":
    unittest.main()
