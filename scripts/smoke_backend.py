"""Run the actual backend on a temporary loopback port, no provider calls."""
import json,os,socket,subprocess,sys,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
with socket.socket() as s:
    s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
proc=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app.main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env={**os.environ,'SI_ALLOWED_ORIGINS':'http://localhost:3000,http://127.0.0.1:3000'})
base=f'http://127.0.0.1:{port}'
try:
    for _ in range(50):
        try:
            with urllib.request.urlopen(urllib.request.Request(base+'/health',headers={'Origin':'http://localhost:3000'}),timeout=.4) as r:
                assert r.status==200 and json.load(r)=={'status':'ok'} and r.headers['Access-Control-Allow-Origin']=='http://localhost:3000'
            break
        except (urllib.error.URLError,TimeoutError):
            if proc.poll() is not None: raise RuntimeError('Backend process stopped')
            time.sleep(.1)
    else: raise RuntimeError('Loopback backend unavailable')
    try: urllib.request.urlopen(base+'/ready',timeout=2)
    except urllib.error.HTTPError as e: assert e.code==503 and json.load(e)['error']['code']=='NOT_READY'
    else: raise AssertionError('Readiness should fail closed')
    print('PASS live loopback HTTP /health=200, explicit CORS, /ready=503')
finally:
    proc.terminate()
    try: proc.wait(timeout=5)
    except subprocess.TimeoutExpired: proc.kill(); proc.wait()
