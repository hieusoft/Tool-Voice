# tts_core — chỉ phần đọc chữ (Piper, CPU)

Không login, không license, không Colab, không GPU bắt buộc.

## Chạy

Cần Python 3.10+:

```text
pip install piper-tts onnxruntime
```

```text
# 1) Văn bản
python speak.py --mode text --model ban_mai --text "Xin chào."

# 2) SRT (khớp timeline)
python speak.py --mode srt --model adam1 --srt ..\input.srt

# 3) Hội thoại (nhiều giọng)
python speak.py --mode dialogue --script examples\hoi_thoai.txt --model adam1 --cast "Nam=adam1,Ngọc Huyền=ban_mai"
```

Không ghi `--model` thì dùng mặc định `vi_VN-vivos-x_low`. File ra: `out/<model>.wav`.

Chọn model khi chạy không tham số:

```text
python speak.py
```

## Model

`voices.json` = **173 giọng Piper chính thức**, 54 ngôn ngữ (Hugging Face `rhasspy/piper-voices`).

```text
python speak.py --list
python speak.py --list --lang vi
python speak.py --list --lang en_US
```

Tiếng Việt trên Piper công khai chỉ có 3: `vivos-x_low`, `25hours_single-low`, `vais1000-medium`.

