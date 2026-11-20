"""Storage and cross-process application regression tests."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zzj.cli import run_source
from zzj.interpreter import Interpreter
if os.environ.get("ZZJ_TEST_ENGINE") == "vm":
    from zzj.vm import VirtualMachine as Interpreter
from zzj.errors import ZZJError


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="zzj-storage-", dir=os.getenv("ZZJ_TEST_TMPDIR"))
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name).resolve()
        self.runtime = Interpreter()
        self.runtime.data_root = self.directory

    def run_code(self, code):
        return run_source(code, "<test>", self.runtime)

    def app(self, text):
        result = subprocess.run([sys.executable, str(ROOT / "zzj.py"), "run",
                                 str(ROOT / "app/main.zzj"), "--data-dir", str(self.directory), "--engine", os.environ.get("ZZJ_TEST_ENGINE", "ast")],
                                input=text, capture_output=True, text=True, encoding="utf-8",
                                env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_utf8_and_json_roundtrip(self):
        self.assertTrue(self.run_code('write_text("hello.txt", "中文").ok'))
        self.assertEqual(self.run_code('read_text("hello.txt").value'), '中文')
        self.assertTrue(self.run_code('json_parse(json_stringify(@{x: [1, true, null]}).value).ok'))
        self.assertEqual(self.run_code('read_text("missing").code'), 'NOT_FOUND')
        with self.assertRaises(ZZJError):
            self.run_code('read_text(3)')

    def test_strict_json(self):
        for value in ('1.5', 'NaN', '{"x":1,"x":2}', '[' * 110 + '0' + ']' * 110):
            self.assertFalse(self.run_code('json_parse(' + json.dumps(value) + ').ok'))
        self.assertFalse(self.run_code('json_stringify(say).ok'))
        self.assertFalse(self.run_code('let a = [] push(a, a) json_stringify(a).ok'))

    def test_failed_replace_preserves_original(self):
        target = self.directory / 'tasks.json'
        target.write_text('original', encoding='utf-8')
        with patch('zzj.io_builtins.os.replace', side_effect=PermissionError('blocked')):
            self.assertFalse(self.run_code('write_text("tasks.json", "new").ok'))
        self.assertEqual(target.read_text(), 'original')
        self.assertEqual(len(list(self.directory.iterdir())), 1)

    def test_restart_and_id(self):
        self.app('2\nPersistent title\nDescription\n1\n0\n')
        self.assertIn('Persistent title', self.app('1\n0\n'))
        self.app('3\n4\n6\n4\n1\nRenamed\n0\n')
        state = json.loads((self.directory / 'tasks.json').read_text())
        self.assertTrue(state['tasks'][-1]['done'])
        self.assertEqual(state['tasks'][-1]['title'], 'Renamed')
        self.app('5\n4\ny\n2\nNew task\nDescription\n2\n0\n')
        state = json.loads((self.directory / 'tasks.json').read_text())
        self.assertEqual(state['tasks'][-1]['id'], 5)
        self.assertEqual(state['next_id'], 6)

    def test_corrupt_recovery(self):
        target = self.directory / 'tasks.json'
        target.write_text('{broken', encoding='utf-8')
        self.app('cancel\n')
        self.assertEqual(target.read_text(), '{broken')
        self.app('RESET\n2\nRecovered\nDescription\n1\n0\n')
        backups = list(self.directory.glob('tasks.backup.*.json'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(), '{broken')
        self.assertEqual(json.loads(target.read_text())['tasks'][-1]['title'], 'Recovered')

    def test_invalid_schema_untouched(self):
        target = self.directory / 'tasks.json'
        for value in ({}, {'version': 1, 'tasks': [], 'next_id': False}):
            original = json.dumps(value)
            target.write_text(original)
            self.app('cancel\n')
            self.assertEqual(target.read_text(), original)

    def test_save_failure_requires_explicit_discard(self):
        commands = iter(['2', 'Unsaved task', 'Description', '1', '0', 'DISCARD'])
        output = []
        runtime = Interpreter(input_fn=lambda prompt: next(commands), output_fn=output.append)
        runtime.data_root = self.directory
        with patch('zzj.io_builtins.os.replace', side_effect=PermissionError('blocked')):
            run_source((ROOT / 'app/main.zzj').read_text(encoding='utf-8'),
                       str(ROOT / 'app/main.zzj'), runtime)
        self.assertTrue(any('Unsaved changes' in line for line in output))
        self.assertNotIn('Tasks saved.', output)
        self.assertFalse((self.directory / 'tasks.json').exists())

    def test_default_base_is_entry_directory(self):
        runtime = Interpreter(str(self.directory / 'entry.zzj'))
        self.assertTrue(run_source('write_text("entry.txt", "ok").ok',
                                   str(self.directory / 'entry.zzj'), runtime))
        self.assertEqual((self.directory / 'entry.txt').read_text(), 'ok')


if __name__ == '__main__':
    unittest.main()
