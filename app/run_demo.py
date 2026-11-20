"""Run a deterministic Task Desk demonstration and verify key behavior."""

from __future__ import annotations

import os
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP = Path(__file__).resolve().parent
REQUIRED_OUTPUT = [
    "Search matched: 1",
    "Search matched: 0",
    "Search keyword cannot be empty.",
    "ZZJ Task Desk",
    "Input cannot be empty. Please try again.",
    "Priority must be 1, 2, or 3.",
    "Created task #4.",
    "Completed task #4.",
    "Total  : 4",
    "Done   : 2",
    "Tasks with status DONE",
    "Priority updated.",
    "Task #4",
    "Priority    : HIGH",
    "Goodbye from ZZJ Task Desk.",
]


def effective_line_count(path: Path) -> int:
    count = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("//"):
            count += 1
    return count


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=("ast", "vm"), default="ast")
    engine = parser.parse_args().engine
    source = APP / "main.zzj"
    demo_input = (APP / "demo-input.txt").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="zzj-demo-", dir=os.getenv("ZZJ_TEST_TMPDIR")) as sandbox:
        result = subprocess.run(
            [sys.executable, str(ROOT / "zzj.py"), "run", str(source),
             "--data-dir", str(Path(sandbox).resolve()), "--engine", engine],
            input=demo_input,
            text=True,
            capture_output=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            cwd=ROOT,
            timeout=30,
            check=False,
        )
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        return result.returncode
    missing = [text for text in REQUIRED_OUTPUT if text not in result.stdout]
    if missing:
        print("demo output missed expected text:", file=sys.stderr)
        for text in missing:
            print(f"- {text}", file=sys.stderr)
        return 1
    lines = sum(effective_line_count(path) for path in APP.rglob("*.zzj"))
    if lines < 200:
        print(f"effective ZZJ lines below requirement: {lines}", file=sys.stderr)
        return 1
    print(result.stdout)
    print(f"demo verification passed; effective ZZJ lines={lines}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
