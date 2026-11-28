"""Independent Windows install smoke test; makes no AI requests."""
import json,os,platform,socket,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'app'))
assert os.name=='nt','Run this test on Windows'
with tempfile.TemporaryDirectory(prefix='lesson-install-') as tmp:
 os.environ['LESSON_DATA']=str(Path(tmp)/'data')
 from streamlit.testing.v1 import AppTest
 app=AppTest.from_file(str(root/'app/app.py')).run(timeout=60)
 assert not app.exception,app.exception
 assert any(v.label=='作業を選ぶ' for v in app.radio),'Work selection missing'
 next(v for v in app.radio if v.label=='作業を選ぶ').set_value('PowerPointをブラッシュアップ').run(timeout=60)
 assert not app.exception,app.exception
 # Test transcript ingestion independently of AI and Whisper.
 from io import BytesIO
 import workflow,studio as m
 f=BytesIO((root/'tests/fixtures/lines.srt').read_bytes());f.name='Synthetic lesson.srt'
 p=workflow.receive([f]);s=m.read(p/'state.json');workflow.prepare(p,s,lambda _:None)
 assert len(m.read(p/'whisper-original.json')['segments'])==3
 # Start the actual HTTP service on loopback; no runtime/login is needed for this layer.
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 log=Path(tmp)/'server.log'
 with log.open('w',encoding='utf8') as output:
  proc=subprocess.Popen([sys.executable,'-m','streamlit','run',str(root/'app/app.py'),'--server.address','127.0.0.1','--server.port',str(port),'--server.headless','true','--browser.gatherUsageStats','false'],stdout=output,stderr=subprocess.STDOUT,env=os.environ.copy())
  try:
   healthy=False
   for _ in range(60):
    if proc.poll() is not None:raise AssertionError('Server exited: '+log.read_text(encoding='utf8'))
    try:
     with urllib.request.urlopen(f'http://127.0.0.1:{port}/_stcore/health',timeout=2) as response:healthy=response.status==200
     if healthy:break
    except OSError:time.sleep(1)
   assert healthy,'HTTP health check timed out'
  finally:
   proc.terminate()
   try:proc.wait(timeout=15)
   except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=10)
print(json.dumps({'windows':platform.platform(),'python':platform.python_version(),'checks':['lesson screen','PPTX upload screen','SRT ingestion','HTTP service health'],'not_tested':['Codex login','image generation','PPTX export','Whisper audio']},indent=2))
