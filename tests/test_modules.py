"""Module conformance tests: python tests/test_modules.py."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from zzj.cli import run_source, compile_source
from zzj.errors import ZZJError
from zzj.interpreter import Interpreter
if os.environ.get("ZZJ_TEST_ENGINE") == "vm":
    from zzj.vm import VirtualMachine as Interpreter


class ModuleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="zzj-modules-", dir=os.getenv("ZZJ_TEST_TMPDIR"))
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name).resolve()
        self.output = []
        self.runtime = Interpreter(str(self.directory / 'main.zzj'), output_fn=self.output.append)

    def file(self, name, text):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def run_code(self, text):
        return run_source(text, str(self.directory / 'main.zzj'), self.runtime)

    def test_cache_live_binding_and_reference(self):
        self.file('a.zzj', 'say("init") export let count = 0 export let data = [] '
                  'export fun bump() { count = count + 1 }')
        self.assertEqual(self.run_code('import "a.zzj" as a import "./a.zzj" as b '
                         'a.bump() push(a.data, 7) b.count'), 1)
        self.assertEqual(self.output, ['init'])
        self.assertEqual(self.run_code('b.data[0]'), 7)
        self.assertEqual(self.run_code('type(a)'), 'module')
        with self.assertRaisesRegex(ZZJError, 'cannot be reassigned'):
            self.run_code('a.count = 5')

    def test_private_and_entry_isolation(self):
        self.file('a.zzj', 'let hidden = 9 export fun read() { return entry_secret }')
        self.run_code('let entry_secret = 42 import "a.zzj" as a')
        with self.assertRaisesRegex(ZZJError, 'no exported member'):
            self.run_code('a.hidden')
        with self.assertRaisesRegex(ZZJError, 'undefined variable'):
            self.run_code('a.read()')

    def test_nested_relative_and_closure(self):
        self.file('lib/base.zzj', 'export fun maker(n) { fun add(x) { return n + x } return add }')
        self.file('lib/wrap.zzj', 'import "base.zzj" as base export let add = base.maker(4)')
        self.assertEqual(self.run_code('import "lib/wrap.zzj" as w w.add(3)'), 7)

    def test_cycle_and_retry(self):
        self.file('a.zzj', 'import "b.zzj" as b')
        self.file('b.zzj', 'import "a.zzj" as a')
        with self.assertRaisesRegex(ZZJError, 'circular import:.*a.zzj.*b.zzj.*a.zzj'):
            self.run_code('import "a.zzj" as a')
        self.assertEqual(self.runtime.modules.loading, [])
        self.assertEqual(self.runtime.modules.cache, {})
        self.file('b.zzj', 'export let n = 8')
        self.run_code('import "a.zzj" as a')

    def test_entry_cycle(self):
        self.file('main.zzj', 'import "a.zzj" as a')
        self.file('a.zzj', 'import "main.zzj" as main')
        with self.assertRaisesRegex(ZZJError, 'circular import'):
            self.run_code('import "a.zzj" as a')

    def test_source_and_failed_initialization(self):
        path = self.file('bad.zzj', 'export fun broken() { return 1 / 0 }')
        self.run_code('import "bad.zzj" as bad')
        with self.assertRaises(ZZJError) as caught:
            self.run_code('bad.broken()')
        self.assertEqual(caught.exception.source, str(path))
        self.assertEqual(caught.exception.frames[0]['source'], str(self.directory / 'main.zzj'))
        for text in ('let x = "', 'missing'):
            path = self.file('failure.zzj', text)
            with self.assertRaises(ZZJError) as caught:
                self.run_code('import "failure.zzj" as failure')
            self.assertEqual(caught.exception.source, str(path))
            self.assertNotIn(path, self.runtime.modules.cache)
        self.file('failure.zzj', 'export let ok = true')
        self.assertTrue(self.run_code('import "failure.zzj" as failure failure.ok'))

    def test_invalid_syntax_and_files(self):
        for text in ('fun f() { import "x.zzj" as x }', '{ export let a = 1 }',
                     'export say(1)', 'import 1 as a'):
            with self.assertRaises(ZZJError):
                compile_source(text, 'syntax.zzj')
        for name in ('missing.zzj', 'wrong.txt'):
            with self.assertRaises(ZZJError):
                self.run_code(f'import "{name}" as missing')
        self.file('a.zzj', 'export let n = 1')
        with self.assertRaisesRegex(ZZJError, 'already declared'):
            self.run_code('let alias = 1 import "a.zzj" as alias')

    def test_ast_does_not_execute_and_repl_base(self):
        compile_source('import "nonexistent.zzj" as missing', 'ast.zzj')
        self.file('a.zzj', 'say("loaded") export let n = 3')
        self.runtime.session_directory = self.directory
        self.assertEqual(run_source('import "a.zzj" as a a.n', '<repl:1>', self.runtime), 3)


if __name__ == '__main__':
    unittest.main()
