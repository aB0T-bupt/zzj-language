"""Diagnostic regression tests: python tests/test_diagnostics.py."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zzj.cli import compile_source, run_source
from zzj.diagnostics import render_diagnostic
from zzj.errors import ZZJError
from zzj.interpreter import Interpreter
import os
if os.environ.get("ZZJ_TEST_ENGINE") == "vm":
    from zzj.vm import VirtualMachine as Interpreter


class DiagnosticsTests(unittest.TestCase):
    def failure(self, text, name="demo.zzj", runtime=None):
        with self.assertRaises(ZZJError) as caught:
            run_source(text, name, runtime)
        return caught.exception

    def test_nested_calls_and_json(self):
        error = self.failure('fun inner() { return 1 / 0 }\nfun outer() { inner() }\nouter()')
        self.assertEqual([f['function'] for f in error.frames], ['inner', 'outer'])
        self.assertEqual(error.line, 1)
        self.assertIn('return 1 / 0', render_diagnostic(error))
        self.assertEqual(json.loads(render_diagnostic(error, 'json'))['column'], 24)

    def test_repl_snapshot_and_cleanup(self):
        runtime = Interpreter()
        run_source('fun broken() { return absent }', '<repl:1>', runtime)
        error = self.failure('broken()', '<repl:2>', runtime)
        self.assertEqual(error.source, '<repl:1>')
        self.assertEqual(error.frames[0]['source'], '<repl:2>')
        self.assertIn('return absent', render_diagnostic(error))
        self.assertEqual(runtime.source_name, '<repl:2>')
        following = self.failure('unknown', '<repl:3>', runtime)
        self.assertEqual(following.frames, [])
        self.assertEqual(run_source('2 + 3', '<repl:4>', runtime), 5)

    def test_unicode_tab_position(self):
        error = self.failure('\tlet 中文 = 1 / 0')
        rendered = render_diagnostic(error).splitlines()
        self.assertEqual(rendered[2].index('^'), len('  1 | ') + 17)

    def test_compile_errors_and_eof(self):
        for text in ('let x = "', 'if true {', 'if true {\n'):
            error = self.failure(text)
            self.assertIn('^', render_diagnostic(error))
        self.assertEqual(compile_source('', 'empty.zzj').statements, [])

    def test_native_failure_and_recursion(self):
        error = self.failure('fun bad() { len(1) } bad()')
        self.assertEqual(error.frames[0]['function'], 'bad')
        error = self.failure('fun recur() { recur() } recur()')
        self.assertIn('maximum recursion depth', error.message)
        self.assertTrue(error.frames)

    def test_cli_json(self):
        result = subprocess.run([sys.executable, str(ROOT / 'zzj.py'), 'run',
                                 str(ROOT / 'tests/cases/24_division_zero.zzj'),
                                 '--diagnostic-format', 'json', '--engine', os.environ.get('ZZJ_TEST_ENGINE', 'ast')],
                                capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stderr)['code'], 'RuntimeError')


if __name__ == '__main__':
    unittest.main()
