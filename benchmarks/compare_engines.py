"""AST/VM/Python process and precompiled execution measurements."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from zzj.cli import compile_source
from zzj.compiler import Compiler
from zzj.interpreter import Interpreter
from zzj.vm import VirtualMachine


def summary(values):
    return {'median_ms':statistics.median(values), 'mean_ms':statistics.mean(values),
            'stdev_ms':statistics.stdev(values)}


def main():
    bench=ROOT/'benchmarks'
    payload={'timestamp':datetime.now().astimezone().isoformat(), 'warmups':3, 'runs':10,
             'python':sys.version, 'platform':platform.platform(), 'processor':platform.processor(),
             'revision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
             'dirty':bool(subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)),
             'source_sha256':{}, 'workloads':{}}
    for path in sorted((ROOT/'src/zzj').glob('*.py')):
        payload['source_sha256'][path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    paths={'primes':bench/'benchmark.zzj', **{n:bench/'workloads'/f'{n}.zzj' for n in ('integer','calls','arrays')}}
    for name, path in paths.items():
        python_path=path.with_suffix('.py')
        for source in (path, python_path):
            payload['source_sha256'][source.relative_to(ROOT).as_posix()]=hashlib.sha256(source.read_bytes()).hexdigest()
        spec=importlib.util.spec_from_file_location('workload_'+name,python_path)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        program=compile_source(path.read_text(encoding='utf-8'),str(path))
        code=Compiler().compile(program)
        measured={}
        expected=None
        # Process timings include startup; execution timings reuse the parsed workload.
        for mode in ('process','execution'):
            samples={engine:[] for engine in ('ast','vm','python')}
            for index in range(-3,10):
                order=list(samples)
                if index % 2: order.reverse()
                for engine in order:
                    output=[]
                    runtime=(VirtualMachine if engine=='vm' else Interpreter)(str(path),output_fn=output.append)
                    capture=io.StringIO()
                    started=time.perf_counter_ns()
                    if mode=='process':
                        command=([sys.executable,str(python_path)] if engine=='python' else
                                 [sys.executable,str(ROOT/'zzj.py'),'run',str(path),'--engine',engine])
                        completed=subprocess.run(command,cwd=ROOT,text=True,capture_output=True,encoding='utf-8',
                                                 env={**os.environ,'PYTHONIOENCODING':'utf-8'},timeout=30)
                        if completed.returncode: raise RuntimeError(completed.stderr)
                        actual=completed.stdout.strip()
                    elif engine=='python':
                        with contextlib.redirect_stdout(capture): module.main()
                        actual=capture.getvalue().strip()
                    else:
                        if engine=='vm': runtime.run_code(code)
                        else: runtime.interpret(program)
                        actual='\n'.join(output).strip()
                    elapsed=(time.perf_counter_ns()-started)/1_000_000
                    if expected is None: expected=actual
                    if actual != expected: raise AssertionError((name,mode,engine,actual,expected))
                    if index>=0: samples[engine].append(elapsed)
            measured[mode]={'samples_ms':samples,'summary':{e:summary(v) for e,v in samples.items()}}
        payload['workloads'][name]={'output':expected,**measured}
        print(f'{name}: output verified; all measurements complete',flush=True)
    results=bench/'results'
    results.mkdir(exist_ok=True)
    (results/'engines.json').write_text(json.dumps(payload,indent=2,ensure_ascii=True)+'\n',encoding='utf-8')
    lines=['# AST、VM 与 Python 性能对照','',
           '真实测量结果；每种实现预热 3 次、正式 10 次，交替顺序，逐次校验输出。',
           'process 包括启动、解析、编译和执行；execution 复用已解析 AST/已编译字节码/已加载 Python 函数，',
           '计时前重建运行时，输出捕获成本计入。不同口径不能交叉比较。', '',
           f'时间：{payload["timestamp"]}；Python：{platform.python_version()}；系统：{payload["platform"]}。',
           f'基线提交：{payload["revision"]}；工作区有改动：{payload["dirty"]}。精确源文件 SHA256 见原始 JSON。','',
           '| 任务 | 口径 | AST 中位 ms | VM 中位 ms | Python 中位 ms | VM/AST |',
           '|---|---|---:|---:|---:|---:|']
    for name,data in payload['workloads'].items():
        for mode in ('process','execution'):
            s=data[mode]['summary']; a,v,p=(s[e]['median_ms'] for e in ('ast','vm','python'))
            lines.append(f'| {name} | {mode} | {a:.3f} | {v:.3f} | {p:.3f} | {v/a:.2f} |')
    lines += ['', '原始数据、均值与标准差：benchmarks/results/engines.json。',
              '复现：python benchmarks/compare_engines.py。',
              '栈式 VM 仍由 Python 分派指令并查询环境链，不保证比 AST 快；常量池、显式调用帧和源码映射是当前架构成果。',
              '后续优化应依据测量结果，例如局部槽位与分派开销分析。旧性能报告保留为历史基线。']
    (ROOT/'docs/双引擎性能报告.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
