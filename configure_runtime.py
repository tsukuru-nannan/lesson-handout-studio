"""Save a validated machine-local runtime location; never commit this file."""
import argparse,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'app'))
from runtime_paths import resolve,config_file
parser=argparse.ArgumentParser();parser.add_argument('path',help='Installed package folder or dependencies folder');args=parser.parse_args()
os.environ['LESSON_RUNTIME']=str(Path(args.path).resolve())
node,lib=resolve();dep=node.parents[2]
if not (dep/'python/python.exe').is_file():raise SystemExit('Bundled Python missing; configuration not saved.')
config_file().write_text(json.dumps({'runtime_path':str(dep)},indent=2),encoding='utf8')
print('Runtime location saved locally. Run doctor.py next.')
