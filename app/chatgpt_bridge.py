"""Use the existing ChatGPT login in Codex. No credentials are read by the app."""
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import UUID

def failure_message(stderr):
    error=stderr.lower()
    if "access is denied" in error or "アクセスが拒否" in error or "unable to open database file" in error:
        return "Codexを起動する権限がありません。Windowsのエクスプローラーで「起動.cmd」を開き、保存済みの授業を再開してください。"
    if any(word in error for word in ("usage limit","rate limit","quota","429 too many requests")):
        return "ChatGPTの利用上限に達しました。利用枠が回復してから再開してください。"
    if any(word in error for word in ("unauthorized","refresh token","401 unauthorized")):
        return "ChatGPTのログインを更新する必要があります。Codexで再ログインして再開してください。"
    if any(word in error for word in ("network","dns","failed to connect","connection refused","connection reset")):
        return "ChatGPTとの通信に失敗しました。ネット接続が戻ったら再開してください。"
    return "Codexで依頼を完了できませんでした。Codexの動作・ログイン状態を確認して再開してください。"

def executable():
    found=shutil.which("codex.exe") or os.environ.get("CODEX_APP_RUNTIME_CLI_PATH")
    if not found:
        cp=subprocess.run(["powershell","-NoProfile","-Command","(Get-AppxPackage OpenAI.Codex | Select-Object -First 1).InstallLocation"],capture_output=True,text=True,errors="replace")
        target=Path(cp.stdout.strip())/"app/resources/codex.exe"
        if target.is_file(): found=str(target)
    if not found:
        raise ValueError("Codex CLI が見つかりません。手動のChatGPT取り込みを利用できます。")
    return found

def recover_picture(folder):
    result=folder/"result.png"
    if result.exists(): return result.read_bytes()
    events=folder/"events.jsonl"
    if not events.exists(): return None
    for line in events.read_text(encoding="utf-8",errors="replace").splitlines():
        try:
            event=json.loads(line)
            if not isinstance(event,dict) or event.get("type")!="thread.started": continue
            session=str(UUID(event["thread_id"]))
        except (ValueError,KeyError,TypeError): continue
        home=Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")
        images=list((home/"generated_images"/session).rglob("*.png"))
        # Accept identical copies, but never guess between different pictures.
        candidates={__import__('hashlib').sha256(f.read_bytes()).hexdigest():f for f in images}
        if len(candidates)==1:
            data=next(iter(candidates.values())).read_bytes()
            result.write_bytes(data)
            return data
        if len(candidates)>1:
            raise ValueError("この依頼で複数の異なる画像が返りました。画像生成記録を保存しました。対象画像を選んで差し替えてください。")
    return None


def invoke(prompt,folder,image=None,generate=False):
    exe=executable()
    env={k:v for k,v in os.environ.items() if k not in ("OPENAI_API_KEY","CODEX_API_KEY")}
    status=subprocess.run([exe,"login","status"],capture_output=True,encoding="utf-8",errors="replace",env=env)
    if status.returncode and any(word in status.stderr.lower() for word in ("アクセスが拒否","access is denied")):
        raise ValueError(failure_message(status.stderr))
    if status.returncode or "using chatgpt" not in (status.stdout+status.stderr).lower():
        raise ValueError("CodexをChatGPTアカウントでログインするか、手動取り込みを利用してください。")
    args=[exe,"exec","--ephemeral","--ignore-user-config","--skip-git-repo-check","--disable","apps",
          "--sandbox","read-only","--disable","shell_tool","-C",str(folder),
          "--output-last-message",str(folder/"reply.txt")]
    if generate:
        args.extend(["--enable","image_generation","--json"])
    else:
        args.extend(["--disable","image_generation"])
    if image: args.extend(["--image",str(image)])
    args.append("-")
    try:
        cp=subprocess.run(args,input=prompt,cwd=folder,capture_output=True,encoding="utf-8",errors="replace",
                          env=env,timeout=900,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired as exc:
        if generate:
            output=exc.stdout or ""
            if isinstance(output,bytes): output=output.decode("utf-8",errors="replace")
            (folder/"events.jsonl").write_text(output,encoding="utf-8")
            recovered=recover_picture(folder)
            if recovered is not None: return recovered
        raise ValueError("ChatGPTの応答が15分以内に完了しませんでした。作成済みの工程から再開してください。")
    if generate:
        (folder/"events.jsonl").write_text(cp.stdout,encoding="utf-8")
        (folder/"diagnostic.txt").write_text(cp.stderr,encoding="utf-8")
        recovered=recover_picture(folder)
        if recovered is not None: return recovered
    if cp.returncode:
        # Do not expose CLI logs containing a transcript or environment details.
        raise ValueError(failure_message(cp.stderr))
    if generate:
        reply=(folder/"reply.txt").read_text(encoding="utf-8-sig").strip() if (folder/"reply.txt").exists() else ""
        message=failure_message(reply+"\n"+cp.stderr)
        if message.startswith("Codexで依頼"):
            message="画像が返されませんでした。生成未実行・受け取り失敗の可能性があります。利用上限かどうかは判定できません。"
        raise ValueError(message+" 画像生成記録を保存しました。再開時は保存済み画像の回収を先に試します。")
    if not (folder/"reply.txt").exists():
        raise ValueError("Codexの応答ファイルを受信できませんでした。保存済みの工程から再開してください。")
    return (folder/"reply.txt").read_text(encoding="utf-8-sig").strip()

def parse(text):
    text=text.strip()
    if text.startswith("~~~") or text.startswith(chr(96)*3):
        text="\n".join(text.splitlines()[1:-1])
    result=json.loads(text)
    if not isinstance(result,dict):
        raise ValueError("ChatGPTの応答はJSONオブジェクトである必要があります。")
    return result

def ask(system,content,image=None):
    # Retry only one time. Login/quota/permission failures require intervention.
    for attempt in range(2):
        try:
            with tempfile.TemporaryDirectory(prefix="lesson-chat-") as name:
                folder=Path(name)
                prompt=system+"\n追加のツールを使わず、指定のJSONだけを返すこと。\n"+content
                if attempt: prompt+="\n前回の応答を受理できませんでした。JSON構文と必須項目を確認してください。"
                return parse(invoke(prompt,folder,image))
        except ValueError as exc:
            transient=isinstance(exc,json.JSONDecodeError) or any(v in str(exc) for v in ("通信に失敗","応答ファイル","JSONオブジェクト"))
            if attempt or not transient: raise
            time.sleep(1)


def picture(prompt,previous=None,request_dir=None):
    def run(folder):
        folder.mkdir(parents=True,exist_ok=True)
        recovered=recover_picture(folder)
        if recovered is not None: return recovered
        return invoke("組み込み画像生成ツールを1回だけ使い、画像を1枚生成してください。"
               "添付図があれば指定箇所を直してください。生成画像はツールの標準保存先にそのまま置いてください。"
               "再試行しないでください。ツールを利用できないときはその旨だけ返してください。\n"+prompt,folder,previous,True)
    if request_dir is not None: return run(Path(request_dir))
    with tempfile.TemporaryDirectory(prefix="lesson-figure-") as name:
        return run(Path(name))
