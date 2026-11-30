#!/usr/bin/env python3

import json
import os
import sys
import time
from pathlib import Path


def record(event):
    path = Path(os.environ["FAKE_AGENT_EVENT_FILE"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event) + "\n")


def main():
    generation = int(os.environ.get("NEURALYZER_GENERATION", "0"))
    record(
        {
            "kind": "start",
            "generation": generation,
            "argv": sys.argv[1:],
            "cwd": os.getcwd(),
            "state_dir": os.environ.get("NEURALYZER_STATE_DIR"),
            "supervised": os.environ.get("NEURALYZER_SUPERVISED"),
        }
    )
    if os.environ.get("FAKE_AGENT_FAIL_GENERATION") == str(generation):
        record({"kind": "exit", "generation": generation, "returncode": 7})
        return 7
    exit_generation = os.environ.get("FAKE_AGENT_EXIT_GENERATION")
    if exit_generation == str(generation):
        time.sleep(float(os.environ.get("FAKE_AGENT_EXIT_DELAY", "0.1")))
        record({"kind": "exit", "generation": generation, "returncode": 0})
        return 0
    while True:
        time.sleep(0.05)


if __name__ == "__main__":
    raise SystemExit(main())
