# Ứng dụng quản lý Key của chủ sở hữu

Thư mục: `UngdungQuanLyKey`. Sản phẩm quản lý riêng phiên bản 1.2.0, dùng PySide6/httpx đã có;
không thêm web frontend, cơ sở dữ liệu hay máy chủ thường trực. Không bắt license, không chạy model.

Hướng dẫn thao tác/kết nối: [README ứng dụng](../ungdungquanlykey/README.md).
Nguồn dữ liệu là cùng Sheet của API bản quyền, tab chọn bằng `PRODUCT_SHEETS` trên Apps Script.
Link Sheet do người dùng cung cấp được lưu trong private settings, không hardcode vào mã nguồn.

## Phạm vi

- 1.2.0: checkbox Key dùng thử chung, không giới hạn máy, bắt buộc hạn chung; giữ nguyên loại Key đã cấp.
  Table hiển thị Không giới hạn máy và tắt Reset cho shared; VI/EN đổi tại chỗ. Preflight v4 trước khi ghi Key thử;
  API v3 vẫn dùng được cho Key thường. EXE chính đã cập nhật, config DPAPI giữ nguyên byte.
  351 Python + 37 API; native smoke candidate/canonical 0 request, Code.gs/bg/logo khớp source.
  Google thực còn v3, cần cập nhật deployment; chưa tạo/sửa Key thử thật. Xem `34-shared-trial-key.md`.
- 1.1.2: ảnh nền từ `bg.png` giống Video.O.T, dùng painter cover/cached scale chung;
  bảng bán trong suốt, hộp thoại/lịch/popup nền tối đặc. Nguồn chạy đọc bg.png ở workspace,
  EXE đóng gói tại `_internal/assets/bg.png`, thiếu ảnh thì vẫn dùng nền tối.
  23 test liên quan đạt, ảnh VI/EN/resize/editor kiểm tra bằng dữ liệu giả và smoke EXE đạt 0 request.
  EXE chính đã cập nhật; file `.private/settings.bin` giữ nguyên byte, không thay ADMIN_SECRET hoặc kết nối Google.
  Báo cáo `logs/key-background-source-1.1.2.json`, `logs/key-manager-packaged-smoke-1.1.2.json`;
  ảnh `logs/key-background-packaged-1.1.2.png`. Không thay đổi chức năng API/Gen/Lưu ở lần thêm nền này.
- 1.1.1: Gen Key cục bộ bằng `secrets.token_hex(32)` hiện ngay, đối chiếu toàn bộ list có phân trang,
  sinh lại nếu trùng. Khi mạng lỗi giữ Key đã sinh; server vẫn kiểm tra trùng trong lock khi Lưu.
  Không phụ thuộc operation generate_key trên deployment cũ (đã tái hiện lỗi invalid ở Google thật).
- Tên không kiểm tra ký tự/độ dài trên form; chỉ kiểm tra trùng tên khi create/save/assign dưới ScriptLock.
  So sánh NFC + lowercase + trim/collapse khoảng trắng, phân biệt dấu. Tên trông như công thức lưu bằng RichText.
  Không đụng các hàng trùng từ nguồn khác khi chỉ đổi trạng thái. Trạng thái/ngày báo lỗi riêng.
- API list có admin_api_version=3; client kiểm tra trước các thao tác Lưu để báo cần cập nhật server,
  không báo nhầm lỗi tên khi deployment cũ chưa có assign_key. Gen đọc list vẫn dùng được với server cũ.
- Xem bảng A–I, tìm kiếm không phân biệt dấu, lọc trạng thái và phân trang 200 dòng.
- Gen Key ngẫu nhiên 64 hex, kiểm tra cột F toàn tab, sinh lại khi trùng; không ghi Sheets cho tới khi Lưu.
  Lúc Lưu kiểm tra trùng lại trong ScriptLock. Dòng thiếu Key được cấp ngay trên dòng cũ với row + revision,
  từ chối khi dòng đã thay đổi/di chuyển/có thiết bị hoặc đã nhận Key; không xoay Key đã cấp.
- Lịch chọn ngày bắt đầu/kết thúc, tự tính thời gian bao gồm cả hai ngày; lựa chọn vĩnh viễn bỏ ngày kết thúc.
  Ngày lỗi/ngoài 1970–2200 yêu cầu chọn lại; không âm thầm đổi dữ liệu Sheet cũ trước khi bấm Lưu.
- Sửa tên/ngày/gói/trạng thái/ghi chú; Key đã có và thiết bị đang gắn được giữ nguyên.
- Khóa/mở/thu hồi qua cột H, có xác nhận. Có thể khóa dòng đang thiếu ngày mà không sửa các ô khác.
- Reset thiết bị dùng cùng ledger và thời gian chờ lease; không bỏ qua nguyên tắc một Key một thiết bị.
- VI/EN cập nhật tại chỗ; tác vụ mạng trong QThread, có hủy lúc đóng; lỗi giữ dữ liệu đang xem.

## Kết nối và dữ liệu riêng

Thêm ADMIN_SECRET ngẫu nhiên 64 hex vào Script Properties. Code.gs mới phân luồng `action=admin`
với payload JSON và chữ ký HMAC-SHA256; không gửi nguyên secret hoặc private RSA qua request.
Request ràng buộc product ID, nonce, timestamp; nonce dùng một lần, sai quá 5 phút bị từ chối.
Response có HMAC và nonce/operation tương ứng. Redirect chỉ cho HTTPS tới các host Apps Script;
không chuyển tiếp body quản trị sang URL redirect.

Settings ở `.private/settings.bin` được Windows DPAPI mã hóa cho tài khoản/máy hiện tại.
App không đọc khóa RSA ký khách hàng. Bộ build chỉ kèm mã API công khai; sao chép settings cục bộ
riêng cho chính chủ sở hữu, không gửi bản quản lý đã cấu hình cho khách hàng.

Mỗi record có revision của dữ liệu A–I trừ G. Lưu tìm dòng theo Key, kiểm tra revision, rồi giữ G hiện tại.
Trùng Key/không còn dòng hoặc có thay đổi từ lần xem trước đều bị từ chối. Chèn/sắp xếp dòng không
làm app ghi theo vị trí cũ. ScriptLock dùng chung với kích hoạt; sửa tay Sheets không tham gia lock này.

## Giới hạn kiểm chứng

1.1.1: 101 test Python + 25 test JavaScript đạt cho hai ứng dụng, gồm 17 test quản lý/16 test API quản trị.
Đã thử Google thật: list 2 dòng, generate_key bản legacy bị invalid. Nút Gen mới đã thử với profile source
đang kết nối, Key hiện ngay và đối chiếu thành công dù tên tự do/trạng thái trống. Không ghi/sửa khách thật.
Đã sửa URL profile EXE bị cũ, cập nhật EXE 1.1.1 và kiểm tra metadata/PYZ/mã API đi kèm/smoke.
Server thực cần deploy API v3 để chống trùng tên và Lưu; chưa kiểm thử Google ghi dữ liệu bằng bản mới.

1.1.0: 12 test quản lý và 22 test JavaScript đạt, có ép trùng Key để kiểm tra sinh lại,
trùng khi Lưu, cấp Key dòng trống, xung đột/mất vị trí, ngày nhuận, vĩnh viễn, năm sai và lịch mở tháng hiện tại.
Chạy toàn bộ đạt 86 test Python; EXE 1.1.0 chính đã cập nhật, smoke từ thư mục tạm đạt và giữ nguyên cấu hình.
Đã xác minh editor mới và Code.gs hiện tại nằm trong bundle; chưa triển khai thao tác mới trên Google.
API bổ sung `generate_key`, `assign_key`, cờ `auto_duration` cho create/save; client cũ vẫn dùng được thao tác cũ.
Ngày và thời gian chỉ thay đổi khi chủ sở hữu Lưu; API cấp phép khách vẫn không tự sửa các cột này.

Đã kiểm thử client Python với Code.gs thật qua Node giả lập Google, auth/replay/revision,
chuyển thiết bị, redirect/hủy, DPAPI Windows và UI chạy nền. Đây không phải kiểm thử Google thực.
9 test ứng dụng quản lý đạt, 8 test API quản trị đạt; chạy hồi quy chung với Video.O.T đạt
83 test Python và 17 test JavaScript. Lint/format kiểm tra cả `code` và `ungdungquanlykey`.
Bản EXE ở `ungdungquanlykey/dist/QuanLyKey/QuanLyKey.exe`; smoke từ thư mục tạm đạt VI/EN,
9 cột và icon, không gọi mạng hoặc yêu cầu license. Kiểm tra archive xác nhận module UI mới nhất,
Code.gs đi kèm đúng nguồn và không chứa private RSA/properties của ứng dụng khách.
Mã API mới cần được dán/deploy lại; ADMIN_SECRET và URL `/exec` vẫn do chủ sở hữu cấu hình trên Google.
Không khẳng định đã đọc/sửa bảng thật khi chưa có kết nối này.
