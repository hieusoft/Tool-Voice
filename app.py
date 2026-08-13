"""Voice Studio UI — FastAPI wrapper quanh speak.py.

    python app.py
"""
from __future__ import annotations

import sys
import threading
import time
import uuid
import webbrowser
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import speak

HERE = Path(__file__).resolve().parent
WEB = HERE / "web"
OUT = speak.OUT_DIR
JOBS: dict[str, dict] = {}
LOCK = threading.Lock()

app = FastAPI(title="Tool Voice", version="0.1.0")


def _voice_row(vid: str, meta: dict, source: str) -> dict:
    lang = meta.get("language") or {}
    if isinstance(lang, dict):
        lang_code = lang.get("code") or meta.get("lang") or vid.split("-")[0]
        lang_name = lang.get("name_native") or lang.get("name_english") or lang_code
    else:
        lang_code = str(meta.get("lang") or vid.split("-")[0])
        lang_name = lang_code
    speakers = meta.get("speaker_id_map") or {}
    return {
        "id": vid,
        "name": meta.get("name") or vid,
        "source": source,
        "lang": lang_code,
        "lang_name": lang_name,
        "gender": meta.get("gender") or "",
        "quality": meta.get("quality") or "",
        "note": meta.get("note") or "",
        "ready": speak.is_ready(vid),
        "speakers": list(speakers.keys()) if speakers else [],
        "num_speakers": int(meta.get("num_speakers") or (len(speakers) or 1)),
    }


def catalog_voices() -> list[dict]:
    rows: list[dict] = []
    seen: set[str] = set()
    for v in speak.load_studio():
        row = _voice_row(v["id"], v, "studio")
        rows.append(row)
        seen.add(v["id"])
    cat = speak.load_catalog()
    for v in cat.get("voices") or []:
        if v["id"] in seen:
            continue
        rows.append(_voice_row(v["id"], v, "featured"))
        seen.add(v["id"])
    for vid, meta in speak.load_all_voices().items():
        if vid in seen:
            continue
        rows.append(_voice_row(vid, meta, "piper"))
    return rows


@app.get("/api/health")
def health():
    has_piper = True
    try:
        import piper as _piper  # noqa: F401
    except Exception:
        has_piper = False
    return {"ok": True, "piper": has_piper, "default": speak.load_catalog().get("default")}


@app.get("/api/voices")
def list_voices(q: str = "", lang: str = "", source: str = ""):
    q = q.strip().lower()
    lang = lang.strip().lower()
    source = source.strip().lower()
    items = catalog_voices()
    langs = sorted({v["lang"] for v in items if v["lang"]})
    if source:
        items = [v for v in items if v["source"] == source]
    if lang:
        items = [
            v
            for v in items
            if v["lang"].lower().startswith(lang) or v["id"].lower().startswith(lang)
        ]
    if q:
        items = [
            v
            for v in items
            if q in v["id"].lower()
            or q in v["name"].lower()
            or q in (v["lang_name"] or "").lower()
        ]
    ready = sum(1 for v in items if v["ready"])
    return {
        "total": len(items),
        "ready": ready,
        "langs": langs,
        "voices": items,
    }


@app.get("/api/example")
def example_script():
    p = HERE / "examples" / "hoi_thoai.txt"
    text = p.read_text(encoding="utf-8") if p.is_file() else ""
    return {"text": text}


class ParseIn(BaseModel):
    text: str = ""


@app.post("/api/parse/dialogue")
def parse_dialogue(body: ParseIn):
    turns = speak.parse_dialogue(body.text)
    speakers = sorted({s for s, _ in turns if s})
    return {
        "turns": [{"speaker": s, "text": t} for s, t in turns],
        "speakers": speakers,
        "count": len(turns),
    }


@app.post("/api/parse/srt")
def parse_srt(body: ParseIn):
    tmp = HERE / "out" / f"_preview_{uuid.uuid4().hex}.srt"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(body.text, encoding="utf-8")
    try:
        cues = speak.parse_srt(tmp)
    finally:
        tmp.unlink(missing_ok=True)

    def tc(sec: float) -> str:
        ms = int(round(sec * 1000))
        h, rem = divmod(ms, 3600_000)
        m, rem = divmod(rem, 60_000)
        s, milli = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"

    return {
        "count": len(cues),
        "cues": [
            {"start": a, "end": b, "tc": f"{tc(a)} → {tc(b)}", "text": t}
            for a, b, t in cues
        ],
    }


class DownloadIn(BaseModel):
    voice_id: str


class GenerateIn(BaseModel):
    mode: str = Field(pattern="^(text|srt|dialogue)$")
    voice_id: str
    text: str = ""
    cast: dict[str, str] = Field(default_factory=dict)
    speed: float = 1.0
    speaker_id: int | None = None
    gap_sec: float = 0.35


def _new_job(kind: str, payload: dict) -> dict:
    jid = uuid.uuid4().hex[:10]
    job = {
        "id": jid,
        "kind": kind,
        "status": "queued",
        "message": "",
        "progress": 0.0,
        "current": 0,
        "total": 0,
        "error": "",
        "out": "",
        "filename": "",
        "created": time.time(),
        **payload,
    }
    with LOCK:
        JOBS[jid] = job
    return job


def _update(jid: str, **kw):
    with LOCK:
        if jid in JOBS:
            JOBS[jid].update(kw)


def _run_download(jid: str, voice_id: str):
    _update(jid, status="running", message=f"Đang tải {voice_id}")

    def prog(info):
        got = info.get("got") or 0
        total = info.get("total") or 0
        pct = (got / total * 100) if total else 0
        _update(
            jid,
            message=f"{info.get('file','')}  {got/1e6:.1f}/{total/1e6:.1f} MB",
            progress=round(pct, 1),
        )

    try:
        speak.download(voice_id, on_progress=prog)
        _update(jid, status="done", progress=100, message="Đã tải xong", ready=True)
    except Exception as e:
        _update(jid, status="error", error=str(e), message="Tải thất bại")


def _run_generate(jid: str, body: GenerateIn):
    _update(jid, status="running", message="Đang tạo giọng…")
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%H%M%S")
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in body.voice_id)
    if body.mode == "srt":
        name = f"{safe}_{stamp}_srt.wav"
    elif body.mode == "dialogue":
        name = f"hoi_thoai_{stamp}.wav"
    else:
        name = f"{safe}_{stamp}.wav"
    out = OUT / name

    def prog(info):
        cur = info.get("current") or 0
        tot = info.get("total") or 0
        pct = (cur / tot * 100) if tot else 0
        msg = info.get("text") or info.get("message") or info.get("stage") or ""
        _update(jid, current=cur, total=tot, progress=round(pct, 1), message=str(msg))

    try:
        if body.mode == "text":
            text = body.text.strip()
            if not text:
                raise ValueError("Chưa nhập văn bản")
            speak.synthesize(
                body.voice_id,
                text,
                out,
                speed=body.speed,
                speaker_id=body.speaker_id,
                on_progress=prog,
            )
        elif body.mode == "srt":
            tmp = OUT / f"_job_{jid}.srt"
            tmp.write_text(body.text, encoding="utf-8")
            try:
                speak.synthesize_srt(
                    body.voice_id,
                    tmp,
                    out,
                    speed=body.speed,
                    speaker_id=body.speaker_id,
                    on_progress=prog,
                )
            finally:
                tmp.unlink(missing_ok=True)
        else:
            if not body.text.strip():
                raise ValueError("Chưa nhập kịch bản hội thoại")
            speak.synthesize_dialogue(
                body.voice_id,
                body.text,
                body.cast or {},
                out,
                gap_sec=body.gap_sec,
                speed=body.speed,
                on_progress=prog,
            )
        _update(
            jid,
            status="done",
            progress=100,
            message="Xong",
            out=str(out),
            filename=name,
            size=out.stat().st_size if out.is_file() else 0,
        )
    except Exception as e:
        _update(jid, status="error", error=str(e), message="Lỗi khi tạo giọng")
    except SystemExit as e:
        _update(jid, status="error", error=str(e) or "Thiếu piper-tts", message="Lỗi khi tạo giọng")


@app.post("/api/download")
def start_download(body: DownloadIn):
    if not body.voice_id:
        raise HTTPException(400, "Thiếu voice_id")
    if speak.is_ready(body.voice_id):
        return {"id": None, "ready": True, "message": "Đã có model"}
    job = _new_job("download", {"voice_id": body.voice_id})
    threading.Thread(target=_run_download, args=(job["id"], body.voice_id), daemon=True).start()
    return job


@app.post("/api/generate")
def start_generate(body: GenerateIn):
    job = _new_job(
        "generate",
        {"voice_id": body.voice_id, "mode": body.mode, "title": _job_title(body)},
    )
    threading.Thread(target=_run_generate, args=(job["id"], body), daemon=True).start()
    return job


def _job_title(body: GenerateIn) -> str:
    preview = (body.text or "").strip().replace("\n", " ")
    if len(preview) > 72:
        preview = preview[:72] + "…"
    return preview or body.mode


@app.get("/api/jobs")
def list_jobs():
    with LOCK:
        items = sorted(JOBS.values(), key=lambda j: j.get("created") or 0, reverse=True)
    return {"jobs": items[:40]}


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    with LOCK:
        job = JOBS.get(jid)
    if not job:
        raise HTTPException(404, "Không thấy job")
    return job


@app.get("/api/audio/{name}")
def audio(name: str):
    path = (OUT / Path(name).name).resolve()
    if not str(path).startswith(str(OUT.resolve())) or not path.is_file():
        raise HTTPException(404, "Không thấy file")
    return FileResponse(path, media_type="audio/wav", filename=path.name)


@app.get("/api/outputs")
def outputs():
    OUT.mkdir(parents=True, exist_ok=True)
    files = []
    for p in sorted(OUT.glob("*.wav"), key=lambda x: x.stat().st_mtime, reverse=True):
        files.append(
            {
                "filename": p.name,
                "size": p.stat().st_size,
                "mtime": p.stat().st_mtime,
            }
        )
    return {"files": files[:30]}


app.mount("/", StaticFiles(directory=str(WEB), html=True), name="web")


def main() -> None:
    import uvicorn

    port = 8765
    url = f"http://127.0.0.1:{port}"
    print(f"Tool Voice UI → {url}")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    # Cho phép `python app.py` khi cwd không phải thư mục project
    sys.path.insert(0, str(HERE))
    main()
