# Môi trường phát triển

## Cài và chạy

Windows 10/11, Python 3.12 64-bit và Python Launcher. Chạy tại gốc dự án:

```powershell
py -0p
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

Setup dùng `py -3.12`, tạo `.venv`, cài editable `code[dev,processing]`, sao chép config
mẫu nếu chưa có. Chạy lại không ghi đè config. Script dùng UTF-8 khi chạy pip/app để hỗ trợ
đường dẫn có dấu trên PowerShell Windows. Không tự tải model hoặc mở Ollama.

## Điều kiện theo tính năng

| Tính năng | Điều kiện |
| --- | --- |
| Mở app / đổi ngôn ngữ | PySide6 |
| Nhận diện / tải link | yt-dlp; mạng; quyền truy cập nguồn video |
| Nhận dạng lời nói | faster-whisper, CTranslate2 và model Whisper được tải khi chạy |
| Dịch | Ollama đang chạy trên máy, model đã có, httpx |
| MP4 có phụ đề | FFmpeg trong PATH hoặc binary từ imageio-ffmpeg |
| Đọc track video trong test | PyAV, đi kèm dependency của faster-whisper |

Setup và portable đã có Deno. Downloader chọn chất lượng và ghép video/audio riêng bằng FFmpeg.
Nguồn chỉ có một định dạng có thể giữ định dạng sẵn có.

Để chuẩn bị dịch local:

```powershell
ollama --version
ollama pull qwen3.5:4b
```

Mở Ollama trước khi chọn dịch. App kiểm tra kết nối/model trước khi tải video cho job dịch.
App cũng có thể khởi động dịch vụ Ollama đã cài khi tìm model hoặc preflight, chỉ bind loopback.
Whisper chưa có cache sẽ tải model khi nhận dạng; không tải lúc mở UI. CPU/int8 là cấu hình đầu.
CUDA cần kiểm tra driver và thư viện trước khi bật.

## Cấu hình hiện dùng

`config.json` tại gốc: `output_dir`, `whisper_model`, `target_language`, `ollama_url`,
`ollama_model`, `device`, `compute_type`, `source_language`.
UI lấy mặc định model/ngôn ngữ từ config khi mở; lựa chọn trong bảng tùy chọn được dùng cho job.
Endpoint Ollama của workflow hiện tại chỉ cho phép loopback. Các trường TTS/online/live trong
mẫu là dành cho giai đoạn sau, chưa có tính năng tương ứng.

## Kiểm tra

```powershell
.\.venv\Scripts\python.exe -X utf8 -m compileall -q code/src
.\.venv\Scripts\python.exe -X utf8 -m ruff check code
.\.venv\Scripts\python.exe -X utf8 -m ruff format --check code
.\.venv\Scripts\python.exe -X utf8 -m pytest code/tests -m 'not integration'
.\.venv\Scripts\python.exe -X utf8 -m pytest code/tests -m integration
.\.venv\Scripts\python.exe -X utf8 -m pip check
```

UI test chạy offscreen. Test tích hợp dựng HTTP server localhost và media tổng hợp, không dùng
link cá nhân hoặc tải model. Kết quả API Ollama trong test do server kiểm soát; không đo chất lượng dịch.

Khi thử nghiệm thật, ghi link được phép dùng, cấu hình máy, model, thời gian từng bước và artifact.
Kết quả đã chạy được ghi ở `13-validation.md`; build/smoke ở `14-windows-release.md`.
Không ghi API key, authorization header hay thông tin đăng nhập vào source/log.

## Chẩn đoán

- Thiếu dependency: chạy lại setup, kiểm tra đúng `.venv`.
- Không nhận diện được link: kiểm tra nguồn, mạng, runtime JS và yêu cầu đăng nhập.
- Ollama chưa kết nối: mở Ollama trên máy; kiểm tra model trong `ollama list`.
- Model khác mặc định: sửa `ollama_model` trong config, hoặc chọn model Whisper ở UI.
- Hủy/đóng app là cooperative: request hiện tại/model load/inference có thể chưa dừng tức thì.
