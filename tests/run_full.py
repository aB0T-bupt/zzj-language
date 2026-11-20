"""Run both engines, debugger and application acceptance."""
import os
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BLACK_BOX_COUNT = re.compile(r"^total=\d+ passed=(\d+)\b", re.MULTILINE)
UNIT_TEST_COUNT = re.compile(r"^Ran (\d+) tests? in ", re.MULTILINE)
SPECIALTIES = ("diagnostics", "storage", "modules", "sequences")


def main() -> int:
    groups = []
    for engine in ("ast", "vm"):
        groups.append((engine, "tests/run_all.py", ("--engine", engine), BLACK_BOX_COUNT))
        groups.extend((engine, f"tests/test_{name}.py", (), UNIT_TEST_COUNT)
                      for name in SPECIALTIES)
        groups.append((engine, "app/run_demo.py", ("--engine", engine), None))
    groups.extend(("shared", f"tests/test_{name}.py", (), UNIT_TEST_COUNT)
                  for name in ("debugger_vm", "engine_parity", "demo_ui"))

    tests_passed = 0
    demos_passed = 0
    failures = []
    for engine, script, args, count_pattern in groups:
        label = f"{engine}: {script}"
        print(f"Checking {label}", flush=True)
        environment = {**os.environ, "ZZJ_TEST_ENGINE": engine, "PYTHONIOENCODING": "utf-8"}
        try:
            result = subprocess.run(
                [sys.executable, script, *args], cwd=ROOT, env=environment,
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
            )
        except subprocess.TimeoutExpired:
            failures.append(label)
            print("FAIL: timed out after 90 seconds", flush=True)
            continue
        count = count_pattern.search(result.stdout + "\n" + result.stderr) if count_pattern else None
        if result.returncode or (count_pattern and count is None):
            failures.append(label)
            reason = f"exit {result.returncode}" if result.returncode else "missing test count"
            print(f"FAIL: {reason}\n{result.stdout}{result.stderr}", flush=True)
            continue
        if count:
            passed = int(count.group(1))
            tests_passed += passed
            print(f"PASS: {passed} tests", flush=True)
        else:
            demos_passed += 1
            print("PASS: application demo", flush=True)

    print(f"Acceptance summary: {tests_passed} tests in passing groups, "
          f"{demos_passed} application demos, {len(failures)} failed groups.")
    for label in failures:
        print(f"Failed group: {label}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
