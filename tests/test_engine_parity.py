"""Compare the public CLI contract of AST and VM on the same ZZJ programs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class EngineParityTests(unittest.TestCase):
    def compare(self, source, *, modules=None, initial_files=None):
        with tempfile.TemporaryDirectory(prefix="zzj-parity-", dir=os.getenv("ZZJ_TEST_TMPDIR")) as temporary:
            workspace = Path(temporary).resolve()
            entry = workspace / "main.zzj"
            entry.write_text(source, encoding="utf-8")
            for name, text in (modules or {}).items():
                (workspace / name).write_text(text, encoding="utf-8")

            observations = {}
            for engine in ("ast", "vm"):
                data = workspace / engine
                data.mkdir()
                for name, content in (initial_files or {}).items():
                    (data / name).write_bytes(content)
                result = subprocess.run(
                    [sys.executable, str(ROOT / "zzj.py"), "run", str(entry),
                     "--engine", engine, "--diagnostic-format", "json", "--data-dir", str(data)],
                    cwd=workspace, capture_output=True, text=True, encoding="utf-8",
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=10,
                )
                diagnostic = json.loads(result.stderr) if result.stderr else None
                files = {path.relative_to(data).as_posix(): path.read_bytes()
                         for path in data.rglob("*") if path.is_file()}
                observations[engine] = result.returncode, result.stdout, diagnostic, files

            self.assertEqual(observations["ast"], observations["vm"])
            return observations["ast"]

    def test_closures_capture_each_iteration_binding(self):
        result = self.compare("""
let captured = []
for i in range(3) {
    fun read() { return i }
    push(captured, read)
}
say(captured[0]())
say(captured[2]())
""")
        self.assertEqual(result, (0, "0\n2\n", None, {}))

    def test_loop_control_unwinds_nested_scopes(self):
        result = self.compare("""
fun choose() {
    for i in range(5) {
        {
            if i == 0 { continue }
            if i == 3 { break }
            say(i)
        }
    }
    for i in range(2) { { return i + 10 } }
}
say(choose())
""")
        self.assertEqual(result, (0, "1\n2\n10\n", None, {}))

    def test_failed_module_preserves_prior_output_and_file_effect(self):
        status, output, diagnostic, files = self.compare(
            'import "./broken.zzj" as broken\nsay("unreachable")',
            modules={"broken.zzj": """
say("initializing")
write_text("marker.txt", "before failure")
fun fail() { return 1 / 0 }
export let value = fail()
"""},
        )
        self.assertNotEqual(status, 0)
        self.assertEqual(output, "initializing\n")
        self.assertEqual(files, {"marker.txt": b"before failure"})
        self.assertEqual(Path(diagnostic["source"]).name, "broken.zzj")
        self.assertEqual(diagnostic["line"], 4)
        self.assertEqual(diagnostic["frames"][0]["function"], "fail")

    def test_duplicate_record_field_precedes_value_side_effect(self):
        status, output, diagnostic, files = self.compare("""
fun first() { say("first") return 1 }
fun second() { say("second") write_text("unexpected.txt", "bad") return 2 }
let record = @{key: first(), key: second()}
""")
        self.assertNotEqual(status, 0)
        self.assertEqual(output, "first\n")
        self.assertEqual(files, {})
        self.assertIn("duplicate", diagnostic["message"].lower())

    def test_write_failure_returns_io_error_without_changing_existing_file(self):
        result = self.compare("""
let outcome = write_text("existing.txt/child.txt", "new data")
say(outcome.ok)
say(outcome.code)
""", initial_files={"existing.txt": b"original"})
        self.assertEqual(result, (0, "false\nIO_ERROR\n", None, {"existing.txt": b"original"}))


if __name__ == "__main__":
    unittest.main()
