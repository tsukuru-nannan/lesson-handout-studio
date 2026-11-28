"""Read-only checks, including actual executable startup; no paid AI calls."""
import importlib.util,os,shutil,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'app'))
failures=[]
def check(label,ok,required=True):
 print(('OK   ' if ok else 'MISS ')+label,flush=True)
 if required and not ok:failures.append(label)
def probe(args):
 try:return subprocess.run(args,capture_output=True,text=True,errors='replace',timeout=25).returncode==0
 except (OSError,subprocess.TimeoutExpired):return False
check('Windows',os.name=='nt')
for module in ('streamlit','PIL'):check(module,importlib.util.find_spec(module) is not None)
for exe in ('whisper','ffmpeg'):check(exe+' (audio input only)',bool(shutil.which(exe)),False)
try:
 from runtime_paths import resolve
 node,lib=resolve();check('PPTX runtime paths',True)
 check('Node executable starts',probe([str(node),'--version']))
 check('PPTX JavaScript library imports',probe([str(node),'--input-type=module','-e','import {pathToFileURL} from "node:url"; await import(pathToFileURL(process.argv[1]).href)',str(lib)]))
 python=node.parents[2]/'python/python.exe'
 check('PPTX Python imports',probe([str(python),'-c','import pptx,lxml,PIL']))
except (OSError,ValueError):check('PPTX runtime paths: run configure_runtime.py',False)
try:
 import chatgpt_bridge
 exe=chatgpt_bridge.executable();check('Codex executable exists',Path(exe).is_file())
 check('Codex login status (no AI calls)',probe([str(exe),'login','status']))
except (OSError,ValueError):check('Codex executable',False)
print('Full image generation and PPTX export still need an end-to-end test.')
raise SystemExit(1 if failures else 0)
