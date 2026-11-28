import outputnames
"""Durable local background jobs; browser sessions only display saved status."""
import hashlib
import json
import msvcrt
import os
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
import studio as m


def fingerprint(s):
    return hashlib.sha256(json.dumps(s,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


@contextmanager
def exclusive(p,initial=None):
    with (p/'操作.lock').open('a+b') as f:
        f.seek(0)
        try: msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: raise ValueError('この授業は処理中です。保存済みの進捗を表示しています。')
        try:
            if initial is not None and fingerprint(m.read(p/'state.json'))!=initial:
                raise ValueError('保存内容が更新されました。画面を更新してください。')
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)


def status(p):
    file=p/'job.json'
    return m.read(file) if file.exists() else {}


def busy(p):
    try:
        with exclusive(p): pass
    except ValueError:
        return True
    info=status(p)
    # Cover the short handover between starting a child and its lock acquisition.
    return info.get('state')=='queued' and time.time()-info.get('queued_at',0)<15


def progress(p):
    """Completion-weighted estimate, not elapsed-time or a predicted ETA."""
    s=m.read(p/'state.json')
    sources=s.get('sources',[])
    completed=sum((p/(v['raw'] if v.get('text') else str(Path(v['file']).with_suffix('.whisper.json')))).exists() for v in sources)
    merged=(p/'whisper-original.json').exists()
    percent=25 if merged else 5+int(20*completed/max(len(sources),1))
    figures=[x for x in s.get('pages',[]) if x.get('purpose') and x.get('decision')!='不使用']
    accepted=sum(bool(x['versions']) and ((x['versions'][-1].get('review') or {}).get('fix') is False or (x['versions'][-1]['origin']!='生成AI' and x['decision']=='承認')) for x in figures)
    generated=sum(bool(x['versions']) for x in figures)
    if s.get('ready'):
        percent=40+int(45*(accepted+0.25*(generated-accepted))/len(figures)) if figures else 85
        if accepted==len(figures):
            import explanations
            explained=sum(explanations.body(x) is not None for x in figures)
            percent=85+int(5*explained/max(len(figures),1))
            if 'PowerPoint' in status(p).get('step',''): percent=95
    marker=p/'automatic-final.json'
    if marker.exists():
        last=m.read(marker)
        if last.get('revision')==fingerprint(s) and outputnames.path(p,p/'出力'/last.get('folder','')).exists(): percent=100
    return dict(percent=percent,images=accepted,total_images=len(figures),sources=len(sources),transcribed=len(sources) if merged else completed)


def start(p):
    if busy(p): return
    with exclusive(p):
        info=status(p)
        if info.get('state')=='queued' and time.time()-info.get('queued_at',0)<15: return
        token=uuid.uuid4().hex
        m.save(p/'job.json',dict(state='queued',step='作成準備',token=token,queued_at=time.time()))
        try:
            with (p/'worker.log').open('ab') as log:
                subprocess.Popen([sys.executable,str(Path(__file__).resolve()),str(p.resolve()),token],
                    cwd=Path(__file__).parent,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0),
                    close_fds=True)
        except Exception:
            m.save(p/'job.json',dict(state='error',step='作成処理を起動できませんでした'))
            raise


def execute(p,token):
    import workflow
    # start() holds the same lock briefly while creating this child.
    for attempt in range(50):
        try:
            with exclusive(p):
                info=status(p)
                if info.get('token')!=token: return
                step='作成準備'
                def report(message):
                    nonlocal step
                    step=message
                    m.save(p/'job.json',dict(state='running',step=step,token=token,updated=m.now()))
                    m.log(p,step)
                try:
                    report(step)
                    s=m.read(p/'state.json')
                    if s.get('kind')=='pptx_edit':
                        import pptx_edit
                        out=pptx_edit.build(p,s,report)
                    else:
                        out=workflow.build(p,s,report)
                    m.save(p/'automatic-final.json',dict(folder=out.name,revision=fingerprint(s),
                        images=sum(bool(x['image']) for x in m.read(out/'根拠.json')['pages'])))
                    (p/'作成エラー.txt').unlink(missing_ok=True)
                    m.save(p/'job.json',dict(state='complete',step='完成版ができました',token=token,updated=m.now()))
                except Exception as exc:
                    detail=step+' で停止しました。\n'+str(exc)
                    (p/'作成エラー.txt').write_text(detail,encoding='utf-8')
                    m.log(p,'エラー　'+detail)
                    m.save(p/'job.json',dict(state='error',step=detail,token=token,updated=m.now()))
                return
        except ValueError:
            time.sleep(0.1)


if __name__=='__main__':
    execute(Path(sys.argv[1]),sys.argv[2])
