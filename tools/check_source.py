"""Static distribution checks; intentionally contains no user data."""
from pathlib import Path
import ast
root=Path(__file__).resolve().parents[1]
for p in (root/'app').glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p))
assert (root/'LICENSE').read_text().startswith('MIT License')
assert '"--lan" in sys.argv' in (root/'app/launcher.py').read_text(encoding='utf8')
for p in root.rglob('*'):
 if not p.is_file() or '.git' in p.parts or '.venv' in p.parts or p.name=='runtime.local.json':continue
 assert not {'教材データ','操作練習','.codex'} & set(p.relative_to(root).parts),p
 assert p.suffix.lower() not in {'.pptx','.wav','.mp3','.m4a','.mp4','.png','.jpg','.jsonl','.zip'},p
print('PASS: Python syntax, license, localhost default, excluded private-data categories')
