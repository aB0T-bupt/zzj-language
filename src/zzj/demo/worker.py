"""JSON-lines worker; program input and debug commands never share a channel."""
import json
import sys
import subprocess
from pathlib import Path
from zzj.cli import run_source
from zzj.interpreter import Interpreter
from zzj.vm import VirtualMachine
from zzj.debugger import Debugger
from zzj.errors import ZZJError
from zzj.diagnostics import render_diagnostic


def emit(kind, **data):
    print(json.dumps({'kind':kind, **data},ensure_ascii=True),flush=True)


def main():
    config=json.loads(sys.stdin.readline())
    if config.get('mode')=='checks':
        child=subprocess.Popen([sys.executable,'tests/run_full.py'],stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT,text=True,encoding='utf-8')
        for line in child.stdout: emit('stdout',text=line.rstrip())
        emit('state',state='finished' if child.wait()==0 else 'failed')
        return
    source=config['source']
    runtime=(VirtualMachine if config['engine']=='vm' else Interpreter)(config['path'])
    runtime.data_root=Path(config['data_root'])
    runtime.output_fn=lambda text:emit('stdout',text=text)
    def input_line(prompt):
        emit('state',state='waiting_input',prompt=prompt)
        message=json.loads(sys.stdin.readline())
        if message['type']!='input': raise ValueError('expected program input')
        emit('state',state='running')
        return message['value']
    runtime.input_fn=input_line
    debugger=None
    if config.get('mode')=='debug':
        sent=0
        def command_input(prompt):
            nonlocal sent
            new=debugger.events[sent:]
            sent=len(debugger.events)
            token_source=debugger.events[-1]['source']
            try: text=Path(token_source).read_text(encoding='utf-8')
            except OSError: text=source
            if token_source==config['path']: text=source
            emit('paused',events=new,source_text=text)
            message=json.loads(sys.stdin.readline())
            if message['type']!='command': raise ValueError('expected debug command')
            emit('state',state='running')
            return message['value']
        debugger=Debugger(command_input=command_input,output=lambda _:None)
        for item in config.get('breakpoints',[]):
            name,line=item.rsplit(':',1)
            debugger.breakpoints.add((str(Path(name).resolve()),int(line)))
        runtime.debugger=debugger
    try:
        run_source(source,config['path'],runtime)
        if debugger: emit('trace',events=debugger.events[sent:])
        emit('modules',paths=[str(p) for p in runtime.modules.cache])
        emit('state',state='finished')
    except ZZJError as error:
        emit('diagnostic', text=render_diagnostic(error), source=error.source,
             line=error.line, column=error.column,
             source_text=error.snapshot.text if error.snapshot is not None else None)
        emit('state',state='failed')


if __name__=='__main__':
    try: main()
    except Exception as error:
        emit('diagnostic',text=f'{type(error).__name__}: {error}')
        emit('state',state='failed')
