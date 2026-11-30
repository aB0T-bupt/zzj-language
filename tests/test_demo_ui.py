"""Real HTTP + worker integration checks, isolated from personal task data."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request,urlopen
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from zzj.demo.server import Server, save_source, project_file


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="zzj-ui-", dir=os.getenv("ZZJ_TEST_TMPDIR"))
        cls.addClassCleanup(temporary.cleanup)
        cls.data_dir = Path(temporary.name).resolve()
        cls.server=Server(('127.0.0.1',0), data_dir=cls.data_dir)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close()

    def api(self,path,data=None):
        request=Request(self.base+path,data=json.dumps(data).encode() if data is not None else None,
                        headers={'Content-Type':'application/json'})
        with urlopen(request,timeout=10) as response: return json.load(response)

    def create(self,source,mode='run',engine='ast'):
        return self.api('/api/session',{'source':source,'mode':mode,'engine':engine,'path':'examples/debug_tour.zzj'})['id']

    def wait(self,id,state):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            result=self.api('/api/events?id='+id)
            if result['state']==state:return result
            time.sleep(.03)
        self.fail(result)

    def test_project_save_preserves_newlines_and_detects_conflicts(self):
        file = self.data_dir / 'editing.zzj'
        file.write_bytes(b'say(1)\r\n')
        save_source(file, {'original':'say(1)\n','text':'say(2)\n'})
        self.assertEqual(file.read_bytes(), b'say(2)\r\n')
        with self.assertRaises(ValueError):
            save_source(file, {'original':'say(1)\n','text':'say(3)\n'})
        with self.assertRaises(FileExistsError):
            save_source(file, {'create':True,'text':''})
        self.assertEqual(file.read_bytes(), b'say(2)\r\n')
        with self.assertRaises(ValueError):
            project_file('../outside.zzj', self.data_dir)

    def test_engines_and_error(self):
        for engine in ('ast','vm'):
            result=self.wait(self.create('say(42)',engine=engine),'finished')
            self.assertIn('42',[e.get('text') for e in result['events']])
        result=self.wait(self.create('say(1/0)'),'failed')
        self.assertTrue(any(e['kind']=='diagnostic' and e['line']==1 for e in result['events']))

    def test_program_input(self):
        id=self.create('say(ask("Name: "))');self.wait(id,'waiting_input')
        self.api('/api/control',{'id':id,'type':'input','value':'Alice'})
        result=self.wait(id,'finished')
        self.assertIn('Alice',[e.get('text') for e in result['events']])

    def test_module_error_carries_the_executed_source_snapshot(self):
        fixture = ROOT / 'tests/cases/24_division_zero.zzj'
        for engine in ('ast', 'vm'):
            with self.subTest(engine=engine):
                result = self.wait(self.create(
                    'import "../tests/cases/24_division_zero.zzj" as broken', engine=engine,
                ), 'failed')
                error = next(event for event in result['events'] if event['kind'] == 'diagnostic')
                self.assertEqual(Path(error['source']), fixture)
                self.assertEqual(error['source_text'], fixture.read_text(encoding='utf-8'))
                self.assertEqual(error['line'], 1)

    def test_reset_only_removes_demo_tasks_and_rejects_active_workers(self):
        tasks = self.data_dir / 'tasks.json'
        unrelated = self.data_dir / 'keep.txt'
        tasks.write_text('demo data', encoding='utf-8')
        unrelated.write_text('keep', encoding='utf-8')
        self.addCleanup(tasks.unlink, missing_ok=True)
        self.addCleanup(unrelated.unlink, missing_ok=True)

        session = self.create('ask("waiting")')
        self.wait(session, 'waiting_input')
        try:
            with self.assertRaises(HTTPError) as caught:
                self.api('/api/demo-data/reset', {})
            with caught.exception as response:
                self.assertEqual(response.code, 409)
            self.assertEqual(tasks.read_text(encoding='utf-8'), 'demo data')
        finally:
            self.api('/api/control', {'id': session, 'type': 'stop'})
        self.wait(session, 'stopped')
        self.assertEqual(self.api('/api/demo-data/reset', {}), {'ok': True})
        self.assertFalse(tasks.exists())
        self.assertEqual(unrelated.read_text(encoding='utf-8'), 'keep')
        self.assertEqual(self.api('/api/demo-data/reset', {}), {'ok': True})

    def test_debug_and_reconnect(self):
        id=self.create('let a=1\nsay(a)','debug');result=self.wait(id,'paused')
        self.assertEqual(result['events'][-1]['events'][-1]['line'],1)
        self.api('/api/control',{'id':id,'type':'command','value':'next'})
        result=self.wait(id,'paused')
        self.assertEqual(result['events'][-1]['events'][-1]['scopes'][0]['a'],1)
        cursor=len(result['events'])
        self.api('/api/control',{'id':id,'type':'command','value':'continue'})
        self.wait(id,'finished')
        result=self.api(f'/api/events?id={id}&after={cursor}')
        self.assertEqual(result['events'][0]['sequence'],cursor)

    def test_stop_busy_and_waiting(self):
        for source in ('while true {}','ask("input")'):
            id=self.create(source)
            self.api('/api/control',{'id':id,'type':'stop'})
            self.wait(id,'stopped')
            self.assertIsNotNone(self.server.sessions[id].process.poll())

    def test_structure_is_not_execution(self):
        result=self.api('/api/inspect',{'source':'say(1/0)','path':'examples/debug_tour.zzj'})
        self.assertEqual(result['ast']['type'],'Program');self.assertIn('BINARY',result['bytecode'])
        self.assertIn('files',self.api('/api/examples'))
        self.assertIn('workloads',self.api('/api/performance'))


if __name__=='__main__':unittest.main()
