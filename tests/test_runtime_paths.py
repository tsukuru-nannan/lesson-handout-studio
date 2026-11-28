import os,sys,tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import runtime_paths as r
class Discovery(unittest.TestCase):
 def test_package_and_dependencies(self):
  with tempfile.TemporaryDirectory() as d:
   package=Path(d);dep=package/'dependencies'
   for name in ['node/bin/node.exe','node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs']:
    f=dep/name;f.parent.mkdir(parents=True,exist_ok=True);f.touch()
   for choice in [package,dep]:
    with patch.dict(os.environ,{'LESSON_RUNTIME':str(choice)}):self.assertEqual(r.resolve()[0],dep/'node/bin/node.exe')
   config=package/'local.json';config.write_text(json.dumps({'runtime_path':str(dep)}))
   with patch.dict(os.environ,{},clear=True),patch.object(r,'config_file',return_value=config),patch.object(r.subprocess,'run',side_effect=AssertionError('Must not query package registry')):
    self.assertEqual(r.resolve()[0],dep/'node/bin/node.exe')
 def test_missing_explicit_path_does_not_silently_fall_back(self):
  with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'LESSON_RUNTIME':d}):
   with self.assertRaises(ValueError):r.resolve()
if __name__=='__main__':unittest.main()
