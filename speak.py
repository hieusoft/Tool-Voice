"""TTS lõi — Piper, CPU. 3 mode: văn bản · SRT · hội thoại.
Chỉ dùng gói giọng từ dataset huggingface.co/datasets/lamyaya88a/video-editor-ngochuyen.

  python speak.py --mode text --model ngoc_huyen --text "Xin chào."
  python speak.py --mode srt --model adam1 --srt ../input.srt
  python speak.py --mode dialogue --script examples/hoi_thoai.txt \\
      --model adam1 --cast "Nam=adam1,Ngọc Huyền=ngoc_huyen"
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import wave
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
MODELS_DIR = HERE / "models"
OUT_DIR = HERE / "out"
STUDIO_JSON = HERE / "studio_piper.json"  # gói giọng Voice Studio (HF dataset)
CATALOG = HERE / "models.json"  # chứa giọng mặc định
# Gói .onnx Voice Studio — public dataset
STUDIO_FMT = (
    "https://huggingface.co/datasets/lamyaya88a/video-editor-ngochuyen"
    "/resolve/main/{name}{ext}?download=true"
)


def load_studio() -> list[dict]:
    if not STUDIO_JSON.is_file():
        return []
    return json.loads(STUDIO_JSON.read_text(encoding="utf-8"))


def studio_ids() -> set[str]:
    return {v["id"] for v in load_studio()}


def load_voices() -> dict:
    """Toàn bộ giọng studio → dict {id: meta}."""
    return {v["id"]: v for v in load_studio()}


def load_catalog() -> dict:
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    cat.setdefault("default", "ngoc_huyen")
    cat["voices"] = load_studio()
    return cat


def model_paths(voice_id: str) -> tuple[Path, Path]:
    onnx = MODELS_DIR / f"{voice_id}.onnx"
    cfg = MODELS_DIR / f"{voice_id}.onnx.json"
    return onnx, cfg


def is_ready(voice_id: str) -> bool:
    onnx, cfg = model_paths(voice_id)
    return onnx.is_file() and onnx.stat().st_size > 1000 and cfg.is_file()


def download(voice_id: str, on_progress=None) -> Path:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    onnx, cfg = model_paths(voice_id)
    for ext, dest in ((".onnx", onnx), (".onnx.json", cfg)):
        if dest.is_file() and dest.stat().st_size > 0:
            print(f"  đã có {dest.name}")
            continue
        url = STUDIO_FMT.format(name=voice_id, ext=ext)
        print(f"  tải {dest.name} …")
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            with urlopen(url, timeout=180) as r, open(tmp, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                got = 0
                while True:
                    chunk = r.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if on_progress:
                        on_progress({"file": dest.name, "got": got, "total": total})
            tmp.replace(dest)
        except Exception:
            if tmp.is_file():
                tmp.unlink(missing_ok=True)
            raise
        print(f"  xong {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)")
    return onnx


def list_voices(lang: str = "") -> None:
    rows = load_studio()
    print("Gói Voice Studio (huggingface.co/datasets/lamyaya88a/video-editor-ngochuyen)")
    print(f"{len(rows)} giọng.\n")
    n = 0
    for v in rows:
        if lang and not (v.get("lang") or "").lower().startswith(lang.lower()):
            continue
        mark = "OK" if is_ready(v["id"]) else "  "
        g = v.get("gender", "")
        print(f"  [{mark}] {v['id']:28}  {v['name']}  ({g})")
        n += 1
    print(f"\nHiện: {n}   mặc định: {load_catalog()['default']}")
    print('Ví dụ:  python speak.py --model ngoc_huyen --text "Xin chào."')


def parse_srt(path: Path) -> list[tuple[float, float, str]]:
    """Trả list (start_sec, end_sec, text)."""
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    blocks = re.split(r"\n\s*\n", raw.strip())
    cues: list[tuple[float, float, str]] = []
    ts = re.compile(
        r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)"
    )

    def to_sec(h, m, s, ms) -> float:
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000

    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        m = ts.search(lines[0]) or (ts.search(lines[1]) if len(lines) > 1 else None)
        if not m:
            continue
        start = to_sec(*m.groups()[:4])
        end = to_sec(*m.groups()[4:])
        text_lines = lines[1:] if ts.search(lines[0]) else lines[2:]
        text = " ".join(text_lines).strip()
        if text:
            cues.append((start, end, text))
    return cues


def _need_piper():
    try:
        from piper import PiperVoice, SynthesisConfig  # noqa: F401
    except ImportError as e:
        raise SystemExit(
            "Thiếu piper/onnxruntime. Chạy: pip install piper-tts onnxruntime\n"
            f"({e})"
        ) from e


def _apply_syn(syn, speed: float = 1.0, speaker_id: int | None = None):
    # Piper: length_scale > 1 = chậm hơn. speed 1.2 → length 0.833
    try:
        scale = 1.0 / max(0.5, min(2.0, float(speed) or 1.0))
        syn.length_scale = scale
    except Exception:
        pass
    if speaker_id is not None:
        try:
            syn.speaker_id = int(speaker_id)
        except Exception:
            pass
    return syn


def _load_voice(
    voice_id: str,
    use_cuda: bool,
    cache: dict | None = None,
    speed: float = 1.0,
    speaker_id: int | None = None,
):
    from piper import PiperVoice, SynthesisConfig

    key = (voice_id, use_cuda)
    if cache is not None and key in cache:
        voice, syn = cache[key]
        return voice, _apply_syn(syn, speed, speaker_id)
    if not is_ready(voice_id):
        print(f"Chưa có model {voice_id} — đang tải…")
        download(voice_id)
    onnx, cfg = model_paths(voice_id)
    print(f"Load {onnx.name} (CPU{'/CUDA' if use_cuda else ''})…")
    syn = _apply_syn(SynthesisConfig(), speed, speaker_id)
    pair = (PiperVoice.load(onnx, config_path=cfg, use_cuda=use_cuda), syn)
    if cache is not None:
        cache[key] = pair
    return pair


def _synth_text(voice, syn, text: str) -> tuple[int, bytes]:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        voice.synthesize_wav(text, wf, syn_config=syn)
    buf.seek(0)
    with wave.open(buf, "rb") as wf:
        return wf.getframerate(), wf.readframes(wf.getnframes())


def _write_wav(path: Path, sr: int, pcm: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm)


def synthesize(
    voice_id: str,
    text: str,
    out_wav: Path,
    use_cuda: bool = False,
    speed: float = 1.0,
    speaker_id: int | None = None,
    on_progress=None,
) -> Path:
    _need_piper()
    if on_progress:
        on_progress({"stage": "load", "message": f"Load {voice_id}"})
    voice, syn = _load_voice(voice_id, use_cuda, speed=speed, speaker_id=speaker_id)
    if on_progress:
        on_progress({"stage": "synth", "current": 1, "total": 1})
    sr, pcm = _synth_text(voice, syn, text)
    _write_wav(out_wav, sr, pcm)
    print(f"[văn bản] {out_wav} ({out_wav.stat().st_size / 1024:.0f} KB)")
    return out_wav


def synthesize_srt(
    voice_id: str,
    srt_path: Path,
    out_wav: Path,
    use_cuda: bool = False,
    speed: float = 1.0,
    speaker_id: int | None = None,
    on_progress=None,
) -> Path:
    cues = parse_srt(srt_path)
    if not cues:
        raise ValueError(f"Không đọc được cue nào từ {srt_path}")
    print(f"[SRT] {srt_path.name}: {len(cues)} câu")
    _need_piper()
    if on_progress:
        on_progress({"stage": "load", "message": f"Load {voice_id}"})
    voice, syn = _load_voice(voice_id, use_cuda, speed=speed, speaker_id=speaker_id)
    chunks: list[tuple[float, bytes, int]] = []
    sr = None
    for i, (start, end, text) in enumerate(cues, 1):
        print(f"  [{i}/{len(cues)}] {start:.2f}s  {text[:60]}")
        if on_progress:
            on_progress({"stage": "synth", "current": i, "total": len(cues), "text": text[:60]})
        sr, audio = _synth_text(voice, syn, text)
        chunks.append((start, audio, sr))

    assert sr
    last_start, last_audio, _ = chunks[-1]
    total_sec = last_start + len(last_audio) / (sr * 2) + 0.3
    total = int(total_sec * sr)
    canvas = bytearray(total * 2)
    for start, audio, _ in chunks:
        off = int(start * sr) * 2
        end = off + len(audio)
        if end > len(canvas):
            canvas.extend(b"\x00" * (end - len(canvas)))
        canvas[off:end] = audio[: len(canvas) - off]

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(canvas))
    print(f"[SRT] ghép timeline → {out_wav} ({out_wav.stat().st_size / 1024:.0f} KB, {total / sr:.1f}s)")
    return out_wav


LINE_RE = re.compile(r"^([^:]{1,40})\s*:\s*(.+)$")


def parse_dialogue(text: str) -> list[tuple[str, str]]:
    """Mỗi dòng 'Tên: lời' → (speaker, line). Dòng trống bỏ. Dòng không có ':' gán ''."""
    turns: list[tuple[str, str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = LINE_RE.match(line)
        if m:
            turns.append((m.group(1).strip(), m.group(2).strip()))
        else:
            turns.append(("", line))
    return turns


def parse_cast(items: list[str]) -> dict[str, str]:
    """'Nam=adam1,Ngọc Huyền=ngoc_huyen' hoặc nhiều lần --cast."""
    out: dict[str, str] = {}
    for blob in items:
        for part in blob.split(","):
            part = part.strip()
            if not part:
                continue
            if "=" not in part:
                raise SystemExit(f"--cast sai cú pháp: {part!r} (cần Tên=model_id)")
            name, vid = part.split("=", 1)
            out[name.strip()] = vid.strip()
    return out


def synthesize_dialogue(
    default_voice: str,
    script: str,
    cast: dict[str, str],
    out_wav: Path,
    use_cuda: bool = False,
    gap_sec: float = 0.35,
    speed: float = 1.0,
    on_progress=None,
) -> Path:
    turns = parse_dialogue(script)
    if not turns:
        raise ValueError("Kịch bản trống (cần dòng dạng Tên: lời)")
    speakers = sorted({s for s, _ in turns if s})
    print(f"[hội thoại] {len(turns)} lượt · nhân vật: {', '.join(speakers) or '(không tên)'}")
    for s in speakers:
        print(f"  {s} → {cast.get(s, default_voice + ' (mặc định)')}")
    _need_piper()
    cache: dict = {}
    pcm_all = bytearray()
    sr = None
    gap = b""
    for i, (spk, line) in enumerate(turns, 1):
        vid = cast.get(spk, default_voice) if spk else default_voice
        if on_progress:
            on_progress({
                "stage": "synth",
                "current": i,
                "total": len(turns),
                "text": f"{spk or '?'}: {line[:50]}",
                "voice": vid,
            })
        voice, syn = _load_voice(vid, use_cuda, cache, speed=speed)
        print(f"  [{i}/{len(turns)}] {spk or '?'}: {line[:50]}")
        sr, audio = _synth_text(voice, syn, line)
        if not gap:
            gap = b"\x00" * int(gap_sec * sr * 2)
        if pcm_all:
            pcm_all.extend(gap)
        pcm_all.extend(audio)
    assert sr
    _write_wav(out_wav, sr, bytes(pcm_all))
    print(f"[hội thoại] → {out_wav} ({out_wav.stat().st_size / 1024:.0f} KB, {len(pcm_all) / (sr * 2):.1f}s)")
    return out_wav


def pick_interactive(cat: dict) -> str:
    list_voices()
    raw = input("\nGõ id model (Enter = mặc định): ").strip()
    return raw or cat["default"]


def main() -> None:
    cat = load_catalog()
    ap = argparse.ArgumentParser(description="TTS lõi (Piper, CPU)")
    ap.add_argument("--list", action="store_true", help="Liệt kê toàn bộ giọng studio")
    ap.add_argument("--lang", default="", help="Lọc ngôn ngữ khi --list (vi, en, …)")
    ap.add_argument("--download", metavar="ID", help="Chỉ tải model, không đọc")
    ap.add_argument(
        "--mode",
        choices=("auto", "text", "srt", "dialogue"),
        default="auto",
        help="văn bản / srt / hội thoại (auto = đoán theo --srt/--script/--text)",
    )
    ap.add_argument("--model", default="", help="Giọng mặc định (id studio)")
    ap.add_argument("--text", default="", help="Văn bản, hoặc kịch bản hội thoại dán thẳng")
    ap.add_argument("--srt", default="", help="File .srt")
    ap.add_argument("--script", default="", help="File .txt kịch bản hội thoại (Tên: lời)")
    ap.add_argument(
        "--cast",
        action="append",
        default=[],
        help='Gán giọng: "Nam=adam1,Ngọc Huyền=ngoc_huyen" (lặp được)',
    )
    ap.add_argument("--out", default="", help="Đường dẫn WAV ra")
    ap.add_argument("--cuda", action="store_true", help="Thử GPU (không bắt buộc)")
    args = ap.parse_args()

    if args.list:
        list_voices(lang=args.lang)
        return
    known = studio_ids()
    if args.model and args.model not in known:
        print(f"Cảnh báo: {args.model} không có trong studio — vẫn thử tải.")
    if args.download:
        download(args.download)
        return

    voice_id = args.model or (pick_interactive(cat) if sys.stdin.isatty() else cat["default"])
    mode = args.mode
    if mode == "auto":
        if args.srt:
            mode = "srt"
        elif args.script:
            mode = "dialogue"
        else:
            mode = "dialogue" if (args.text and LINE_RE.search(args.text)) else "text"

    if mode == "srt":
        srt_path = Path(args.srt or args.script)
        if not srt_path.is_file():
            raise SystemExit("Mode SRT cần --srt đường/dẫn/file.srt")
        out = Path(args.out) if args.out else OUT_DIR / f"{voice_id}_{srt_path.stem}.wav"
        synthesize_srt(voice_id, srt_path, out, use_cuda=args.cuda)
        return

    if mode == "dialogue":
        if args.script:
            sp = Path(args.script)
            if not sp.is_file():
                raise SystemExit(f"Không thấy kịch bản: {sp}")
            script = sp.read_text(encoding="utf-8-sig")
            stem = sp.stem
        elif args.text:
            script = args.text
            stem = "dialogue"
        else:
            raise SystemExit("Mode hội thoại cần --script file.txt hoặc --text \"Nam: ...\"")
        out = Path(args.out) if args.out else OUT_DIR / f"hoi_thoai_{stem}.wav"
        synthesize_dialogue(voice_id, script, parse_cast(args.cast), out, use_cuda=args.cuda)
        return

    text = args.text
    if not text and args.script:
        text = Path(args.script).read_text(encoding="utf-8-sig")
    if not text:
        text = "Xin chào. Đây là thử nghiệm đọc tiếng Việt trên CPU."
    out = Path(args.out) if args.out else OUT_DIR / f"{voice_id}.wav"
    synthesize(voice_id, text, out, use_cuda=args.cuda)


if __name__ == "__main__":
    main()