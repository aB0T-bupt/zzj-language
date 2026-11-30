"""Offline acceptance workbench using the standard library only."""
import dataclasses
import json
import os
import tempfile
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from zzj.cli import compile_source
from zzj.compiler import Compiler
from zzj.bytecode import disassemble
from zzj.token import Token

ROOT=Path(__file__).resolve().parents[3]
STATIC=Path(__file__).parent/'static'
DATA=ROOT/'demo-data'


def project_file(name, root=ROOT):
    path=(root/name).resolve()
    if not path.is_relative_to(root) or path.suffix!='.zzj': raise ValueError('invalid source path')
    return path


def save_source(path, data):
    text = data['text']
    if not isinstance(text, str):
        raise ValueError('源码必须是文本')
    if data.get('create'):
        with path.open('x', encoding='utf-8') as output:
            output.write(text)
        return
    with path.open(encoding='utf-8', newline='') as existing:
        original = existing.read()
    if original.replace('\r\n', '\n').replace('\r', '\n') != data['original']:
        raise ValueError(f'{path.name} 已在磁盘上修改，请核对内容后重新打开')
    newline = '\r\n' if '\r\n' in original else '\n'
    content = text.replace('\n', newline).encode('utf-8')
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
    try:
        temporary.write_bytes(content)
        temporary.chmod(path.stat().st_mode)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def tree(value):
    if isinstance(value,Token):
        return {'type':'Token','text':value.lexeme,'line':value.line,'column':value.column}
    if dataclasses.is_dataclass(value):
        return {'type':type(value).__name__,**{f.name:tree(getattr(value,f.name)) for f in dataclasses.fields(value)}}
    if isinstance(value,(list,tuple)): return [tree(v) for v in value]
    return value


class Session:
    def __init__(self,config):
        self.id=uuid.uuid4().hex
        self.events=[]
        self.lock=threading.RLock()
        self.state='running'
        environment={**os.environ,'PYTHONPATH':str(ROOT/'src'),'PYTHONIOENCODING':'utf-8'}
        self.process=subprocess.Popen([sys.executable,str(Path(__file__).with_name('worker.py'))],cwd=ROOT,env=environment,
                                      stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                      text=True,encoding='utf-8',bufsize=1)
        self.process.stdin.write(json.dumps(config)+'\n');self.process.stdin.flush()
        threading.Thread(target=self.read,daemon=True).start()
        threading.Thread(target=self.errors,daemon=True).start()

    def add(self,event):
        with self.lock:
            if event['kind']=='paused': self.state='paused'
            if event['kind']=='state': self.state=event['state']
            event['sequence']=len(self.events)
            self.events.append(event)

    def read(self):
        for line in self.process.stdout:
            try: self.add(json.loads(line))
            except ValueError: self.add({'kind':'diagnostic','text':line})
        code=self.process.wait()
        if self.state not in ('finished','failed','stopped'):
            self.add({'kind':'state','state':'failed','exit_code':code})

    def errors(self):
        for line in self.process.stderr: self.add({'kind':'diagnostic','text':line})

    def send(self,kind,value):
        with self.lock:
            expected='waiting_input' if kind=='input' else 'paused'
            if self.state!=expected: raise ValueError('session is not '+expected)
            self.process.stdin.write(json.dumps({'type':kind,'value':value})+'\n')
            self.process.stdin.flush()
            self.state='running'

    def stop(self):
        if self.process.poll() is None:
            if os.name=='nt':
                result=subprocess.run(['taskkill','/PID',str(self.process.pid),'/T','/F'],capture_output=True)
                if result.returncode and self.process.poll() is None: self.process.kill()
            else: self.process.kill()
            self.process.wait(timeout=10)
            self.add({'kind':'state','state':'stopped'})


class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,address,*,data_dir=DATA, workspace=ROOT):
        super().__init__(address,Handler)
        self.workspace = workspace.resolve(strict=True)
        self.file_lock = threading.Lock()
        self.sessions={}
        self.data_dir = data_dir
        self.sessions_lock = threading.Lock()

    def server_close(self):
        for session in self.sessions.values(): session.stop()
        super().server_close()


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,value,status=200):
        body=json.dumps(value,ensure_ascii=True).encode()
        self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

    def do_GET(self):
        try:
            url=urlparse(self.path);query=parse_qs(url.query)
            if url.path == '/api/workspace':
                root = self.server.workspace
                files = sorted(p.relative_to(root).as_posix() for p in root.rglob('*.zzj')
                               if p.is_file() and p.resolve().is_relative_to(root))
                return self.reply({'root':root.as_posix(), 'name':root.name, 'files':files})
            if url.path=='/api/examples':
                files=[p.relative_to(ROOT).as_posix() for folder in ('examples','app') for p in (ROOT/folder).rglob('*.zzj')]
                return self.reply({'files':sorted(files),'revision':subprocess.check_output(['git','rev-parse','--short','HEAD'],cwd=ROOT,text=True).strip()})
            if url.path=='/api/source': return self.reply({'text':project_file(query['path'][0], self.server.workspace).read_text(encoding='utf-8')})
            if url.path=='/api/performance': return self.reply(json.loads((ROOT/'benchmarks/results/engines.json').read_text(encoding='utf-8')))
            if url.path=='/api/events':
                session=self.server.sessions[query['id'][0]]
                with session.lock: return self.reply({'state':session.state,'events':session.events[int(query.get('after',['0'])[0]):]})
            name='index.html' if url.path=='/' else url.path.lstrip('/')
            path=(STATIC/name).resolve()
            if not path.is_relative_to(STATIC.resolve()) or not path.is_file(): return self.reply({'error':'not found'},404)
            body=path.read_bytes();self.send_response(200)
            self.send_header('Content-Type',{'html':'text/html; charset=utf-8','js':'text/javascript; charset=utf-8','css':'text/css; charset=utf-8'}.get(path.suffix[1:],'text/plain'))
            self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        except (ValueError,KeyError,OSError) as error: self.reply({'error':str(error)},400)

    def do_POST(self):
        try:
            if self.headers.get('Origin') and self.headers['Origin']!='http://'+self.headers.get('Host',''):
                return self.reply({'error':'origin mismatch'},403)
            data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if self.path == '/api/save':
                if (self.headers.get_content_type() != 'application/json' or
                        urlparse('//' + self.headers.get('Host', '')).hostname not in ('127.0.0.1','localhost','::1')):
                    return self.reply({'error':'local JSON request required'},403)
                with self.server.file_lock:
                    save_source(project_file(data['path'], self.server.workspace), data)
                return self.reply({'ok':True})
            if self.path=='/api/session':
                mode=data.get('mode','run')
                if mode not in ('run','debug','checks'): raise ValueError('invalid mode')
                engine=data.get('engine','ast')
                if engine not in ('ast','vm') or mode=='debug' and engine!='ast': raise ValueError('debug requires AST')
                with self.server.sessions_lock:
                    self.server.data_dir.mkdir(exist_ok=True)
                    entry = project_file(data.get('path','examples/feature_tour.zzj'), self.server.workspace)
                    source = data.get('source')
                    if source is None:
                        source = '' if mode == 'checks' else entry.read_text(encoding='utf-8')
                    config={'mode':mode,'engine':engine,'path':str(entry),
                            'source':source,'data_root':str(self.server.data_dir),'breakpoints':data.get('breakpoints',[])}
                    session=Session(config);self.server.sessions[session.id]=session
                return self.reply({'id':session.id})
            if self.path == '/api/demo-data/reset':
                with self.server.sessions_lock:
                    if any(session.process.poll() is None for session in self.server.sessions.values()):
                        return self.reply({'error': '请等待当前运行结束，或先停止运行。'}, 409)
                    directory = self.server.data_dir
                    if directory.resolve() != directory.absolute():
                        raise ValueError('演示数据目录必须位于原位置。')
                    (directory / 'tasks.json').unlink(missing_ok=True)
                return self.reply({'ok': True})
            if self.path=='/api/control':
                session=self.server.sessions[data['id']]
                if data['type']=='stop': session.stop()
                elif data['type'] in ('input','command'): session.send(data['type'],data['value'])
                else: raise ValueError('unknown control')
                return self.reply({'ok':True})
            if self.path=='/api/inspect':
                program=compile_source(data['source'],str(project_file(data['path'], self.server.workspace)))
                return self.reply({'ast':tree(program),'bytecode':disassemble(Compiler().compile(program))})
            return self.reply({'error':'not found'},404)
        except Exception as error: self.reply({'error':str(error)},400)
