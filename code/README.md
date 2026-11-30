# Mã nguồn

Package Python 3.12 dùng bố cục `src`, được cài editable bởi `setup.ps1` ở gốc.

| Module | Trách nhiệm đã triển khai |
| --- | --- |
| `app.py`, `__main__.py` | Khởi tạo ứng dụng Qt, chọn font và entry point |
| `ui/main_window.py` | Dán link, tự nhận diện, tùy chọn, sidebar 7 bước, editor kết quả |
| `ui/i18n.py` | Catalog VI/EN, cập nhật tại chỗ và độc lập dữ liệu video |
| `ui/worker.py` | QThread adapter, tín hiệu tiến độ, lỗi, hủy và cleanup |
| `ui/preview.py`, `dialogs.py` | Player/caption, settings và history |
| `ui/ai_settings.py` | Hướng dẫn AI VI/EN, quản lý/tải model nền và hủy an toàn |
| `ui/audio_dialog.py` | Mute/volume, giọng nam/nữ, nhịp đọc, consent và nghe thử nền |
| `ui/license_dialog.py` | Kích hoạt, kiểm tra và hủy kích hoạt Key trong worker nền, VI/EN |
| `ui/connectivity.py` | Theo dõi mạng Windows và kiểm tra HTTPS bất đồng bộ, không gửi nội dung người dùng |
| `services/connectivity.py` | Chính sách mạng dùng chung; chặn request offline và hủy tác vụ Internet |
| `licensing/` | Policy được build vào app, RS256, DPAPI, một thiết bị, offline và kiểm tra hạn |
| `domain/workflow.py` | Options, Segment, Progress, JobResult, URL và cancellation |
| `providers/contracts.py` | Hợp đồng downloader, ASR, translation |
| `providers/downloader.py` | Metadata và tải một video qua yt-dlp |
| `providers/asr.py` | Lazy faster-whisper, cache một model theo cấu hình |
| `providers/translation.py` | Ollama local, batch 8 segment, validate ID, retry hữu hạn |
| `providers/model_manager.py` | Inventory/nạp/pull Ollama, kiểm tra/tải Whisper dùng cache chung |
| `providers/speech.py` | Edge có opt-in, Windows SAPI offline, PCM, tốc độ/cao độ và nghỉ |
| `services/pipeline.py` | Điều phối các bước và xuất lại bản chỉnh sửa |
| `services/translation.py` | Checkpoint từng nhóm dịch, fingerprint và tiếp tục dòng còn thiếu |
| `media/subtitles.py` | SRT, FFmpeg, track mềm và chữ gắn trực tiếp dưới hình/overlay nền bán trong suốt |
| `media/audio.py` | Cache/căn giọng theo cue, mute/mix/thay audio và xuất MP4 |
| `storage/config.py`, `jobs.py` | Đọc config, ghi JSON atomically và manifest |
| `live/` | Nơi phát triển tương lai, chưa có capture |

## Chạy và kiểm tra từ gốc

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\run.ps1
.\.venv\Scripts\python.exe -X utf8 -m ruff check code
.\.venv\Scripts\python.exe -X utf8 -m ruff format --check code
.\.venv\Scripts\python.exe -X utf8 -m pytest code/tests -m 'not integration'
.\.venv\Scripts\python.exe -X utf8 -m pytest code/tests -m integration
```

Test không tự tải mô hình hoặc gọi dịch vụ bên ngoài. Test tích hợp dùng HTTP localhost,
video tổng hợp, FFmpeg/PyAV thật và server mô phỏng API Ollama; đây không phải test chất lượng AI.

Dependency mặc định: PySide6 và yt-dlp. `processing`: faster-whisper, httpx, NumPy,
imageio-ffmpeg. Setup cài `dev,processing`; nhóm `online` vẫn chưa được nối vào workflow.
Dependency được chốt trong `requirements-windows.lock.txt`; setup/build dùng constraint này.
`cryptography` xác minh token bản quyền. Mã Google Apps Script ở `../license-server/`;
build mặc định dùng `.private/licensing/public-client.json` và luôn bật bản quyền.
Source cũng yêu cầu policy hợp lệ; `licensing/bootstrap.py` khóa luồng vào ứng dụng trước kiểm tra Key.
`runtime.py` xác định gốc dữ liệu khi chạy source hoặc portable, không phụ thuộc working directory.
`launcher.py`, `VideoAIStudio.spec` và `../build.ps1` tạo bản Windows; xem `../wiki/14-windows-release.md`.

Tùy chọn ngôn ngữ UI lưu riêng bằng `QSettings`, key `ui/language`.
Cấu hình pipeline đọc từ `config.json`, tương đối theo gốc dự án khi chạy `run.ps1`.
