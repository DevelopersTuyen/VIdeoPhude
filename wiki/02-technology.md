# Công nghệ

Đây là lựa chọn triển khai ban đầu, chưa phải danh sách thành phần đã tích hợp.

| Thành phần | Lựa chọn | Ghi chú triển khai |
| --- | --- | --- |
| Runtime | Python 3.12 64-bit | Môi trường riêng `.venv` tại gốc |
| UI | PySide6, Qt Widgets | Hợp với ứng dụng Windows và khung điều hướng hiện tại |
| Video preview | Qt Multimedia, QMediaPlayer | Cần kiểm tra codec và thiết bị trên Windows |
| ASR | faster-whisper/CTranslate2 | Model `base`, CPU/int8 khởi đầu |
| Dịch local | Ollama HTTP API, `qwen3.5:4b` | httpx async, hủy request, model thật đã thử |
| Media | FFmpeg, FFprobe qua subprocess | Parse metadata, extract WAV, mux phụ đề/audio |
| Download | yt-dlp | Deno/JS runtime khi extractor yêu cầu |
| TTS offline | Piper CLI và model vi_VN | Model ONNX/JSON do người dùng chuẩn bị |
| Online tùy chọn | API tương thích OpenAI, Edge-TTS | Key qua biến môi trường; mặc định tắt |
| Capture live | WASAPI loopback | Chọn binding Python sau spike thiết bị |
| Audio | NumPy và FFmpeg | Chỉ cài khi bắt đầu pipeline |
| Persistence | JSON, SRT; SQLite sau | Dễ kiểm tra artifact ở MVP |
| Chất lượng code | Ruff, pytest | Không cần model trong unit test |

## Nhóm dependency

- Mặc định: PySide6 để mở cửa sổ khung.
- `dev`: Ruff và pytest.
- `processing`: faster-whisper, httpx, yt-dlp và NumPy; chưa có adapter triển khai.
- `online`: Edge-TTS; chưa có fallback triển khai.
- Công cụ hệ thống/model không được `pip install` tự cài thay.

Đã chốt `code/requirements-windows.lock.txt` sau kiểm tra Windows x64/Python 3.12.
faster-whisper 1.2.1 dùng PyAV <19 (đã thử 18.1.1); không nâng dependency riêng lẻ bỏ qua constraint.
PyInstaller tạo portable; Deno được cài từ package chính thức, FFmpeg từ imageio-ffmpeg.

## Nguồn kỹ thuật

- [Qt for Python — Getting Started](https://doc.qt.io/qtforpython-6/gettingstarted.html)
- [Qt Multimedia](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/index.html)
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [Ollama API](https://docs.ollama.com/api)
- [FFmpeg documentation](https://ffmpeg.org/documentation.html)
- [Piper Vietnamese voices — nguồn từ README gốc](https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN)

Khi tích hợp Piper, xác minh bản CLI, voice và giấy phép thực tế; đường dẫn model trong
README gốc chưa phải bằng chứng một voice cụ thể đã chạy được.
