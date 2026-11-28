"""Read the text and timing formats written by local Whisper."""
import json
import math
import re
from pathlib import Path


def decode(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp932")


def seconds(value):
    if not re.fullmatch(r"(?:\d+:)?\d{2}:[0-5]\d[.,]\d{3}", value):
        raise ValueError("字幕の時刻を読み取れません。")
    total = 0
    for part in value.replace(",", ".").split(":"):
        total = total * 60 + float(part)
    return total


def segment(text, start=None, end=None):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("空の発話が含まれています。")
    if (start, end) != (None, None):
        if not all(type(v) in (int, float) and math.isfinite(v) for v in (start, end)) or not 0 <= start <= end:
            raise ValueError("発話の開始・終了時刻を確認してください。")
    return dict(text=text, start=start, end=end)


def plain(text):
    if not isinstance(text, str):
        raise ValueError("本文を読み取れません。")
    parts = re.split(r"\r?\n|(?<=[。！？])", text)
    return [segment(part[i:i+2400]) for part in parts if part.strip()
            for i in range(0, len(part), 2400) if part[i:i+2400].strip()]


def parse(filename, data):
    text = decode(data).replace("\r\n", "\n").replace("\r", "\n").strip()
    ext = Path(filename).suffix.lower()
    if ext == ".txt":
        result = plain(text)
    elif ext == ".json":
        obj = json.loads(text)
        if not isinstance(obj, dict):
            raise ValueError("WhisperのJSONを指定してください。")
        result = []
        for item in obj.get("segments", []):
            if not isinstance(item, dict):
                raise ValueError("JSONのsegmentsを確認してください。")
            line = segment(item.get("text"), item.get("start"), item.get("end"))
            if isinstance(item.get("avg_logprob"), (float, int)):
                line["avg_logprob"] = item["avg_logprob"]
            result.append(line)
        if not result:
            result = plain(obj.get("text", ""))
    elif ext in (".srt", ".vtt"):
        result = []
        for block in re.split(r"\n[ \t]*\n", text):
            lines = block.strip().splitlines()
            if ext == ".vtt" and lines and lines[0].split(" ", 1)[0] in ("WEBVTT","NOTE","STYLE","REGION"):
                continue
            timing = next((i for i in (0,1) if i < len(lines) and "-->" in lines[i]), None)
            if timing is None:
                raise ValueError("字幕の区間を読み取れません。")
            start, end = lines[timing].split("-->", 1)
            body="\n".join(lines[timing+1:])
            if body.strip():
                result.append(segment(body, seconds(start.strip()), seconds(end.strip().split(" ")[0])))
    elif ext == ".tsv":
        header, *rows = text.splitlines()
        if header.split("\t") != ["start","end","text"]:
            raise ValueError("WhisperのTSV（start、end、text列）を指定してください。")
        result = []
        for row in rows:
            start, end, line = row.split("\t", 2)
            result.append(segment(line, int(start)/1000, int(end)/1000))
    else:
        raise ValueError("TXT、Whisper JSON、SRT、VTT、TSVに対応しています。")
    if not result:
        raise ValueError("文字起こしの本文が空です。")
    return result
