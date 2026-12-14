# Phiên bản, hỗ trợ và đăng ký sử dụng

Cập nhật 2026-12-01. Đã build/cập nhật **product 0.4.5** theo yêu cầu mới.
EXE chính và alias trong `dist/VideoAIStudio` có đủ phiên bản/Hỗ trợ/Đăng ký và QR gốc;
smoke bản đóng gói, 39 module khớp source và native startup gate đạt.

- Góc dưới bên phải màn hình chính hiển thị phiên bản và nút **Hỗ trợ**.
  Không dùng vùng thông báo tác vụ để hiển thị phiên bản, nên thông báo cũ vẫn còn.
- Màn hình bản quyền có nút **Đăng ký sử dụng**, dùng được ngay khi chưa có Key,
  chưa kích hoạt, hoặc offline. Nút chỉ mở thông tin liên hệ, không cấp quyền vào ứng dụng.
- Hai nút dùng chung `ui/support_dialog.py`. Cửa sổ đọc ảnh tại máy; không gọi mạng,
  mở trình duyệt, gửi tin nhắn hay thay đổi Key/thiết bị. Hiển thị VI/EN;
  cửa sổ hỗ trợ đang mở đổi chữ tại chỗ khi ngôn ngữ màn hình chính thay đổi.
- Phiên bản local đọc `code/pyproject.toml`, tránh metadata editable cũ;
  bản đóng gói đọc metadata distribution được đưa vào bởi spec.

## Ảnh QR gốc

Lưu **đúng ảnh Zalo gốc người dùng đã gửi** thành `qr.png` trong thư mục gốc dự án,
cùng cấp `logo.png` và `run.ps1`. Sau đó đóng/mở lại cửa sổ Hỗ trợ/Đăng ký để đọc ảnh;
không cần build hoặc chạy lại pipeline video. Khi chưa có ảnh, cửa sổ thông báo thiếu ảnh
và hiển thị liên hệ Tuyến • Zalo: 035.303.1101, không tạo mã QR giả.

`code/scripts/prepare_branding.py` sao chép nguyên byte sang
`code/src/video_ai_studio/assets/support-qr.png`. Lúc build sau này, spec yêu cầu ảnh
đã có và đóng gói ảnh cùng metadata phiên bản. Product chỉ đọc ảnh được đóng gói,
không lấy file `qr.png` ở thư mục tùy ý bên cạnh EXE.

Giữ toàn bộ ảnh và viền trắng, co theo tỷ lệ màn hình, không crop/vẽ lại QR.
**Đã có ảnh gốc `qr.png`, copy nguyên byte vào assets và kiểm chứng screenshot hiển thị.**
Chưa kiểm chứng quét bằng Zalo thủ công. Raster tổng hợp trong tests chỉ kiểm tra
bố cục/giữ ảnh, không phải QR thật và không được đóng gói vào ứng dụng.

## Chạy thử

Chạy `./run.ps1` ở thư mục gốc; bản đang chạy cần đóng/mở lại để nhận source mới.
Hoặc mở `dist/VideoAIStudio/Video.O.T.exe` đã build. Kiểm tra màn hình chính → Hỗ trợ và màn hình
bản quyền → Đăng ký sử dụng, cả VI/EN; có thể quét QR gốc đã được bổ sung.

Kiểm chứng tự động nằm trong `code/tests/test_support_ui.py` và
`code/tests/test_licensing.py`: hai điểm mở cửa sổ, chưa Key/offline,
không request/license write, giữ tỷ lệ/toàn ảnh, đổi ngôn ngữ tại chỗ,
ảnh thiếu/hỏng và tách nguồn phiên bản/ảnh local với bản đóng gói.

Đã chạy ruff check/format (91 file) và toàn bộ `pytest code/tests`: **253 đạt**.
Đã xem screenshot source của footer, màn hình nhập Key và cửa sổ liên hệ;
đã có ảnh gốc và kiểm chứng hiển thị, chưa quét QR Zalo thủ công. Mốc bổ sung theme
toàn ứng dụng đạt 257 test và 93 file ruff format, xem `28-fixed-theme.md`.
