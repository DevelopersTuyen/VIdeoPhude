# Hướng dẫn làm việc trong VideoPhuDe

## Ngữ cảnh

- Sản phẩm: Video.O.T (tên cũ Video AI Studio), desktop Windows, Python 3.12 + PySide6.
- Đọc `wiki/10-status.md`, `wiki/08-roadmap.md` và tài liệu liên quan trước khi sửa.
- `wiki/` là tài liệu đang dùng; `wiki/reference-original-readme.md` chỉ là tham chiếu lịch sử.
- Mẫu thiết kế nằm ở `Ảnh giao diện/download.svg`; không ghi đè bản gốc khi thử giao diện.
- Quy trình hiện tại theo yêu cầu người dùng là wizard URL 7 bước trong `wiki/12-url-workflow.md`.
  Sidebar thể hiện tiến độ tác vụ, thay cho danh sách 8 module của bản mẫu ban đầu.
- Tài liệu và giải thích dùng tiếng Việt; tên biến/module dùng tiếng Anh.
- Giao diện hỗ trợ `vi` và `en`. Chuỗi UI đặt trong `ui/i18n.py`; khi thêm màn hình,
  bổ sung đủ hai bản dịch và cập nhật chữ tại chỗ khi đổi ngôn ngữ, không dựng lại màn hình.

## Cách triển khai

- Mã nguồn ở `code/src/video_ai_studio/`, dùng import tuyệt đối theo package.
- Đi theo một lát cắt chức năng có thể chạy và kiểm chứng; tránh tạo hàng loạt stub giả hoạt động.
- UI chỉ hiển thị và nhận thao tác. Không chạy model, FFmpeg hoặc request mạng trên Qt main thread.
- Domain không phụ thuộc Qt hoặc SDK AI. Provider giao tiếp qua hợp đồng trong `providers/`.
- Không tự gửi nội dung ra dịch vụ online; cần cấu hình hợp lệ và thao tác cho phép rõ ràng.
- Không hardcode API key, đường dẫn cá nhân, thông số GPU hoặc trạng thái AI đang sẵn sàng.
- Gọi subprocess bằng danh sách đối số, tránh `shell=True`; giữ đường dẫn Unicode và có khoảng trắng.
- Tác vụ có tiến độ, lỗi hữu ích, điểm kiểm tra hủy và thư mục output riêng.
- Không commit video thật, model, cache, `.venv`, API key hoặc file cấu hình cá nhân.
- Không tự thêm web frontend, server, Docker hay framework mới khi chưa có nhu cầu trong tính năng.

## Kiểm chứng và bàn giao

- Chạy kiểm tra phù hợp với thay đổi; ghi rõ lệnh đã chạy và giới hạn kiểm chứng.
- Lint: `.venv/Scripts/python.exe -m ruff check code`.
- Format: `.venv/Scripts/python.exe -m ruff format --check code`.
- Test khi đã có test: `.venv/Scripts/python.exe -m pytest code/tests`.
- Thư mục tests rỗng không được báo là đã có bộ kiểm thử đạt.
- Với UI, xác minh trạng thái hiển thị; với pipeline, kiểm tra artifact thực tế và dữ liệu lỗi.
- Cập nhật `wiki/10-status.md` và trạng thái task ở `wiki/08-roadmap.md` sau tính năng.
- Không khẳng định end-to-end, realtime hoặc chất lượng model khi chưa đo trên máy thực tế.
- Dùng `code/requirements-windows.lock.txt` khi cài/build. faster-whisper 1.2.1 không tương thích
  PyAV 19; giữ pin và chạy regression decoder trước khi đổi dependency.
- Kiểm chứng model thật/binary đã có trong `wiki/13-validation.md`; không nhầm với test provider giả.
- Khi build lại, giữ nguyên config/output/draft của bản portable đã có; script dùng thư mục build mới.
