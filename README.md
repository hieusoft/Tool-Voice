# tts_core — chỉ phần đọc chữ (Piper, CPU)

Không login, không license, không Colab, không GPU bắt buộc.

## Giao diện

GUI desktop (PySide6), gọi thẳng `speak.py` — không cần server:

```text
pip install -r requirements.txt
python gui.py
```

4 tab: **Văn bản**, **SRT**, **Hội thoại** (nhiều giọng), **Thư viện** (173 giọng Piper + gói Studio, tải model ngay trong app). Không login.

## CLI

Cần Python 3.10+:

```text
pip install -r requirements.txt
```

```text
# 1) Văn bản
python speak.py --mode text --model ban_mai --text "Xin chào."

# 2) SRT (khớp timeline)
python speak.py --mode srt --model adam1 --srt ..\input.srt

# 3) Hội thoại (nhiều giọng)
python speak.py --mode dialogue --script examples\hoi_thoai.txt --model adam1 --cast "Nam=adam1,Ngọc Huyền=ngoc_huyen"
```

Không ghi `--model` thì dùng mặc định `ngoc_huyen`. File ra: `out/<model>.wav`.

Chọn model khi chạy không tham số:

```text
python speak.py
```

## Model

Chỉ dùng gói giọng từ Hugging Face dataset `lamyaya88a/video-editor-ngochuyen` (**45 giọng**).

```text
python speak.py --list
python speak.py --list --lang vi
python speak.py --list --lang en
```

Model được tải về tự động vào `models/`. Xem/xoá để tiết kiệm dung lượng.

