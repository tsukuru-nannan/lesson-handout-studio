"""Human-readable physical filenames shared by downloads and saved output."""
import json,re
from pathlib import Path

def name(project,role='完成版'):
 p=Path(project);s=json.loads((p/'state.json').read_text(encoding='utf8'))
 alias=p/'表示名.json'
 if role=='完成版' and s.get('kind')!='pptx_edit' and alias.exists():value=json.loads(alias.read_text(encoding='utf8'))['name']
 else:value=s['title']+'（'+('修正版' if role=='完成版' and s.get('kind')=='pptx_edit' else role)+'）'
 value=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',value).rstrip('. ')[:150]
 return value+'.pptx'

def path(project,folder,role='完成版'):
 folder=Path(folder);desired=folder/name(project,role)
 if desired.exists():return desired
 legacy=folder/('original.pptx' if role=='原本' else role+'.pptx')
 if legacy.exists():return legacy
 # Alias may change after creation; a completed folder has one final deck.
 if role=='完成版':
  files=list(folder.glob('*.pptx'))
  if len(files)==1:return files[0]
 return desired
