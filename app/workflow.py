"""Turn one upload batch into one reviewable lesson."""
import re
import shutil
import tempfile
import uuid
from collections import defaultdict
from pathlib import Path

import studio as m
import compact

TEXT = ("txt", "json", "srt", "vtt", "tsv")
AUDIO = ("wav", "mp3", "m4a", "mp4", "ogg", "flac", "aac", "wma", "webm")


def file_order(name):
    return [int(v) if i % 2 else v for i,v in enumerate(re.split(r"(\d+)", name.casefold()))]


def receive(files):
    root = m.DATA / "授業"
    root.mkdir(parents=True, exist_ok=True)
    project = root / uuid.uuid4().hex
    # Publish a project only after every input has been copied and validated.
    with tempfile.TemporaryDirectory(dir=root) as staging:
        p = Path(staging) / "lesson"
        (p / "sources").mkdir(parents=True)
        groups = defaultdict(list)
        for i, upload in enumerate(sorted(files, key=lambda f:file_order(f.name))):
            name = Path(upload.name).name
            ext = Path(name).suffix.lower().lstrip(".")
            if ext not in TEXT + AUDIO:
                raise ValueError(f"{name} は対応していない形式です。")
            entry = dict(name=name, file=f"sources/{i:04}.{ext}", text=ext in TEXT)
            upload.seek(0)
            with (p / entry["file"]).open("wb") as target:
                shutil.copyfileobj(upload,target)
            if entry["text"]:
                try:
                    segments = m.transcripts.parse(name,(p / entry["file"]).read_bytes())
                except (ValueError,TypeError) as exc:
                    raise ValueError(f"{name} を読み込めません。{exc}") from exc
                entry["raw"] = f"sources/{i:04}-segments.json"
                m.save(p / entry["raw"],dict(segments=segments))
            groups[Path(name).stem.casefold()].append(entry)
        sources = []
        for members in groups.values():
            texts = [x for x in members if x["text"]]
            recordings = [x for x in members if not x["text"]]
            if len(texts)==len(recordings)==1:
                texts[0].update(audio=recordings[0]["file"], audio_name=recordings[0]["name"])
                sources.extend(texts)
            else:
                sources.extend(members)
        if not sources:
            raise ValueError("ファイルを選んでください。")
        title = Path(sources[0]["name"]).stem
        state = dict(compact=True,title=title, sources=sources, audio=None, pages=[], chunks=0,
                     used=0,limit=4,retries=1,auto=1)
        m.save(p / "state.json",state)
        m.log(p,f"{len(files)} ファイルを保存")
        p.rename(project)
    return project


def compact_copy(p,s):
    """Start a globally organized edition of an old lesson without losing its edits."""
    target=p.parent/uuid.uuid4().hex
    with tempfile.TemporaryDirectory(dir=p.parent) as temp:
        stage=Path(temp)/"lesson"
        shutil.copytree(p/"sources",stage/"sources")
        raw=p/"whisper-original.json"
        if raw.exists(): shutil.copy2(raw,stage/raw.name)
        state=dict(title=s["title"],sources=s["sources"],compact=True,audio=None,
                   pages=[],chunks=0,used=0,limit=s["limit"],retries=s["retries"],auto=s["auto"])
        m.save(stage/"state.json",state)
        m.log(stage,"保存済み教材から重複を整理した版を作成")
        stage.rename(target)
    return target

def prepare(p,s,report):
    merged = p / "whisper-original.json"
    if merged.exists():
        return
    result = []
    models = {f.stem for f in m.CACHE.glob("*.pt")}
    model = next((v for v in ["medium","large-v3-turbo",*sorted(models)] if v in models),None)
    for item in s["sources"]:
        audio = item.get("audio")
        if item["text"]:
            raw = p / item["raw"]
        else:
            audio = item["file"]
            raw = (p / audio).with_suffix(".whisper.json")
            if not raw.exists():
                if not model:
                    raise ValueError("Whisperの保存済みモデルが見つかりません。保存先を WHISPER_MODEL_DIR に指定してください。")
                report("文字起こし中　"+item["name"])
                m.recognize(p/audio,raw,model)
        for seg in m.read(raw)["segments"]:
            result.append(dict(seg,source=item["name"],audio=audio))
    m.save(merged, dict(segments=result))


def build(p,s,report):
    prepare(p,s,report)
    if not s.get("ready"):
        report("授業の本文と確認問題を作成中")
        (compact.draft if s.get("compact") else m.draft)(p,s,report)
    figures = [x for x in s["pages"] if x["purpose"] and x["decision"]!="不使用"]
    if not figures and not any(x["purpose"] for x in s["pages"]):
        page = next(x for x in s["pages"] if x["kind"]=="解説")
        page.update(purpose=page["title"]+"の説明図",
                    checks=["本文の説明と図の部品・向き・位置関係が一致するか","発話にない数値や設定値を描いていないか"])
        m.save(p/"state.json",s)
        figures=[page]
    failures=[]
    for page in figures:
        try:
            if not page["versions"]:
                m.generate(p,s,page,"本文："+page["body"],report=report)
            else:
                version=page["versions"][-1]
                if version["origin"]!="生成AI" and page["decision"]=="承認": continue
                review=version["review"]
                if review is None:
                    report("画像を点検中　"+page["title"])
                    review=m.inspect_image(p,s,page)
                if review["fix"] and m.text_issue(review):
                    review=m.repair_text(p,s,page,report)
                if review["fix"] and not m.text_issue(review) and review.get("repair_target")!="uncertain":
                    m.generate(p,s,page,review["notes"],report=report)
            page.pop("last_error",None)
            m.save(p/"state.json",s)
        except (ValueError,OSError) as exc:
            page["last_error"]=str(exc)
            failures.append(page["title"]+"："+str(exc))
            m.save(p/"state.json",s)
            m.log(p,"対象図で停止　"+failures[-1])
            if any(word in str(exc) for word in ("利用上限","ログイン","通信に失敗","権限")):
                break
            report("対象図の問題を保存し、残りの図を処理します　"+page["title"])
    pending=[x["title"] for x in figures if not x["versions"] or not (
        (x["versions"][-1]["review"] or {}).get("fix") is False or
        (x["versions"][-1]["origin"]!="生成AI" and x["decision"]=="承認"))]
    s["output_warnings"]=["画像を掲載していません："+title for title in pending]
    s["processing_warnings"]=failures
    m.save(p/"state.json",s)
    if pending and len(pending)==len(figures):
        raise ValueError("掲載できる画像がまだありません。保存済みの本文と画像は保持しています。画像の確認で点検・差し替えを行ってください。"+("\n"+"\n".join(failures) if failures else ""))
    if pending:
        report(f"合格済みの図で出力を続けます（未掲載 {len(pending)} 図。本文は保持）")
    import explanations
    try:
        explanations.prepare(p,s,report)
        s.pop("explanation_error",None)
    except (ValueError,KeyError,TypeError,OSError) as exc:
        # Keep the source-grounded original text when wording refinement fails.
        s["explanation_error"]=str(exc)
        m.log(p,"図の説明文の整理を保留。保存済み本文で出力："+str(exc))
    m.save(p/"state.json",s)
    report("PowerPointと全ページのプレビューを作成中")
    return m.export(p,s,True,automatic=True,report=report)
