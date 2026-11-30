"""Launch the offline graphical acceptance workbench."""
import argparse
import sys
import webbrowser
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from zzj.demo.server import Server, ROOT, DATA

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--project', type=Path, default=ROOT, help='ZZJ project directory')
    args=parser.parse_args()
    project = args.project.resolve()
    if not project.is_dir():
        parser.error('project directory does not exist')
    with Server(('127.0.0.1',args.port), workspace=project,
                data_dir=DATA if project == ROOT else project/'.zzj-data') as server:
        url=f'http://127.0.0.1:{server.server_port}'
        print(url,flush=True)
        if not args.no_browser: webbrowser.open(url)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
