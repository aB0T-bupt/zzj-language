"""Real HTTP + worker integration checks, isolated from personal task data."""
import json
import sys
import threading
import time
import unittest
from pathlib import Path
from urllib.request import Request,urlopen
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from zzj.demo.server import Server


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=Server(('127.0.0.1',0))
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close()

    def api(self,path,data=None):
        request=Request(self.base+path,data=json.dumps(data).encode() if data else None,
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
