"""Opt-in live AI test. Consumes the user's AI allowance; stores no classroom data.
Usage: python tools/smoke_test.py --workdir PATH_OUTSIDE_REPOSITORY
Rerun with the same workdir to resume. Never run automatically in CI.
"""
import argparse,json,os,sys,zipfile
from io import BytesIO
from pathlib import Path
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workdir',required=True)
args=parser.parse_args();work=Path(args.workdir).resolve()
if work==root or root in work.parents:raise SystemExit('Choose a test output folder outside the repository.')
work.mkdir(parents=True,exist_ok=True);os.environ['LESSON_DATA']=str(work/'data')
sys.path.insert(0,str(root/'app'))
import studio as m,workflow
marker=work/'project.txt'
if marker.exists():p=Path(marker.read_text(encoding='utf8'))
else:
 f=BytesIO((root/'tests/fixtures/lines.srt').read_bytes());f.name='線の意味を説明する練習.srt'
 p=workflow.receive([f]);marker.write_text(str(p),encoding='utf8')
s=m.read(p/'state.json');out=workflow.build(p,s,lambda text:print(text,flush=True));files=list(out.glob('*.pptx'))
assert len(files)==1
with zipfile.ZipFile(files[0]) as z:
 slides=[n for n in z.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml')]
 media=[n for n in z.namelist() if n.startswith('ppt/media/')]
 assert slides and media,'Expected both slides and images'
 previews=list(out.glob('page-*.png'));assert len(previews)==len(slides)
result=dict(output=str(files[0]),slides=len(slides),media=len(media),previews=len(previews),warnings=s.get('output_warnings',[]))
(work/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False,indent=2))
print('Inspect every preview visually. This test does not establish technical correctness of AI illustrations.')
