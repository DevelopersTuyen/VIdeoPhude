# Bản Windows portable

## Mở bản đã build

`dist/VideoAIStudio/Video.O.T.exe`. Giữ nguyên thư mục `_internal` cùng cấp.
Có `README.txt` hướng dẫn nhanh và `THIRD_PARTY_NOTICES.txt` trong bundle.
Dung lượng phụ thuộc dependency đi kèm; không chứa model AI.

Bản hiện tại **0.3.3** đã kiểm tra smoke và mở bình thường bằng profile mới: cửa sổ bản quyền xuất hiện
trước màn hình xử lý. Có theo dõi mất mạng và khóa tính năng Internet, xem [21-offline-network.md](21-offline-network.md).
Cả EXE chính và alias `VideoAIStudio.exe` cùng phiên bản; config/output/cache/draft được giữ nguyên.
0.3.3 gồm sửa shutdown/resume hàng đợi, Key đã lưu, giọng song song, chấm mạng, ảnh nền và catalog tải model.
187 test Python + 25 test JavaScript đạt; 26 module đóng gói khớp source, nền ảnh khớp bản gốc,
MSVC runtime 14.51.36247.0. Smoke gồm giọng Windows/Whisper cache thật; không gửi phụ đề khách hoặc kích hoạt Key thật.

Chạy trong thư mục có quyền ghi: config, cache/draft và output đặt cạnh EXE.
Ollama/model là tài nguyên trên máy người dùng; app chỉ chạy dịch vụ local đã cài, không tự tải model LLM.
Whisper tải khi bắt đầu nhận dạng nếu chưa cache. FFmpeg và Deno nằm trong bundle.

## Build lại

Python 3.12 x64, từ gốc workspace:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Dependencies dùng constraint `code/requirements-windows.lock.txt`.
Spec tại `code/VideoAIStudio.spec`; launcher dùng `runtime.project_root()` để không phụ thuộc working directory.
Spec tự chạy `code/scripts/prepare_branding.py`: lấy `logo.png` ở gốc dự án, tạo ICO nhiều kích thước,
đóng gói logo PNG và thông tin sản phẩm Windows **Video.O.T**. EXE có tên `Video.O.T.exe`;
tên thư mục bundle/package nội bộ được giữ để dùng tiếp dữ liệu hiện có.
Nếu `dist/VideoAIStudio` đã tồn tại, build mới đi vào `dist/release-<timestamp>-<id>/VideoAIStudio`,
không xóa output/config/cache của bản cũ. Đường dẫn thực tế được in sau khi build.

Sau khi chủ động đổi dependency, kiểm tra lại decoder, pipeline, preview và smoke trước khi chốt lockfile mới.
Đặc biệt giữ ràng buộc PyAV tương thích với faster-whisper, không tự nâng toàn bộ lên latest.

## Kiểm tra bản build

```powershell
$app = Resolve-Path .\dist\VideoAIStudio\Video.O.T.exe
Start-Process -FilePath $app -ArgumentList '--smoke-test' -WindowStyle Hidden -Wait
```

Report mặc định ở `cache/smoke-report.json` cạnh EXE. Cờ `--smoke-model` kiểm tra thêm
Whisper base đã cache với `local_files_only=True`; không dùng cờ này trên máy chưa có model.
`--smoke-report <path>` chọn nơi ghi report.

Đây là bản build và kiểm tra cục bộ trên máy phát triển, chưa nghiệm thu máy sạch, ký số hay phát hành lên dịch vụ bên ngoài.
