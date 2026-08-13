"""Tải toàn bộ model studio (dataset video-editor-ngochuyen) vào models/. Thoát khi đủ."""
from __future__ import annotations

import sys
from pathlib import Path

import speak

HERE = Path(__file__).resolve().parent
speak.MODELS_DIR = HERE / "models"


def main() -> int:
    rows = speak.load_studio()
    ids = [v["id"] for v in rows]
    print(f"{len(ids)} giọng trong studio_piper.json")
    failed = []
    for i, vid in enumerate(ids, 1):
        if speak.is_ready(vid):
            print(f"[{i}/{len(ids)}] {vid}: đã có, bỏ qua")
            continue
        print(f"[{i}/{len(ids)}] {vid}: đang tải…")
        try:
            speak.download(vid)
        except Exception as e:
            print(f"  LỖI {vid}: {e}")
            failed.append(vid)
    n = sum(1 for v in ids if speak.is_ready(v))
    print(f"\nXong: {n}/{len(ids)} model sẵn sàng.")
    if failed:
        print("Lỗi:", ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    raise SystemExit(main())