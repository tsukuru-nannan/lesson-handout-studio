import outputnames
import hashlib
import json
import msvcrt
import os
import shutil
import uuid
from contextlib import contextmanager
from pathlib import Path
import streamlit as st
import studio as m
import workflow
import jobs
import explanations
import library
from jobs import fingerprint, exclusive

st.set_page_config(page_title="授業レジュメ工房",page_icon="📐",layout="wide",initial_sidebar_state="collapsed")
m.DATA.mkdir(parents=True,exist_ok=True)

def action(label,func):
    try:
        with exclusive(p,initial), st.spinner(label):
            m.log(p,label)
            func()
            m.log(p,"完了　"+label)
    except Exception as e:
        m.log(p,"エラー　"+str(e))
        st.error(str(e))
        st.stop()
    st.toast("保存しました")
    st.rerun()

def persist():
    m.save(p/"state.json",s)

def demo():
    base=m.HERE/"操作練習"
    with (base/"音声.wav").open("rb") as f:
        project=m.create("操作練習｜チャックと丸棒",f,"音声.wav")
    shutil.copyfile(base/"原文.json",project/"whisper-original.json")
    state=m.read(project/"state.json")
    state.update(ready=True,pages=m.validate(m.read(base/"練習原稿.json"),list(enumerate(m.read(base/"原文.json")["segments"]))))
    figure=next(x for x in state["pages"] if x["purpose"])
    m.version(project,state,figure,(base/"チャック.png").read_bytes(),"生成AI","練習用にChatGPTで生成した初版")
    m.record_review(project,state,figure,dict(fix=False,notes="丸棒はチャック正面の中央付近から右へ伸び、上と手前の爪は外周に接して見えます。奥側の接触面は棒に隠れています。中心軸の厳密な一致や把握力は、この斜視図だけでは判定できません。"))
    m.save(project/"state.json",state)
    return project

if "next_mode" in st.session_state:
    st.session_state["work_mode"]=st.session_state.pop("next_mode")
mode=st.radio("作業を選ぶ",["授業資料を作る・再開する","PowerPointをブラッシュアップ"],horizontal=True,key="work_mode")
if mode=="PowerPointをブラッシュアップ":
    import pptx_ui
    pptx_ui.render()
    st.stop()

if "next_project" in st.session_state:
    st.session_state["project"]=st.session_state.pop("next_project")
projects=sorted((m.DATA/"授業").glob("*/state.json"),key=lambda v:v.stat().st_mtime,reverse=True)
with st.sidebar:
    st.title("授業レジュメ工房")
    if st.button("保存済み授業を整理"):
        st.session_state["next_project"]="新しい授業"
        st.rerun()
    if os.environ.get("LESSON_LAN_URL"):
        st.caption("同じWi-Fiのスマホから接続")
        st.code(os.environ["LESSON_LAN_URL"],language=None)
    choices=["新しい授業"]+[str(f.parent) for f in projects]
    selected=st.selectbox("授業を開く",choices,key="project",format_func=lambda v:v if v==choices[0] else library.label(Path(v)))
    st.caption("保存場所")
    st.code(str(m.DATA),language=None)
    st.caption("音声認識・編集・PowerPoint出力はローカルで処理します。本文整理・図の生成・点検は、CodexのChatGPTログインを使って依頼します。授業名・該当発話・対象図を送信し、契約の利用枠を消費します。APIキーは不要です。")
    st.link_button("ChatGPTを開く","https://chatgpt.com/")

def open_project(project, auto=False):
    st.session_state["next_project"]=str(project)
    if auto:
        st.session_state["build_once"]=str(project)
    st.rerun()

if selected==choices[0]:
    st.title("授業資料を作る")
    st.write("文字起こし・録音はまとめて入れてください。既存PowerPointを編集する場合は.pptxを1本入れてください。")
    st.caption("ファイル名順にまとめ、授業全体の重複を整理して、内容に応じた枚数の画像入りPowerPointを作ります。音声はPCで文字起こしし、本文と図はChatGPTで作成します。")
    if projects:
        with st.expander("保存済みの授業から再開",expanded=True):
            resume=st.selectbox("再開する授業",[str(f.parent) for f in projects],
                format_func=lambda v:library.label(Path(v)),key="resume_lesson")
            if st.button("この授業の続きへ",type="primary"): open_project(Path(resume))
            st.caption("ファイルをもう一度アップロードする必要はありません。保存済みの本文・画像を使います。")
    library.manager(st)
    uploads=st.file_uploader("文字起こし・録音・PowerPointファイル",type=list(workflow.TEXT+workflow.AUDIO)+["pptx"],
                             accept_multiple_files=True, label_visibility="collapsed")
    if uploads:
        try:
            decks=[f for f in uploads if Path(f.name).suffix.lower()==".pptx"]
            if decks:
                if len(uploads)!=1:raise ValueError("PowerPointの編集は.pptxを1本だけ選んでください。")
                import pptx_edit
                project=pptx_edit.receive(decks[0])
                st.session_state["pptx_next"]=str(project)
                st.session_state["next_mode"]="PowerPointをブラッシュアップ"
                st.rerun()
            else:
                open_project(workflow.receive(uploads),auto=True)
        except (OSError,ValueError,TypeError) as e:
            st.error(str(e))
    with st.expander("大きな録音・操作練習"):
        paths=st.text_area("録音ファイルのパス（1行に1件）")
        if st.button("パスから作成",disabled=not paths.strip()):
            from contextlib import ExitStack
            try:
                with ExitStack() as stack:
                    files=[stack.enter_context(Path(v.strip().strip('"')).open("rb")) for v in paths.splitlines() if v.strip()]
                    open_project(workflow.receive(files),auto=True)
            except (OSError,ValueError,TypeError) as e: st.error(str(e))
        if (m.HERE/"操作練習").exists() and st.button("操作練習用の授業を開く"): open_project(demo())
    st.stop()

p=Path(selected)
s=m.read(p/"state.json")
initial=fingerprint(s)
st.title(s["title"])
raw=p/"whisper-original.json"
if "sources" in s:
    if st.button("元の資料を残して、図中心の版を作る",disabled=jobs.busy(p)):
        open_project(workflow.compact_copy(p,s),auto=True)
    marker=p/"automatic-final.json"
    last=m.read(marker) if marker.exists() else {}
    current=last.get("revision")==initial and outputnames.path(p,p/"出力"/last.get("folder","")).is_file()
    if st.session_state.pop("build_once",None)==str(p) and not current:
        try: jobs.start(p)
        except Exception as exc: st.error(str(exc))
        else: st.rerun()
    if jobs.busy(p):
        st.info("作成中です。ブラウザを閉じても処理を続けます。PCの電源とネット接続を維持してください。")
        @st.fragment(run_every="3s")
        def job_progress():
            v=jobs.progress(p)
            st.progress(v['percent']/100,text=f"進捗の目安 {v['percent']}％")
            st.write(jobs.status(p).get("step","処理中"))
            st.caption(f"文字起こし {v['transcribed']}/{v['sources']} ファイル完了　画像点検 {v['images']}/{v['total_images']} 枚合格")
            st.caption("工程の完了状況による目安です。残り時間を表す割合ではありません。")
            if not jobs.busy(p): st.rerun()
        job_progress()
        st.caption("この授業は自動保存されています。画面を閉じた場合は、起動画面の「保存済みの授業から再開」から開けます。")
        st.stop()
    v=jobs.progress(p)
    st.progress(v['percent']/100,text=f"進捗の目安 {v['percent']}％")
    st.caption(f"画像点検 {v['images']}/{v['total_images']} 枚合格")
    if current:
        file=outputnames.path(p,p/"出力"/last["folder"])
        st.success(f'PowerPointが完成しました　掲載画像 {last["images"]} 枚')
        if s.get("output_warnings"):
            st.warning(f"{len(s['output_warnings'])}図は未掲載です。合格済みの画像と本文で出力しました。")
            with st.expander("未掲載の図と処理記録"):
                for warning in s["output_warnings"]: st.write(warning)
                for warning in s.get("processing_warnings",[]): st.caption(warning)
            if st.button("未掲載の図だけ再試行",key="retry_missing"):
                def retry_missing():
                    (p/"automatic-final.json").unlink(missing_ok=True)
                    st.session_state["build_once"]=str(p)
                action("未掲載の図を再試行",retry_missing)
        if not last["images"]: st.info("掲載条件を満たす画像がなかったため、本文と表で出力しました。")
        st.download_button("完成版PowerPointを保存",file.read_bytes(),library.filename(p),type="primary")
        with st.expander("スライドを見る"):
            for pic in sorted(file.parent.glob("page-*.png")): st.image(str(pic))
    else:
        st.info("保存済みの工程から再開できます。取り込んだ原文・完成した本文・合格済み画像は再利用します。")
        if (p/"作成エラー.txt").exists():
            st.error((p/"作成エラー.txt").read_text(encoding="utf8"))
        if st.button("保存済みの続きから作成",type="primary"):
            st.session_state["build_once"]=str(p)
            st.rerun()
    with st.expander("取り込んだファイル"):
        for source in s["sources"]:
            st.write(source["name"]+("　／　"+source["audio_name"] if source.get("audio_name") else ""))
    if not st.toggle("本文・画像を確認、編集する",key="review"+p.name):
        st.stop()
stage=st.radio("工程",["音声・原文","本文の確認","画像の確認","PowerPoint出力"],index=1 if s.get("ready") else 0,horizontal=True,key="stage"+p.name)

if stage=="音声・原文":
    if "sources" in s:
        st.caption("各発話の時刻は、元の録音の先頭からの時刻です。")
    elif s.get("source_name"):
        st.success("文字起こし取り込み済み　"+s["source_name"])
    else:
        st.subheader("音声認識")
        st.caption("Whisperは日本語で認識します。保存済みモデルを選ぶとそのまま利用できます。")
        cached=sorted(f.stem for f in m.CACHE.glob("*.pt"))
        options=list(dict.fromkeys(["medium"]+cached))
        model=st.selectbox("Whisperモデル",options,index=0 if "medium" in cached or not cached else options.index(cached[0]))
        download=model not in cached and not raw.exists()
        allow=st.checkbox("未保存のモデルをダウンロードして使用する") if download else True
        if st.button("文字起こしを開始",disabled=raw.exists() or not allow):
            action("Whisperで文字起こし中",lambda:m.transcribe(p,model))
    if raw.exists():
        segments=m.read(raw)["segments"]
        st.success(f"原文保存済み　{len(segments)} 発話")
        with st.expander("原文を見る"):
            for seg in segments: st.write(seg.get("source",""),m.stamp(seg["start"]),seg["text"])
        st.subheader("本文と図案")
        st.write("授業名と発話テキストをChatGPTへ送信します。完了した区間は保存されます。")
        st.caption(f'保存済み {s["chunks"]} 区間')
        if st.button("本文・図案を生成／再開（ChatGPT）",disabled=s.get("ready",False)):
            def draft():
                (workflow.compact.draft if s.get("compact") else m.draft)(p,s,st.empty().info)
            action("本文を作成",draft)
        if s.get("compact") and not s.get("ready"):
            with st.expander("通常のChatGPT画面で本文を作る"):
                st.code(workflow.compact.PLAN+"\n"+m.draft_input(s,list(enumerate(segments))),language=None)
                reply=st.text_area("授業全体の本文JSON",key="whole"+p.name)
                if st.button("授業全体の原稿を取り込む",disabled=not reply.strip()):
                    def ingest_whole():
                        data=m.bridge.parse(reply)
                        pages=workflow.compact.accept(data,list(enumerate(segments)))
                        s.update(ready=True,pages=pages,title=str(data.get("title") or s["title"])[:65])
                        persist()
                    action("授業全体の原稿を取り込み",ingest_whole)
        elif not s.get("ready"):
            groups=list(m.chunks(segments))
            group=groups[s["chunks"]] if s["chunks"]<len(groups) else []
            if group:
                with st.expander("通常のChatGPT画面で本文を作る"):
                    st.write("依頼文をコピーしてChatGPTに送り、返ってきたJSONを下欄に貼り付けます。")
                    st.code(m.RULES+"\n"+m.draft_input(s,group),language=None)
                    reply=st.text_area("ChatGPTからの本文JSON",key="answer"+p.name+str(s["chunks"]))
                    if st.button("この区間の本文を取り込む",disabled=not reply.strip()):
                        def ingest():
                            s["pages"].extend(m.validate(m.bridge.parse(reply)["pages"],group))
                            s["chunks"]+=1
                            if s["chunks"]==len(groups):
                                s["ready"]=True
                                s["pages"].sort(key=lambda x:m.KINDS.index(x["kind"]))
                            persist()
                        action("ChatGPTの本文を取り込み",ingest)
    with st.expander("処理記録",expanded=True): st.text((p/"処理記録.txt").read_text(encoding="utf-8")[-4500:])

elif not s.get("ready"):
    st.info("「音声・原文」で文字起こしと本文の生成を完了してください。")

elif stage=="本文の確認":
    pages=s["pages"]
    st.caption(f'本文確認済み {sum(x["confirmed"] for x in pages)} / {len(pages)}')
    idx=st.selectbox("編集するページ",range(len(pages)),format_func=lambda i:f'{i+1}. {pages[i]["kind"]} ｜ {pages[i]["title"]}')
    x=pages[idx]
    for flag in x["flags"]: st.warning("要確認　"+flag)
    segments=m.read(raw)["segments"]
    with st.expander("根拠の発話と音声",expanded=True):
        ref=st.selectbox("根拠発話を選ぶ",x["refs"],format_func=lambda i:m.stamp(segments[i]["start"])+"　"+segments[i]["text"],key=x["id"]+"play")
        seg=segments[ref]
        st.write(seg["text"])
        audio_file=seg.get("audio",s.get("audio"))
        if seg.get("source"): st.caption("元ファイル　"+seg["source"])
        if not audio_file or seg["start"] is None:
            st.caption("区間再生には、録音と開始・終了時刻のある発話が必要です。")
            if seg["start"] is not None:
                st.caption(m.stamp(seg["start"])+" 〜 "+m.stamp(seg["end"]))
        else:
            # ffmpeg creates a browser-compatible, precisely trimmed clip on demand.
            clip=p/"clips"/f"{ref}.mp3"
            if not clip.exists():
                clip.parent.mkdir(exist_ok=True)
                temp=clip.with_name(uuid.uuid4().hex+".mp3")
                try:
                    m.run(["ffmpeg","-v","error","-ss",str(seg["start"]),"-i",str(p/audio_file),"-t",str(max(.1,seg["end"]-seg["start"])),"-vn","-ac","1","-ar","22050",str(temp)])
                    os.replace(temp,clip)
                except Exception as e: st.error(str(e))
            if clip.exists(): st.audio(clip.read_bytes(),format="audio/mpeg")
            st.caption(m.stamp(seg["start"])+" 〜 "+m.stamp(seg["end"]))
    with st.form("text"+x["id"]):
        title=st.text_input("見出し",x["title"],max_chars=56)
        body=st.text_area("本文",x["body"],height=180)
        rows=st.text_area("表（1行1組、左列と右列を ｜ で区切る）","\n".join("｜".join(r) for r in x["rows"]))
        refs=st.multiselect("根拠発話",range(len(segments)),default=x["refs"],format_func=lambda i:f'{i} · {m.stamp(segments[i]["start"])} {segments[i]["text"][:30]}')
        confirmed=st.checkbox("根拠と照合し、この本文・表を確認済みにする",value=x["confirmed"])
        if st.form_submit_button("本文を保存"):
            def edit():
                table=[r.split("｜",1) for r in rows.splitlines() if r.strip()]
                if not refs or not title.strip() or not(body.strip() or table) or any(len(r)!=2 for r in table):
                    raise ValueError("見出し、本文または表、根拠発話を指定し、表の区切りを確認してください。")
                x.update(title=title,body=body,rows=table,refs=refs,confirmed=confirmed)
                persist()
            action("本文の校正を保存",edit)

elif stage=="画像の確認":
    st.info("画像生成の累計回数・再生成回数に上限はありません。ChatGPTの利用枠は消費します。自動修正後も不合格なら停止し、再試行または差し替えを選べます。")
    with st.expander("自動修正の設定"):
        with st.form("limits"):
            auto=st.number_input("1回の操作で許すAI自動修正回数",0,3,min(s.get("auto",1),3))
            if st.form_submit_button("設定を保存"):
                def limits():
                    s.update(auto=auto)
                    persist()
                action("設定を保存",limits)
    st.caption(f'生成要求 累計 {s["used"]} 回（上限なし）。生成画像はAI点検後に掲載します。')
    for x in s["pages"]:
        if not x["purpose"]: continue
        key=x["id"]
        with st.container(border=True):
            st.subheader(x["title"])
            left,right=st.columns([1,1])
            v=x["versions"][-1] if x["versions"] else None
            if v: left.image(str(p/v["file"]),caption=v["origin"]+"　｜　"+x["decision"])
            else: left.info("画像未作成")
            right.write("**説明目的**　"+x["purpose"])
            if explanations.body(x): right.write("**スライドに載せる説明**　"+explanations.body(x))
            right.write("**確認項目**")
            for c in x["checks"]: right.write("・"+c)
            right.write("**AIの指摘**　"+(v["review"]["notes"] if v and v["review"] else "未点検"))
            with st.expander("説明目的・確認項目を編集"):
                with st.form(key+"spec"):
                    purpose=st.text_input("図で説明すること",x["purpose"],max_chars=100)
                    checks=st.text_area("確認項目（1行1項目）","\n".join(x["checks"]))
                    if st.form_submit_button("図案を保存"):
                        def spec():
                            if not purpose.strip() or not checks.strip(): raise ValueError("説明目的と確認項目を入力してください。")
                            x.update(purpose=purpose,checks=checks.splitlines(),decision="未確認")
                            if v:
                                v.setdefault("previous_reviews",[]).append(v["review"])
                                v["review"]=None
                            persist()
                        action("図案を更新",spec)
            if x.get("last_error"): st.warning(x["last_error"])
            if v and v.get("review") and v["review"]["fix"] and m.text_issue(v["review"]):
                st.info("画像ではなく本文・確認項目に修正指摘があります。原文と照合して説明を修正し、同じ画像を再点検します。")
                if st.button("原文と照合して説明を修正・再点検",key=key+"textrepair"):
                    action("本文を原文と照合して修正",lambda:m.repair_text(p,s,x))
            instruction=st.text_input("この図への修正指示",key=key+"instruction")
            with st.expander("通常のChatGPT画面で生成・点検する"):
                st.caption("生成時は依頼文をコピーし、受け取った画像を「手持ち画像への差し替え」で「生成AI」として登録します。手動での依頼回数はChatGPT側で管理してください。")
                st.code("この説明に使う機械教材の図を1枚作成。実機の仕様を推測せず、部品の接触と向きが見える図にしてください。\n"+x["purpose"]+"\n"+"\n".join(x["checks"])+"\n修正指示："+instruction,language=None)
                if v:
                    st.download_button("ChatGPTに添付する対象画像", (p/v["file"]).read_bytes(),"点検対象.png",key=key+"download")
                    st.code(m.REVIEW+"\n"+x["purpose"]+"\n"+"\n".join(x["checks"]),language=None)
                    reply=st.text_area("ChatGPTからの画像点検JSON",key=key+v["file"]+"review")
                    if st.button("この版に点検結果を取り込む",key=key+"import",disabled=not reply.strip()):
                        action("画像点検結果を取り込み",lambda:m.record_review(p,s,x,m.bridge.parse(reply)))
            a,b,c,d=st.columns(4)
            if a.button("修正して再生成（ChatGPT）" if v else "画像生成（ChatGPT）",key=key+"gen",disabled=bool(v and not instruction.strip())):
                action("対象画像を生成・一次点検中",lambda:m.generate(p,s,x,instruction))
            if b.button("AI点検（ChatGPT）",key=key+"check",disabled=not v):
                action("画像をAI点検中",lambda:m.inspect_image(p,s,x))
            if c.button("承認",key=key+"ok",disabled=not v): action("画像を承認",lambda:m.approve(p,s,x))
            if d.button("不使用",key=key+"no"):
                def skip():
                    x["decision"]="不使用"
                    m.log(p,"不使用 "+x["title"])
                    persist()
                action("画像を不使用に設定",skip)
            with st.expander("手持ち画像・承認画像への差し替え"):
                up=st.file_uploader("手持ち画像",type=["png","jpg","jpeg","webp"],key=key+"file")
                origin=st.selectbox("手持ち画像の種類",["提供画像","生成AI"],key=key+"origin")
                if st.button("手持ち画像に差し替え",key=key+"replace",disabled=not up):
                    action("画像を差し替え",lambda:m.version(p,s,x,up.getvalue(),origin,"手持ち画像："+up.name))
                assets=sorted((m.DATA/"承認画像").glob("*/info.json"))
                if assets:
                    asset=st.selectbox("承認画像ライブラリ",assets,format_func=lambda f:m.read(f)["title"]+" · "+f.parent.name[:6],key=key+"assets")
                    st.image(str(asset.parent/"image.png"),width=180)
                    if st.button("選択画像を使用",key=key+"reuse"):
                        action("保存済み画像を再利用",lambda:m.version(p,s,x,(asset.parent/"image.png").read_bytes(),m.read(asset)["origin"],"ライブラリから再利用"))
            with st.expander(f'画像履歴（{len(x["versions"])}版）'):
                for v0 in reversed(x["versions"]):
                    st.image(str(p/v0["file"]),width=160)
                    st.write(v0["time"],v0["instruction"] or "初回生成",v0["review"] or "未点検")
                    st.caption(v0.get("approved_at",""))
    with st.expander("別のページに図案を追加"):
        empty=[a for a in s["pages"] if not a["purpose"]]
        if empty:
            i=st.selectbox("対象ページ",range(len(empty)),format_func=lambda i:empty[i]["title"])
            purpose=st.text_input("新しい図の説明目的",max_chars=100)
            checks=st.text_area("新しい図の確認項目（1行1項目）")
            if st.button("図案を追加",disabled=not(purpose.strip() and checks.strip())):
                def add():
                    empty[i].update(purpose=purpose,checks=checks.splitlines())
                    persist()
                action("図案を追加",add)

else:
    pending=sum(not x["confirmed"] for x in s["pages"])
    approved=sum(x["decision"]=="承認" for x in s["pages"])
    st.write(f"本文の未確認 {pending} ページ　／　配布版に使う承認画像 {approved} 枚")
    mode=st.radio("出力の種類",["下書き","配布用"],horizontal=True)
    final=mode=="配布用"
    st.caption("図は読み取りやすいように独立ページに配置します。配布用には承認した図だけが入ります。")
    def render():
        out=m.export(p,s,final)
        m.save(p/("preview-"+str(final)+".json"),dict(revision=initial,folder=out.name))
    if st.button("全ページのプレビューを作成",disabled=bool(final and pending)): action("PowerPointと全ページ画像を生成中",render)
    marker=p/("preview-"+str(final)+".json")
    if marker.exists() and m.read(marker)["revision"]==initial:
        out=p/"出力"/m.read(marker)["folder"]
        pngs=sorted(out.glob("page-*.png"))
        for pic in pngs:
            st.image(str(pic),caption=f'{int(pic.stem[5:])} / {len(pngs)}')
        file=outputnames.path(p,out,"配布用" if final else "下書き")
        if final and not file.exists():
            checked=st.checkbox("全ページで文字のはみ出し・重なり・図を確認しました",key=str(out))
            if st.button("配布用を確定",disabled=not checked):
                action("配布用を確定",lambda:shutil.copyfile(outputnames.path(p,out,"確認用"),file))
        if file.exists():
            st.download_button(mode+"PowerPointを保存",file.read_bytes(),file.name)
            st.caption(str(file))

