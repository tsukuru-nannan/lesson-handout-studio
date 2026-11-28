"""Readable filenames and reversible lesson organization."""
from pathlib import Path
import re
import shutil
import studio as m
import jobs


def filename(p):
    alias=p/'表示名.json'
    if alias.exists(): return m.read(alias)['name']+'.pptx'
    return m.read(p/'state.json')['title']+'（完成版）.pptx'


def label(p):
    s=m.read(p/'state.json')
    # Same visible name as the download, no opaque project identifier.
    return filename(p)


def rename(p,name):
    name=name.strip()
    if name.lower().endswith('.pptx'):name=name[:-5]
    if not name or len(name)>100 or re.search(r'[<>:"/\\|?*\x00-\x1f]',name) or name.endswith(('.', ' ')):
        raise ValueError('名前は100文字以内で、\\ / : * ? " < > | を含めず入力してください。')
    m.save(p/'表示名.json',dict(name=name))


def move(p,restore=False):
    root=(m.DATA/('ごみ箱' if restore else '授業')).resolve()
    p=p.resolve()
    if p.parent!=root or not (p/'state.json').is_file():raise ValueError('対象の保存場所を確認できません。')
    if jobs.busy(p):raise ValueError('処理中の授業は移動できません。完了後に操作してください。')
    target=(m.DATA/('授業' if restore else 'ごみ箱')/p.name).resolve()
    if target.exists():raise ValueError('同じ保存先が存在します。上書きせず停止しました。')
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.move(str(p),str(target))
    return target


def manager(st):
    with st.expander('保存済み授業の名前変更・削除'):
        items=sorted((m.DATA/'授業').glob('*/state.json'),key=lambda f:f.stat().st_mtime,reverse=True)
        if items:
            p=Path(st.selectbox('整理する授業',[str(f.parent) for f in items],format_func=lambda v:label(Path(v)),key='manage_lesson'))
            st.caption('保存日時：'+__import__('datetime').datetime.fromtimestamp((p/'state.json').stat().st_mtime).strftime('%Y/%m/%d %H:%M'))
            name=st.text_input('PowerPointのファイル名',value=filename(p),key='rename_'+p.name)
            if st.button('名前を保存'):
                try:rename(p,name)
                except ValueError as exc:st.error(str(exc))
                else:st.rerun()
            checked=st.checkbox('この授業を一覧から削除する（ごみ箱から復元できます）',key='remove_'+p.name)
            if st.button('ごみ箱へ移動',disabled=not checked):
                try:move(p)
                except (ValueError,OSError) as exc:st.error(str(exc))
                else:
                    st.session_state['next_project']='新しい授業';st.rerun()
        trash=sorted((m.DATA/'ごみ箱').glob('*/state.json'),key=lambda f:f.stat().st_mtime,reverse=True)
        if trash:
            p=Path(st.selectbox('ごみ箱',[str(f.parent) for f in trash],format_func=lambda v:label(Path(v)),key='trash_lesson'))
            if st.button('この授業を復元'):
                try:move(p,restore=True)
                except (ValueError,OSError) as exc:st.error(str(exc))
                else:st.rerun()
