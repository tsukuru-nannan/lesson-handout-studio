"""Read-only environment checks. Does not install software or print secrets."""
import importlib.util,os,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'app'))
failures=[]
def check(label,ok,required=True):
 print(('OK   ' if ok else 'MISS ')+label)
 if required and not ok:failures.append(label)
check('Windows',os.name=='nt')
for module in ('streamlit','PIL'):check(module,importlib.util.find_spec(module) is not None)
for exe in ('whisper','ffmpeg'):check(exe+' (audio only)',bool(shutil.which(exe)),False)
if not failures:
 try:
  import studio,chatgpt_bridge
  node,lib=studio.runtime();check('PPTX Node/library runtime',node.is_file() and lib.is_file())
  check('PPTX Python runtime',(node.parents[2]/'python/python.exe').is_file())
  check('Codex CLI executable',Path(chatgpt_bridge.executable()).is_file())
 except (OSError,ValueError):check('Codex/PPTX runtime (see README)',False)
print('No AI calls were made. Login, image generation and full export still require a functional test.')
raise SystemExit(1 if failures else 0)
