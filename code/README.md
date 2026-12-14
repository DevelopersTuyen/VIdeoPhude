# Mã nguồn

Package Python 3.12 dùng bố cục `src`, được cài editable bởi `setup.ps1` ở gốc.

| Module | Trách nhiệm đã triển khai |
| --- | --- |
| `app.py`, `__main__.py` | Khởi tạo ứng dụng Qt, chọn font và entry point |
| `ui/main_window.py` | Dán link, tự nhận diện, tùy chọn, sidebar 7 bước, editor kết quả |
| `ui/i18n.py` | Catalog VI/EN, cập nhật tại chỗ và độc lập dữ liệu video |
| `ui/worker.py` | QThread adapter, tiến độ/lỗi/hủy, trả affinity về UI sau task để tránh deadlock Qt khi dọn worker |
| `ui/preview.py`, `dialogs.py` | Player/caption, settings và history |
| `ui/ai_settings.py` | Hướng dẫn AI VI/EN, quản lý/tải model nền và hủy an toàn |
| `ui/audio_dialog.py` | Mute/volume, giọng nam/nữ, nhịp đọc, consent và nghe thử nền |
| `ui/voice_library_dialog.py`, `providers/voice_library.py` | Thư viện giọng có tên; lọc vùng/nam nữ, catalogue Edge, tải/nghe/chọn và giữ lựa chọn theo tác vụ |
| `providers/vieneu_speech.py`, `assets/vieneu-runtime.json`, `assets/vieneu-worker.py` | VieNeu 3.8.7/25 preset Việt, một bộ CPU tải riêng, worker giữ model; không cài SDK vào venv chính, không cần CUDA |
| `providers/piper_speech.py` | Piper CPU standalone, model/runtime ghim SHA, tải/staging/repair và tiếng Việt/Anh offline |
| `ui/subtitle_appearance.py` | Kích thước/màu/độ đậm nền, màu/cỡ chữ, xem bố cục với frame đọc trong worker |
| `ui/license_dialog.py` | Kích hoạt, kiểm tra và hủy kích hoạt Key trong worker nền, VI/EN |
| `ui/support_dialog.py` | QR Zalo dùng chung cho Hỗ trợ/Đăng ký; local, không cần Key/Internet |
| `ui/publish_dialog.py`, `services/content.py`, `providers/content_ai.py` | AI đọc phụ đề mới nhất, ba phương án bài đăng, transcript TXT và áp dụng/lưu có chủ đích |
| `ui/research_dialog.py`, `providers/discovery.py`, `providers/research_browser.py` | Tìm link đa nền tảng qua chỉ mục/API, consent/offline, từ khóa Trung/Anh, dịch tiêu đề và chuyển sang tác vụ mới |
| `providers/platform_search.py` | Tìm ngầm trực tiếp bằng browser riêng, đọc DOM, kết quả từng phần, đóng và xác nhận cổng trước 100% |
| `ui/content_task.py`, `storage/content.py`, `domain/content.py` | Worker đóng an toàn, ResourceGate model, cache/thư viện ý tưởng, CSV và API key DPAPI |
| `ui/theme.py`, `ui/background.py` | Theme tối cố định, guard palette Windows và nền ảnh chung màn hình chính/dialog |
| `ui/batch_dialog.py`, `services/batch.py` | Kiểm tra hàng loạt trong worker, cấu hình chung, queue nguồn hợp lệ |
| `ui/speakers_dialog.py` | Hồ sơ giọng và phân vai thủ công theo cue, không tự gửi text online |
| `ui/clip_dialog.py`, `media/clips.py` | Preview frame local, cắt/fit/crop theo đoạn xuất, đổi mốc SRT/TTS |
| `ui/video_editor.py`, `domain/timeline.py`, `services/timeline_export.py` | Tách/cắt/đổi thứ tự/ghép các đoạn của một nguồn, sửa và kéo phụ đề, draft và xuất có checkpoint; xem wiki/47 |
| `ui/image_video_dialog.py`, `ui/image_video_canvas.py`, `domain/image_video.py`, `services/image_video.py`, `media/image_video.py`, `providers/image_reader.py` | Video từ nền/ảnh gốc cố định và các ảnh đọc; OCR local, nguyên văn/dịch, giọng theo từng ảnh, kéo bố cục và cache/resume; xem wiki/48 |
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

Douyin: chuẩn hóa Jingxuan/modal_id và chọn cookie Netscape local theo phiên ứng dụng;
xem `../wiki/24-douyin-download.md`. Cookie chỉ đọc trong worker, không lưu trong cấu hình/tác vụ.
