"""Black-box conformance runner for the ZZJ interpreter."""

from __future__ import annotations

import json
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
MANIFEST = TESTS_DIR / "manifest.json"


def normalize(text: str) -> str:
    return text.replace("\r\n", "\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=("ast", "vm"), default="ast")
    engine = parser.parse_args().engine
    cases = json.loads(MANIFEST.read_text(encoding="utf-8"))
    started = time.perf_counter()
    failures: list[str] = []

    for case in cases:
        source_file = TESTS_DIR / "cases" / case["file"]
        result = subprocess.run(
            [sys.executable, str(ROOT / "zzj.py"), "run", str(source_file), "--engine", engine],
            input=case.get("stdin", ""),
            text=True,
            capture_output=True,
            encoding="utf-8",
            timeout=10,
            cwd=ROOT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            check=False,
        )
        actual_stdout = normalize(result.stdout)
        actual_stderr = normalize(result.stderr)
        reasons: list[str] = []
        if result.returncode != case["exit"]:
            reasons.append(f"exit expected {case['exit']}, got {result.returncode}")
        if actual_stdout != case.get("stdout", ""):
            reasons.append(
                f"stdout expected {case.get('stdout', '')!r}, got {actual_stdout!r}"
            )
        for fragment in case.get("stderr_contains", []):
            if fragment not in actual_stderr:
                reasons.append(f"stderr missing {fragment!r}; got {actual_stderr!r}")
        if not case.get("stderr_contains") and actual_stderr:
            reasons.append(f"stderr expected empty, got {actual_stderr!r}")

        if reasons:
            failures.append(case["name"])
            print(f"FAIL {case['name']}")
            for reason in reasons:
                print(f"  - {reason}")
        else:
            print(f"PASS {case['name']}")

    elapsed = time.perf_counter() - started
    print()
    print(
        f"total={len(cases)} passed={len(cases) - len(failures)} "
        f"failed={len(failures)} elapsed={elapsed:.3f}s"
    )
    if failures:
        print("failed cases: " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
