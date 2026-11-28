"""Discover an installed runtime without relying on directory enumeration rights."""
import json,os,subprocess
from pathlib import Path

def config_file():return Path(__file__).resolve().parents[1]/'runtime.local.json'

def candidates():
 explicit=os.environ.get('LESSON_RUNTIME')
 if explicit:return [Path(explicit)]
 config=config_file()
 if config.exists():
  try:value=json.loads(config.read_text(encoding='utf8'))['runtime_path']
  except (ValueError,KeyError):raise ValueError('runtime.local.json is invalid; run configure_runtime.py again.')
  return [Path(value)]
 roots=[]
 try:
  cp=subprocess.run(['powershell','-NoProfile','-Command','(Get-AppxPackage OpenAI.CodexPrimaryRuntime* | Sort-Object Version -Descending | Select-Object -First 1).InstallLocation'],capture_output=True,text=True,errors='replace',timeout=15)
  if cp.returncode==0 and cp.stdout.strip():roots.append(Path(cp.stdout.strip()))
 except (OSError,subprocess.TimeoutExpired):pass
 try:roots.extend(sorted(Path('C:/Program Files/WindowsApps').glob('OpenAI.CodexPrimaryRuntime*'),reverse=True))
 except OSError:pass
 return roots

def resolve():
 for root in candidates():
  for dep in [root/'dependencies',root]:
   node=dep/'node/bin/node.exe';lib=dep/'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs'
   if node.is_file() and lib.is_file():return node,lib
 raise ValueError('PowerPoint runtime not found. Run configure_runtime.py with the installed runtime package folder or its dependencies folder. See README.')
