import argparse
import json
import math
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .navigation import Navigator
from .perception import Reporter
from .interfaces import geographic
from .assistant import answer

ROOT=Path(__file__).resolve().parents[1]


class Mission:
    def __init__(self,backend,synthetic=False):
        self.backend=backend; self.synthetic=synthetic
        self.nav=Navigator(); self.reporter=Reporter(); self.lock=threading.RLock()
        self.image=None; self.error=None; self.observation=None

    def tick(self):
        with self.lock:
            o=self.backend.observe(); self.observation=o
            command=self.nav.step(o)
            self.backend.advance(command)
            if self.synthetic and self.nav.state=='searching':
                for x,y,confidence in self.backend.synthetic_detections():
                    self.reporter.add(x,y,confidence,'synthetic-fallback',distance_method='synthetic noisy simulator observation')
            self.image=self.backend.camera()

    def snapshot(self):
        with self.lock:
            o=self.observation
            if o is not None and not o.valid(): o=None
            lat,lon=geographic(o.x,o.y) if o else (None,None)
            return dict(mode=self.backend.label,status=self.nav.state,reason=self.nav.reason,error=self.error,
                        position=dict(x=o.x,y=o.y,yaw=o.yaw,latitude=lat,longitude=lon) if o else None,
                        time=o.t if o else 0,reports=list(self.reporter.reports),trajectory=list(self.nav.trajectory),
                        obstacles=[[x*2,y*2] for x,y in self.nav.occupied],coverage=[[x*2,y*2] for x,y in self.nav.seen],
                        bounds=self.nav.bounds,base=self.nav.base,warning='HACKATHON PROTOTYPE — NOT FOR RESCUE DISPATCH')


def serve(mission,port=8080):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def send(self,status,body,kind='application/json'):
            self.send_response(status); self.send_header('Content-Type',kind)
            self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            if self.path=='/api/state': return self.send(200,json.dumps(mission.snapshot(),allow_nan=False).encode())
            if self.path=='/api/camera':
                import cv2
                with mission.lock:
                    image=mission.image
                    if image is None: return self.send(503,b'No camera frame','text/plain')
                    ok,data=cv2.imencode('.jpg',image)
                return self.send(200,data.tobytes(),'image/jpeg')
            path=ROOT/'dashboard'/'index.html'
            if self.path=='/': return self.send(200,path.read_bytes(),'text/html; charset=utf-8')
            self.send(404,b'Not found','text/plain')
        def do_POST(self):
            if self.headers.get('Origin') and self.headers['Origin']!=f'http://{self.headers.get("Host")}': return self.send(403,b'{}')
            try:
                length=int(self.headers.get('Content-Length',0))
                if not 0<length<=8192: raise ValueError('Invalid body length')
                data=json.loads(self.rfile.read(length))
                if self.path=='/api/control':
                    command=data['command']
                    if command not in ('start','pause','return','estop'): raise ValueError('Unknown command')
                    with mission.lock:
                        mission.nav.command(command)
                        if command in ('pause','estop'):
                            from .interfaces import Thrust
                            mission.backend.advance(Thrust())
                    return self.send(200,json.dumps(mission.snapshot()).encode())
                if self.path=='/api/assistant':
                    snapshot=mission.snapshot()
                    safe={k:snapshot[k] for k in ('mode','status','reason','reports','time','warning')}
                    safe['observed_grid_cells']=len(snapshot['coverage'])
                    return self.send(200,json.dumps(answer(str(data['question']),safe)).encode())
                self.send(404,b'{}')
            except (ValueError,KeyError,TypeError): self.send(400,b'{"error":"Invalid request"}')
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print(f'Storm Copilot listening on http://127.0.0.1:{port}',flush=True)
    return server


def main():
    p=argparse.ArgumentParser(); p.add_argument('--seed',type=int,default=11); p.add_argument('--port',type=int,default=8080)
    args=p.parse_args()
    from simulation.test_environment.generate import scenario
    from .fallback import Fallback
    mission=Mission(Fallback(scenario(args.seed)),synthetic=True)
    stop=threading.Event()
    def loop():
        while not stop.wait(.1):
            try: mission.tick()
            except Exception as exc:
                mission.error=str(exc); mission.nav.command('estop')
    thread=threading.Thread(target=loop,daemon=True); thread.start()
    try: serve(mission,args.port).serve_forever()
    finally: stop.set(); thread.join(timeout=2)

if __name__=='__main__': main()
