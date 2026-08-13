"""TTS lõi — Piper, CPU. 3 mode: văn bản · SRT · hội thoại.

  python speak.py --mode text --model ban_mai --text "Xin chào."
  python speak.py --mode srt --model adam1 --srt ../input.srt
  python speak.py --mode dialogue --script examples/hoi_thoai.txt \\
      --model adam1 --cast "Nam=adam1,Ngọc Huyền=ban_mai"
"""
from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import sys
import wave
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
MODELS_DIR = HERE / "models"
OUT_DIR = HERE / "out"
CATALOG = HERE / "models.json"
VOICES_JSON = HERE / "voices.json"  # 173 giọng Piper chính thức
STUDIO_JSON = HERE / "studio_piper.json"  # gói Voice Studio (HF dataset)
# Piper chính thức trên Hugging Face
HF_FMT = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
    "{fam}/{code}/{name}/{qual}/{code}-{name}-{qual}{ext}?download=true"
)
# Gói .onnx Voice Studio — public dataset
STUDIO_FMT = (
    "https://huggingface.co/datasets/lamyaya88a/video-editor-ngochuyen"
    "/resolve/main/{name}{ext}?download=true"
)


def load_catalog() -> dict:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def load_studio() -> list[dict]:
    if not STUDIO_JSON.is_file():
        return []
    return json.loads(STUDIO_JSON.read_text(encoding="utf-8"))


def studio_ids() -> set[str]:
    return {v["id"] for v in load_studio()}


def load_all_voices() -> dict:
    """Catalog đầy đủ rhasspy/piper-voices (173 giọng, 54 ngôn ngữ)."""
    if not VOICES_JSON.is_file():
        return {}
    return json.loads(VOICES_JSON.read_text(encoding="utf-8"))


def parse_voice_id(voice_id: str) -> dict:
    # vi_VN-vivos-x_low  → fam=vi, code=vi_VN, name=vivos, qual=x_low
    parts = voice_id.split("-")
    if len(parts) < 3:
        raise ValueError(f"Sai id model: {voice_id} (cần dạng lang-name-quality)")
    code, name, qual = parts[0], parts[1], "-".join(parts[2:])
    fam = code.split("_")[0]
    return {"fam": fam, "code": code, "name": name, "qual": qual, "id": voice_id}


def model_paths(voice_id: str) -> tuple[Path, Path]:
    onnx = MODELS_DIR / f"{voice_id}.onnx"
    cfg = MODELS_DIR / f"{voice_id}.onnx.json"
    return onnx, cfg


def is_ready(voice_id: str) -> bool:
    onnx, cfg = model_paths(voice_id)
    return onnx.is_file() and onnx.stat().st_size > 1000 and cfg.is_file()


def download(voice_id: str) -> Path:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    onnx, cfg = model_paths(voice_id)
    studio = voice_id in studio_ids()
    for ext, dest in ((".onnx", onnx), (".onnx.json", cfg)):
        if dest.is_file() and dest.stat().st_size > 0:
            print(f"  đã có {dest.name}")
            continue
        if studio:
            url = STUDIO_FMT.format(name=voice_id, ext=ext)
        else:
            url = HF_FMT.format(ext=ext, **parse_voice_id(voice_id))
        print(f"  tải {dest.name} …")
        with urlopen(url, timeout=180) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f)
        print(f"  xong {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)")
    return onnx


def list_models(lang: str = "") -> None:
    all_v = load_all_voices()
    cat = load_catalog()
    if not all_v:
        print("Thiếu voices.json — chỉ hiện danh sách ngắn.")
        for v in cat["voices"]:
            print(f"  {v['id']}  {v['name']}")
        return

    items = []
    for vid, meta in sorted(all_v.items()):
        code = meta.get("language", {}).get("code", vid.split("-")[0])
        if lang and not (
            code.lower().startswith(lang.lower())
            or vid.lower().startswith(lang.lower().replace("-", "_"))
        ):
            continue
        items.append((vid, meta))

    print(f"Piper chính thức: {len(all_v)} giọng / 54 ngôn ngữ")
    if lang:
        print(f"Lọc --lang {lang}: {len(items)} giọng\n")
    else:
        print("Dùng --lang vi  (hoặc en_US, de_DE…) để lọc\n")

    current_lang = None
    n = 0
    for vid, meta in items:
        code = meta.get("language", {}).get("code", "")
        if code != current_lang:
            current_lang = code
            native = meta.get("language", {}).get("name_native", "")
            eng = meta.get("language", {}).get("name_english", "")
            print(f"\n[{code}] {native} / {eng}")
        mark = "OK" if is_ready(vid) else "  "
        q = meta.get("quality", "")
        name = meta.get("name", "")
        nspk = meta.get("num_speakers", 1)
        extra = f"  speakers={nspk}" if nspk and nspk > 1 else ""
        print(f"  [{mark}] {vid:36}  {name} ({q}){extra}")
        n += 1
    print(f"\nTổng hiện: {n}   mặc định: {cat['default']}")
    print("Tải + đọc:  python speak.py --model <id> --text \"...\"")
    print("Gói Voice Studio (Ngọc Huyền…):  python speak.py --list-studio")


def list_studio() -> None:
    rows = load_studio()
    print("Gói Piper Voice Studio")
    print("Nguồn: huggingface.co/datasets/lamyaya88a/video-editor-ngochuyen")
    print("(file .onnx public; không phải 3 giọng Piper HF)\n")
    for v in rows:
        mark = "OK" if is_ready(v["id"]) else "  "
        print(f"  [{mark}] {v['id']:24}  {v['name']}  ({v.get('gender','')})")
    print(f"\n{len(rows)} giọng. Ví dụ:")
    print("  python speak.py --model ngoc_huyen --text \"Xin chào.\"")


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


def _load_voice(voice_id: str, use_cuda: bool, cache: dict | None = None):
    from piper import PiperVoice, SynthesisConfig

    if cache is not None and voice_id in cache:
        return cache[voice_id]
    if not is_ready(voice_id):
        print(f"Chưa có model {voice_id} — đang tải…")
        download(voice_id)
    onnx, cfg = model_paths(voice_id)
    print(f"Load {onnx.name} (CPU{'/CUDA' if use_cuda else ''})…")
    pair = (PiperVoice.load(onnx, config_path=cfg, use_cuda=use_cuda), SynthesisConfig())
    if cache is not None:
        cache[voice_id] = pair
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


def synthesize(voice_id: str, text: str, out_wav: Path, use_cuda: bool = False) -> Path:
    _need_piper()
    voice, syn = _load_voice(voice_id, use_cuda)
    sr, pcm = _synth_text(voice, syn, text)
    _write_wav(out_wav, sr, pcm)
    print(f"[văn bản] {out_wav} ({out_wav.stat().st_size / 1024:.0f} KB)")
    return out_wav


def synthesize_srt(voice_id: str, srt_path: Path, out_wav: Path, use_cuda: bool = False) -> Path:
    cues = parse_srt(srt_path)
    if not cues:
        raise SystemExit(f"Không đọc được cue nào từ {srt_path}")
    print(f"[SRT] {srt_path.name}: {len(cues)} câu")
    _need_piper()
    voice, syn = _load_voice(voice_id, use_cuda)
    chunks: list[tuple[float, bytes, int]] = []
    sr = None
    for i, (start, end, text) in enumerate(cues, 1):
        print(f"  [{i}/{len(cues)}] {start:.2f}s  {text[:60]}")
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
    """'Nam=adam1,Ngọc Huyền=ban_mai' hoặc nhiều lần --cast."""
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
) -> Path:
    turns = parse_dialogue(script)
    if not turns:
        raise SystemExit("Kịch bản trống (cần dòng dạng Tên: lời)")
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
        voice, syn = _load_voice(vid, use_cuda, cache)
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
    list_models(lang="vi")
    print("\nGợi ý nhanh (models.json):")
    for i, v in enumerate(cat["voices"], 1):
        print(f"  {i}. {v['id']}  — {v['name']}")
    raw = input("\nGõ id model (Enter = mặc định): ").strip()
    return raw or cat["default"]


def main() -> None:
    cat = load_catalog()
    ap = argparse.ArgumentParser(description="TTS lõi (Piper, CPU)")
    ap.add_argument("--list", action="store_true", help="Liệt kê toàn bộ model Piper")
    ap.add_argument("--list-studio", action="store_true", help="Liệt kê gói Ngọc Huyền / Ban Mai…")
    ap.add_argument("--lang", default="", help="Lọc ngôn ngữ khi --list (vi, en_US, …)")
    ap.add_argument("--download", metavar="ID", help="Chỉ tải model, không đọc")
    ap.add_argument(
        "--mode",
        choices=("auto", "text", "srt", "dialogue"),
        default="auto",
        help="văn bản / srt / hội thoại (auto = đoán theo --srt/--script/--text)",
    )
    ap.add_argument("--model", default="", help="Giọng mặc định (id Piper hoặc gói studio)")
    ap.add_argument("--text", default="", help="Văn bản, hoặc kịch bản hội thoại dán thẳng")
    ap.add_argument("--srt", default="", help="File .srt")
    ap.add_argument("--script", default="", help="File .txt kịch bản hội thoại (Tên: lời)")
    ap.add_argument(
        "--cast",
        action="append",
        default=[],
        help='Gán giọng: "Nam=adam1,Ngọc Huyền=ban_mai" (lặp được)',
    )
    ap.add_argument("--out", default="", help="Đường dẫn WAV ra")
    ap.add_argument("--cuda", action="store_true", help="Thử GPU (không bắt buộc)")
    args = ap.parse_args()

    if args.list:
        list_models(lang=args.lang)
        return
    if args.list_studio:
        list_studio()
        return
    known = set(load_all_voices()) | {v["id"] for v in cat["voices"]} | studio_ids()
    if args.model and args.model not in known:
        print(f"Cảnh báo: {args.model} không có trong catalog — vẫn thử tải.")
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
