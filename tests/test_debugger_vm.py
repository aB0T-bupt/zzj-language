"""Debugger behavior and independent VM differential/invariant checks."""
import json
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from zzj.cli import run_source
from zzj.interpreter import Interpreter
from zzj.vm import VirtualMachine
from zzj.compiler import Compiler
from zzj.bytecode import Code, Instruction
from zzj.debugger import Debugger, DebugQuit
from zzj.errors import ZZJError


class DebuggerTests(unittest.TestCase):
    def runtime(self, commands):
        output = []
        sequence = iter(commands)
        runtime = Interpreter(output_fn=output.append)
        controller = Debugger(lambda _: next(sequence), output.append)
        runtime.debugger = controller
        return runtime, controller, output

    def test_next_and_step_into_and_finish(self):
        source = 'fun add(n) {\n let x = n+1\n return x\n}\nlet a=add(2)\nsay(a)'
        runtime, debugger, output = self.runtime(['next','step','locals','stack','finish','continue'])
        run_source(source, 'debug.zzj', runtime)
        stops = [s for s in output if s.startswith('Stopped')]
        self.assertIn(':2:', stops[2])
        self.assertIn(':6:', stops[3])
        self.assertIn('3', output)
        self.assertTrue(any('"function": "add"' in s for s in output))
        self.assertEqual(runtime.call_frames, [])

    def test_next_skips_function(self):
        runtime, debugger, output = self.runtime(['next','next','continue'])
        run_source('fun f() { say(1) }\nlet x=f()\nsay(2)', 'debug.zzj', runtime)
        stops=[s for s in output if s.startswith('Stopped')]
        self.assertEqual(len(stops),3)
        self.assertTrue(stops[-1].startswith('Stopped debug.zzj:3:'))

    def test_breakpoint_delete_replay_and_quit(self):
        runtime, debugger, output = self.runtime(['break debug.zzj:2','continue','locals',
                                                 'replay 0','delete debug.zzj:2','quit'])
        with self.assertRaises(DebugQuit):
            run_source('let x=1\nx=2\nsay(x)', 'debug.zzj', runtime)
        self.assertEqual(runtime.environment, runtime.globals)
        self.assertFalse(debugger.breakpoints)
        self.assertEqual(len([s for s in output if s.startswith('Stopped')]),2)

    def test_trace_is_snapshot_and_handles_cycles(self):
        runtime=Interpreter(output_fn=lambda _:None)
        debugger=Debugger(interactive=False)
        runtime.debugger=debugger
        run_source('let a=[]\npush(a,a)\nlet x=1\nx=2', 'trace.zzj', runtime)
        self.assertEqual(debugger.events[1]['scopes'][0]['a'], [])
        self.assertEqual(debugger.events[2]['scopes'][0]['a'], ['<cycle>'])
        json.dumps(debugger.events)

    def test_program_input_is_separate(self):
        runtime, debugger, output=self.runtime(['continue'])
        runtime.input_fn=lambda _: 'Alice'
        run_source('say(ask("Name: "))', 'input.zzj', runtime)
        self.assertIn('Alice',output)

    def test_loop_breakpoints_and_error_cleanup(self):
        runtime, debugger, output=self.runtime(['break loop.zzj:2'] + ['continue'] * 20)
        run_source('let n=0\nwhile n<2 { n=n+1 }', 'loop.zzj', runtime)
        self.assertGreaterEqual(len([s for s in output if s.startswith('Stopped loop.zzj:2:')]),3)
        runtime.debugger=Debugger(interactive=False)
        with self.assertRaises(ZZJError):
            run_source('fun broken(){return 1/0} broken()', 'failure.zzj',runtime)
        self.assertEqual(runtime.call_frames,[])
        self.assertEqual(runtime.environment,runtime.globals)

    def test_cross_module_source(self):
        runtime=Interpreter(output_fn=lambda _:None)
        runtime.debugger=Debugger(interactive=False)
        path=(ROOT/'app/lib/task.zzj').as_posix()
        run_source(f'import "{path}" as task task.seed_tasks()', '<trace>',runtime)
        events=runtime.debugger.events
        self.assertTrue(any(e['source'].endswith('task.zzj') and e['depth']>0 for e in events))


class VMTests(unittest.TestCase):
    def compare(self, text):
        results=[]
        for engine in (Interpreter,VirtualMachine):
            output=[]
            runtime=engine(output_fn=output.append)
            try:
                value=run_source(text,'compare.zzj',runtime)
                result=(value,output)
            except ZZJError as error:
                result=(error.category,error.message,error.line,error.column,output)
            results.append(result)
        self.assertEqual(*results)

    def test_control_scope_and_value_semantics(self):
        programs=[
            'let n=0 while n<3 { n=n+1 n }',
            'let sum=0 for i in range(5) { { if i==2 {continue} if i==4 {break} sum=sum+i } } sum',
            'let n=0 while n<4 { n=n+1 { if n==2 {continue} if n==3 {break} } } n',
            'fun f() { for x in [1,2] { { return x } } } f()',
            'let fs=[] for i in range(3) { fun f(){return i} push(fs,f) } [fs[0](),fs[2]()]',
            'let n=0 false and (n=1) true or (n=2) n',
            'let a=[] let b=a [a==b,a==[],-7/3,-7%3]',
            'let a=[0] fun index() {say("index") return 0} fun val(){say("value") return 3} a[index()]=val() a',
            'fun maker(){let n=0 fun inc(){n=n+1 return n} return inc} let f=maker() [f(),f()]',
            'fun f(){return 1/0} f()',
            'fun effect(){say(99) return 2} let r=@{x:1,x:effect()}',
        ]
        for text in programs:
            with self.subTest(text=text): self.compare(text)

    def test_block_results_and_shadowing(self):
        for source, expected in [
            ('', None),
            ('42 {}', None),
            ('let x=1 { { x=x+1 } x }', 2),
            ('let x=1 { let x=8 { x=x+1 } } x', 1),
            ('let x=1 { x=2 let x=3 { x=4 } } x', 2),
            ('fun f(){ {} } f()', None),
        ]:
            for engine in (Interpreter, VirtualMachine):
                with self.subTest(source=source, engine=engine.__name__):
                    self.assertEqual(run_source(source, 'block.zzj', engine()), expected)

    def test_operator_precedence_and_associativity(self):
        for source, expected in [
            ('18 / 3 * 2 - 3 - 1', 8),
            ('1 + 2 * 3 < 8 == true', True),
            ('false and absent or 7', 7),
            ('true or false and absent', True),
            ('let a=0 let b=0 a=b=2+3*4; [a,b]', [14, 14]),
            ('fun f(){return [3]} -(f()[0]+2)*2', -10),
        ]:
            for engine in (Interpreter, VirtualMachine):
                with self.subTest(source=source, engine=engine.__name__):
                    self.assertEqual(run_source(source, 'operators.zzj', engine()), expected)

    def test_generated_programs(self):
        randomizer=random.Random(20261105)
        for _ in range(40):
            n=randomizer.randrange(0,20)
            a=randomizer.randrange(-10,11)
            self.compare(f'let s=0 for i in range({n}) {{ if i%3==0 {{continue}} s=s+i*{a} }} say(s) s')

    def test_no_ast_fallback_and_deep_recursion(self):
        runtime=VirtualMachine()
        with patch.object(Interpreter,'execute',side_effect=AssertionError('AST fallback')), \
             patch.object(Interpreter,'evaluate',side_effect=AssertionError('AST fallback')):
            result=run_source('fun f(n){if n==0{return 0} return f(n-1)+1} f(300)', 'vm.zzj',runtime)
        self.assertEqual(result,300)

    def test_invalid_bytecode(self):
        for instructions in ([Instruction('POP')], [Instruction('JUMP',100)], [Instruction('UNKNOWN')],
                             [Instruction('CONST',-1)], [Instruction('EXIT')]):
            with self.assertRaisesRegex(ZZJError,'invalid bytecode'):
                VirtualMachine().run_code(Code(instructions=instructions))


if __name__ == '__main__':
    unittest.main()
