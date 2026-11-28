import outputnames
from pathlib import Path
import uuid
import streamlit as st
import studio as m
import jobs
import pptx_edit as edit


def render():
    st.title('PowerPointをブラッシュアップ')
    st.write('ページを選び、本文の書き換えや説明・図の追加を指定してください。元ファイルは残ります。')
    files=sorted((m.DATA/'PowerPoint編集').glob('*/state.json'),key=lambda f:f.stat().st_mtime,reverse=True)
    options=['新しくアップロード']+[str(f.parent) for f in files]
    if st.session_state.get('pptx_next'):
        st.session_state['pptx_project']=st.session_state.pop('pptx_next')
    selected=st.selectbox('編集するPowerPoint',options,key='pptx_project',format_func=lambda v:v if v==options[0] else m.read(Path(v)/'state.json')['title']+'.pptx')
    if selected==options[0]:
        upload=st.file_uploader('PowerPoint（.pptx）',type=['pptx'],key='pptx_upload')
        if upload:
            try:p=edit.receive(upload)
            except (ValueError,OSError) as exc:st.error(str(exc))
            else:st.session_state['pptx_next']=str(p);st.rerun()
        return
    p=Path(selected);s=m.read(p/'state.json')
    if jobs.busy(p):
        st.info('編集処理中です。ブラウザを閉じても続行します。')
        @st.fragment(run_every='3s')
        def progress():
            fresh=m.read(p/'state.json');st.progress(min(fresh.get('edit_progress',0),99)/100)
            st.write(jobs.status(p).get('step','準備中'))
            if not jobs.busy(p):st.rerun()
        progress();return
    if (p/'作成エラー.txt').exists():
        st.error((p/'作成エラー.txt').read_text(encoding='utf8'))
        if st.button('保存済みの続きから再開'):jobs.start(p);st.rerun()
    current=p/s['working_file']
    if s['history']:
        st.download_button('修正版PowerPointを保存',current.read_bytes(),s['title']+'（修正版）.pptx',type='primary')
        for warning in s.get('output_warnings',[]):st.warning(warning)
    st.subheader('全ページの重要箇所を強調')
    st.caption('本文の重要箇所を最大6箇所・40％以内で赤太字にし、注意点には下線も重ねます。文字をMeiryoにします。文章・図・配置を保ち、別の版として保存します。画像内の文字は対象外です。選定にはChatGPTの利用枠を使用します。')
    if st.button('全ページに赤字・下線を付ける'):
        try:
            with jobs.exclusive(p,jobs.fingerprint(s)):
                s.update(request=dict(id=uuid.uuid4().hex,base=s['working_file'],mode='emphasis',page=1,image=False,instruction='全ページの重要箇所を強調'),pages=[],edit_progress=5)
                m.save(p/'state.json',s)
                (p/'作成エラー.txt').unlink(missing_ok=True)
            jobs.start(p);st.rerun()
        except (ValueError,OSError) as exc:st.error(str(exc))
    slides=edit.scan(current)
    page=st.selectbox('編集するページ',range(1,len(slides)+1),format_func=lambda i:f"{i}ページ：{slides[i-1]['title']}")
    st.caption('現在のページの文章')
    st.text(slides[page-1]['text'][:2500] or 'このページは画像中心です。プレビューで確認できます。')
    with st.expander('対象ページをプレビュー'):
        if st.button('プレビューを表示'):
            folder=p/'preview'/('current-'+str(len(s['history'])))
            try:
                with st.spinner('ページを画像化しています'):edit.preview(current,folder,page)
                st.image(str(folder/f'page-{page:04}.png'))
            except Exception as exc:st.error(str(exc))
    st.subheader('このページへの追加・編集指示')
    mode=st.radio('編集方法',['本文を書き換える','対象ページの次に補足ページを追加','対象ページ内に追加'])
    boxes=slides[page-1]['boxes'];selected_ids=[]
    if mode=='本文を書き換える':
        selected_ids=st.multiselect('書き換える文章（複数選択できます）',[b['id'] for b in boxes],format_func=lambda v:next(b['text'][:100] for b in boxes if b['id']==v))
        st.caption('選んだ文章を同じ場所で置き換えます。図とその他の文章は保持します。重要箇所の赤字・下線も指示できます。')
    with st.form('pptx_instruction'):
        instruction=st.text_area('変更・追加したい内容',placeholder='例：ボールねじの内部にあるボールの役割を説明し、内部が見える図を追加して。')
        if mode=='対象ページ内に追加':st.caption('ページ内への追加では元の内容を左側に縮小し、右側に追記します。文字の大きさを保つ場合は補足ページを選んでください。')
        need_image=False if mode=='本文を書き換える' else st.checkbox('説明に合う図を生成する',value=True)
        provided=None if mode=='本文を書き換える' else st.file_uploader('手持ち画像を使う場合（任意）',type=['png','jpg','jpeg'],key='pptx_provided')
        submit=st.form_submit_button('この内容で修正版を作る',type='primary')
    if submit:
        if mode=='本文を書き換える' and not selected_ids:st.error('書き換える文章を選んでください。');return
        if not instruction.strip():st.error('追加したい内容を入力してください。');return
        try:
            with jobs.exclusive(p,jobs.fingerprint(s)):
                request=dict(id=uuid.uuid4().hex,base=s['working_file'],page=page,instruction=instruction.strip(),target_ids=selected_ids,mode='replace' if mode=='本文を書き換える' else 'same' if mode=='対象ページ内に追加' else 'after',image=need_image)
                if provided:
                    from PIL import Image,ImageOps
                    path=p/('provided-'+request['id']+'.png')
                    with Image.open(provided) as im:ImageOps.exif_transpose(im).convert('RGB').save(path)
                    request['provided']=path.name
                s.update(request=request,pages=[],edit_progress=5)
                m.save(p/'state.json',s)
                (p/'作成エラー.txt').unlink(missing_ok=True)
            jobs.start(p);st.rerun()
        except (ValueError,OSError) as exc:st.error(str(exc))
    with st.expander('変更履歴・元ファイル'):
        st.download_button('アップロードした原本を保存',(p/s.get('original_file','original.pptx')).read_bytes(),s['title']+'（原本）.pptx')
        for i,item in enumerate(reversed(s['history'])):
            st.write(item['time'],f"{item['page']}ページ",item['instruction'])
            st.download_button('この版を保存',(p/item['output']).read_bytes(),s['title']+f'（履歴{i+1}）.pptx',key='history'+str(i))
