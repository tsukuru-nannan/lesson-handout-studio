"""Start a local-only Streamlit session using the existing Python install."""
import os
from pathlib import Path
import subprocess
import sys
import socket
import lan

def main():
    try:
        import streamlit
        import studio
        studio.runtime()
    except (ImportError, ValueError) as e:
        print("起動に必要な依存関係を確認してください。",e)
        return 1
    env=os.environ.copy()
    env.pop("LESSON_ACCESS_CODE",None)
    ips=lan.addresses()
    address=ips[0] if ips and "--lan" in sys.argv and "--local" not in sys.argv else "127.0.0.1"
    # Refuse to replace an existing server.
    try:
        with socket.socket() as probe: probe.bind((address,8517))
    except OSError:
        print("ポート8517が使用中です。以前の起動ウィンドウで Ctrl+C を押してから、再度起動してください。")
        return 1
    if address!="127.0.0.1":
        env["LESSON_LAN_URL"]=f"http://{address}:8517"
        print("同じWi-Fiのスマホで開くURL：",env["LESSON_LAN_URL"],flush=True)
        print("接続コードは不要です。同じWi-FiからURLを開いてください。")
        print("接続できない場合は「スマホ接続を許可.cmd」を実行してください（Windowsの管理者確認が出ます）。")
    else:
        env.pop("LESSON_ACCESS_CODE",None)
        env.pop("LESSON_LAN_URL",None)
        print("PC専用で起動します。同じWi-Fi用のIPv4アドレスが見つからない場合は接続を確認してください。")
    print("終了するときは、このウィンドウで Ctrl+C を押してください。")
    args=[sys.executable,"-m","streamlit","run",str(Path(__file__).with_name("app.py")),
          "--server.address",address,"--server.port","8517","--server.headless","false",
          "--browser.serverAddress",address,"--browser.gatherUsageStats","false",
          "--server.fileWatcherType","none","--server.enableCORS","true","--server.enableXsrfProtection","true"]
    return subprocess.call(args,env=env)

if __name__=="__main__":
    raise SystemExit(main())

