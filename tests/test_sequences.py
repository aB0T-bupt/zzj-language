"""Language-level loop and string library regressions."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from zzj.cli import run_source
from zzj.errors import ZZJError
from zzj.interpreter import Interpreter
import os
if os.environ.get("ZZJ_TEST_ENGINE") == "vm":
    from zzj.vm import VirtualMachine as Interpreter


class SequenceTests(unittest.TestCase):
    def run_code(self, text):
        return run_source(text, 'sequences.zzj', Interpreter())

    def test_range(self):
        for source, expected in [('range(3)', [0, 1, 2]), ('range(2, 5)', [2, 3, 4]),
                                 ('range(5, 0, -2)', [5, 3, 1]), ('range(3, 0)', []),
                                 ('range(0, 3, -1)', []), ('range(0)', [])]:
            self.assertEqual(self.run_code(source), expected)
        self.assertEqual(len(self.run_code('range(100000)')), 100000)
        for source in ('range()', 'range(1,2,3,4)', 'range(true)', 'range("3")',
                       'range(0, 3, 0)', 'range(100001)', 'range(-100001,0)'):
            with self.assertRaises(ZZJError):
                self.run_code(source)

    def test_control_flow(self):
        self.assertEqual(self.run_code('let n = 0 for i in range(5) { '
                         'if i == 1 { continue } if i == 4 { break } n = n + i } n'), 5)
        self.assertEqual(self.run_code('fun f() { for x in [7] { return x } return 0 } f()'), 7)
        self.assertEqual(self.run_code('let n=0 for a in [1,2] { for b in [3,4] { '
                         'n=n+1 break } } n'), 2)
        self.assertEqual(self.run_code('let n=0 for x in [] { n=1 } n'), 0)

    def test_iteration_bindings(self):
        self.assertEqual(self.run_code('let fs=[] for i in range(3) { '
                         'fun f() { return i } push(fs,f) } [fs[0](),fs[1](),fs[2]()]'), [0,1,2])
        self.assertEqual(self.run_code('let x=9 for x in [1] { x=2 } x'), 9)
        with self.assertRaisesRegex(ZZJError, 'undefined variable'):
            self.run_code('for item in [1] {} item')

    def test_snapshot_and_single_evaluation(self):
        self.assertEqual(self.run_code('let a=[1,2,3] let seen=[] let calls=0 '
                         'fun source(){ calls=calls+1 return a } '
                         'for x in source() { push(seen,x) pop(a) } [seen,calls]'), [[1,2,3],1])
        self.assertEqual(self.run_code('let a=[@{x:1}] for v in a { v.x=2 push(a,0) } '
                         '[a[0].x,len(a)]'), [2,2])

    def test_unicode_and_invalid_loops(self):
        self.assertEqual(self.run_code('let chars=[] for c in "中A" { push(chars,c) } chars'), ['中','A'])
        for text in ('for x in 2 {}', 'for x in @{} {}', 'for x [] {}',
                     'for x in [1] { fun f() { break } }',
                     'for x in [1] { fun f() { continue } }'):
            with self.assertRaises(ZZJError):
                self.run_code(text)

    def test_string_functions(self):
        self.assertEqual(self.run_code('join(split(trim("  Hello,,中文  "), ","), "|")'), 'Hello||中文')
        self.assertEqual(self.run_code('replace("aaaa", "aa", "b")'), 'bb')
        self.assertEqual(self.run_code('lower("HeLLo中文")'), 'hello中文')
        self.assertTrue(self.run_code('contains("中文", "文")'))
        self.assertTrue(self.run_code('contains("", "")'))
        self.assertEqual(self.run_code('join([],",")'), '')
        self.assertEqual(self.run_code('split("",",")'), [''])
        for text in ('split("x", "")', 'replace("x", "", "y")', 'trim(1)',
                     'join([1],",")', 'join("x",",")', 'lower()', 'contains("a",1)'):
            with self.assertRaises(ZZJError):
                self.run_code(text)

    def test_task_search(self):
        output=[]
        # Uses real module entry but no storage writes: UI function takes in-memory tasks.
        commands=iter(['  ALPHA  ', '   ', 'missing', '中文'])
        runtime=Interpreter(input_fn=lambda _: next(commands), output_fn=output.append)
        ui_path=(ROOT/'app/lib/ui.zzj').as_posix()
        run_source(f'import "{ui_path}" as ui', '<test>', runtime)
        module=next(v for p,v in runtime.modules.cache.items() if p.name=='ui.zzj')
        search=module.environment.values['search_titles']
        # Exercise through ZZJ's ordinary call path, keeping helper private to clients.
        runtime.globals.define_builtin('search',search)
        run_source('let tasks=[@{id:1,title:"Alpha中文",priority:"1",done:false}] '
                   'search(tasks) search(tasks) search(tasks) search(tasks)', '<test>', runtime)
        self.assertEqual(output.count('Search matched: 1'),2)
        self.assertIn('Search matched: 0',output)
        self.assertIn('Search keyword cannot be empty.',output)


if __name__ == '__main__':
    unittest.main()
