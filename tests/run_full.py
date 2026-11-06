"""One command for both engines, debugger and application acceptance."""
import os
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    for engine in ('ast','vm'):
        environment={**os.environ,'ZZJ_TEST_ENGINE':engine,'PYTHONIOENCODING':'utf-8'}
        commands=[['tests/run_all.py','--engine',engine]]
        commands += [[f'tests/test_{name}.py'] for name in ('diagnostics','storage','modules','sequences')]
        commands += [['app/run_demo.py','--engine',engine]]
        for command in commands:
            print(f'Checking {engine}: {command[0]}',flush=True)
            result=subprocess.run([sys.executable,*command],cwd=ROOT,env=environment,
                                  capture_output=True,text=True,encoding='utf-8',timeout=90)
            if result.returncode:
                print(result.stdout)
                print(result.stderr)
                return result.returncode
            print('PASS',flush=True)
    subprocess.run([sys.executable,'tests/test_debugger_vm.py'],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'tests/test_demo_ui.py'],cwd=ROOT,check=True)
    print('Full acceptance passed: 122 tests and both application demos.')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
