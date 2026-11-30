#!/usr/bin/env python3

import hashlib
import json
import os
import re
import subprocess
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
    try:
        foreground_pgid = os.tcgetpgrp(0)
    except OSError:
        foreground_pgid = None
    record(
        {
            "kind": "start",
            "generation": generation,
            "argv": sys.argv[1:],
            "cwd": os.getcwd(),
            "state_dir": os.environ.get("NEURALYZER_STATE_DIR"),
            "supervised": os.environ.get("NEURALYZER_SUPERVISED"),
            "pgrp": os.getpgrp(),
            "foreground_pgid": foreground_pgid,
            "stdin_tty": os.isatty(0),
        }
    )
    if os.environ.get("FAKE_AGENT_READ_LINE_GENERATION") == str(generation):
        record({"kind": "input", "generation": generation, "line": sys.stdin.readline().rstrip("\n")})
    if os.environ.get("FAKE_AGENT_RECORD_MEMORY_HASH") == "1" and generation > 0:
        match = re.search(r"Read (.+?) and adopt", sys.argv[-1])
        if match:
            record(
                {
                    "kind": "memory",
                    "generation": generation,
                    "sha256": hashlib.sha256(Path(match.group(1)).read_bytes()).hexdigest(),
                }
            )
    if os.environ.get("FAKE_AGENT_FAIL_GENERATION") == str(generation):
        record({"kind": "exit", "generation": generation, "returncode": 7})
        return 7
    if os.environ.get("FAKE_AGENT_SPAWN_DESCENDANT") == "1" and generation == 0:
        descendant = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import signal,time; signal.signal(signal.SIGINT, signal.SIG_IGN); time.sleep(60)",
            ]
        )
        Path(os.environ["FAKE_AGENT_DESCENDANT_FILE"]).write_text(str(descendant.pid))
    exit_generation = os.environ.get("FAKE_AGENT_EXIT_GENERATION")
    if exit_generation == str(generation):
        time.sleep(float(os.environ.get("FAKE_AGENT_EXIT_DELAY", "0.1")))
        record({"kind": "exit", "generation": generation, "returncode": 0})
        return 0
    while True:
        time.sleep(0.05)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)
