# Bản ghi kiểm chứng — 2026-11-30

## Bổ sung 2026-12-01 — bản đóng gói 0.3.3

187 test Python đạt (106,48 giây), 25 test Apps Script đạt; ruff check/format (80 file) và pip check đạt.
Hai lỗi hàng đợi đã sửa: đóng hẳn hủy edit/export cả queued/running, resume trong lúc cleanup giữ đúng thứ tự;
3 ca regression mới qua worker Qt thật giữ manifest/revision/checkpoint, không tải lại source.
EXE chính/alias 0.3.3 đã cập nhật, dữ liệu cũ giữ nguyên. Đối chiếu 26 module PYZ với source, nền PNG và metadata;
MSVC giữ 14.51.36247.0. Smoke EXE đạt Key bắt buộc, ảnh nền/hàng đợi/catalog, decoder, Whisper base cache,
giọng Windows, FFmpeg và Deno. Khởi động thường bằng profile mới hiện Bản quyền trước MainWindow, thoát mã 0.
Báo cáo: `logs/packaged-smoke-0.3.3.json`, `logs/native-license-startup-0.3.3.json`, `dist/VideoAIStudio/BUILD_INFO.json`.
QA dùng profile tạm; không thay binding Key thật. Chưa nghiệm thu nhiều video với toàn bộ model thật hoặc Windows sạch khác.

## Bổ sung 0.3.2 — chế độ offline

`python -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q`: **114 passed**, 34,97 giây.
`node --test license-server/tests/server.test.cjs license-server/tests/admin.test.cjs`: **25 passed**.
Ruff check/format và pip check đạt. Gồm 13 test mạng mới, kiểm tra hủy tác vụ và tránh đảo thứ tự lock
giữa chính sách mạng với kết quả bản quyền; UI/provider đều chặn khi offline, nối lại phải xác thực.
Whisper base cache thật chạy decoder/VAD offline; monitor Windows + HEAD HTTPS thật xác định online.
EXE 0.3.2 chính/alias đã cập nhật, kiểm tra 16 module PYZ khớp source và runtime MSVC không bị hạ phiên bản.
Smoke decoder/model cache/Windows voice/FFmpeg/Deno và mở EXE bình thường qua cửa sổ bản quyền đều đạt.
Chưa ngắt card mạng thật, chưa kích hoạt Key Google thật hoặc thử trên Windows sạch khác.
Chi tiết và báo cáo tại [21-offline-network.md](21-offline-network.md); các số đo lịch sử bên dưới được giữ lại.

## Môi trường

Windows x64; Intel Core i7-1185G7, 4 core/8 thread; RAM khoảng 32 GB;
Intel Iris Xe, không sử dụng CUDA cho ASR/LLM. Python 3.12.4, PySide6 6.12.0.
faster-whisper 1.2.1, PyAV **18.1.1**, Ollama model **qwen3.5:4b** đã có trên máy.
Toàn bộ 55 distribution của môi trường được chốt trong `code/requirements-windows.lock.txt`.

## Test tự động

`python -X utf8 -m pytest code/tests -q`: **36 passed**.

- Parser/config, URL, finite timestamp, SRT rounding/Unicode và schema/ID dịch.
- Mode tải/phụ đề gốc/dịch; preflight lỗi không tải nội dung; cancellation không báo thành công.
- UI tự mở tùy chọn, stale probe, sidebar, đổi VI/EN giữ dữ liệu, thêm dòng và bản nháp mở lại.
- Mở history trong lúc link khác còn đang được nhận diện không bị kết quả probe cũ đẩy ngược về options.
- HTTP download, DASH video/audio tách riêng và merge, xuất MP4/mov_text, tái xuất sau sửa.
- Revision cũ được giữ nếu xuất hoặc commit manifest thất bại.
- Resume dùng lại video/transcript/translation, không gọi lại các model đã xong.
- HTTP Ollama kiểm soát: retry/schema/ID, hủy request đang chờ trong dưới 2 giây của test local.
- Decoder faster-whisper thực sự đọc WAV tổng hợp; test này không cần tải model.

## Lỗi tương thích đã tìm và sửa

Chạy model thật phát hiện faster-whisper 1.2.1 truyền `metadata_errors` vào `av.open`,
trong khi PyAV 19 đã bỏ đối số đó. Project ràng buộc `av>=14,<19`, lock phiên bản 18.1.1,
thêm regression test decoder. Không sửa trực tiếp thư viện trong `.venv`.
Tham chiếu upstream: [faster-whisper issue 1589](https://github.com/SYSTRAN/faster-whisper/issues/1589).

Preview tải media khi người dùng bấm Phát/tìm đoạn; player được dừng/nhả source khi đóng.
Fixture UI giải phóng widget trên main thread; suite và thử UI có media thật đều đạt sau thay đổi.

## Whisper và Ollama thật, không dùng provider giả

Clip 18,56 giây được tự tạo từ giọng đọc Windows SAPI và nền màu, không phải giọng người thu trực tiếp.
Nội dung bốn câu giới thiệu ứng dụng, phụ đề tiếng Việt, chỉnh nội dung và giữ video gốc.
Whisper base CPU/int8 tự nhận dạng tiếng Anh; Qwen3.5 4B dịch; FFmpeg xuất MP4.

| Lần thử | Tải/nạp | ASR | Dịch | MP4 |
| --- | ---: | ---: | ---: | ---: |
| File local, backend | 0,002 s | 6,977 s | 37,384 s | 1,449 s |
| URL HTTP local, backend | 0,579 s | 6,645 s | 33,564 s | 1,041 s |
| URL HTTP local, UI thật | 0,492 s | 6,253 s | 17,165 s | 1,155 s |

Các số đo là từng lần chạy trên máy này, khác tình trạng cache/model; không phải SLA hoặc benchmark tổng quát.
Bốn câu transcript/bản dịch được đọc đối chiếu với nội dung mẫu. Chưa đo WER trên tập giọng nói tự nhiên.

UI thật đã: paste URL → options → worker/model thật → hoàn thành → player nhận frame hợp lệ,
duration 18.560 ms → tìm đoạn 4 giây/caption đúng → sửa câu đầu → xuất lại → mở lại từ history → đổi VI/EN.
Playback kiểm tra ở chế độ offscreen và tắt tiếng để không phát âm thanh trong phiên phát triển.

Artifact trên máy (không commit):

- `cache/validation-real/ui-report.json`: số đo/frame và job đã thử.
- `cache/validation-real/editor-vi.png`, `editor-en.png`: ảnh UI với kết quả AI thật.
- `output/c2d54eadccac47e693200774bb740e68/`: job UI, video gốc, checkpoint và các revision.

## YouTube thật

Đã nhận diện video [Big Buck Bunny — Blender](https://www.youtube.com/watch?v=YE7VzlLtp-4),
tải với lựa chọn 480p và ghép luồng thành MKV: 49.155.254 byte, duration 596,544 giây,
một video stream 480p và một audio stream. Dùng yt-dlp 2026.11.23 và Deno 2.9.8.
Video trên kênh tác giả công bố Creative Commons Attribution; chỉ dùng để kiểm tra tải/ghép, không dùng làm clip ASR.

`cache/validation-real/youtube-download.json` lưu kết quả. Link test cũ `BaW_jenozKc` báo không còn sẵn có;
đã dùng nguồn đang truy cập được thay thế. Không suy ra mọi video riêng tư/giới hạn vùng/đăng nhập đều tải được.

## Bản portable

PyInstaller build thành công: `dist/VideoAIStudio/VideoAIStudio.exe`, đi kèm `_internal`.
Đã mở từ thư mục TEMP bằng `--smoke-test --smoke-model`:

```json
{"ok": true, "cached_whisper_model": true, "steps": 7, "decode": true, "ffmpeg": true, "deno": true}
```

Report bản cuối: `cache/packaged-final.json`; hash/version/smoke trong `dist/VideoAIStudio/BUILD_INFO.json`.
Model smoke chỉ dùng Whisper đã cache, không gọi mạng hoặc model Ollama.
Chưa thử trên máy Windows sạch khác; không đóng gói trọng số model AI hoặc cài Ollama cùng EXE.

## Bổ sung bản 0.1.1

46 test đạt, sửa token repetition Ollama và hoàn thành tác vụ thực 110 dòng;
quản lý model trong AI Settings đã kiểm tra với Ollama/Whisper có sẵn.
Chi tiết ở [15-ai-models-and-recovery.md](15-ai-models-and-recovery.md).
Số đo 0.1.0 ở các phần trước được giữ như bản ghi lịch sử.
