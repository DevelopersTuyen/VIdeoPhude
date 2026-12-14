# Bản quyền Google Sheets / Apps Script

## Key dùng thử chung — server v4, app quản lý 1.2.0

Chủ sở hữu có thể cấp một Key cho nhiều máy dùng thử, cùng hạn C/D, không cần đổi EXE khách 0.5.2.
E có nhãn `Dùng thử chung · N ngày`, tab `_TrialBindings` lưu proof/lease riêng theo máy; G không gán một máy.
Key thường vẫn một thiết bị; các quy tắc chuyển máy bên dưới áp dụng cho loại này. JWT shared vẫn bị ràng buộc
thiết bị/sản phẩm và hạn offline không vượt D. Không có cờ phía client để tự nâng Key thường thành shared.
351 Python + 37 API đạt; owner EXE 1.2.0 đã cập nhật, live Google vẫn v3, cần triển khai Code.gs mới.
Chưa cấp Key thử thật trên Google; hướng dẫn và giới hạn ở [34-shared-trial-key.md](34-shared-trial-key.md).

Từ 0.3.1, source/build sản phẩm đều bắt buộc Key và kiểm tra trước MainWindow.
Đã có URL `/exec` và đọc API quản trị Google thật. Người dùng đã cung cấp ảnh client kích hoạt thật thành công;
QA tự động dùng Key giả và không tự gắn/thay đổi Key khách thật.
0.3.2 thêm khóa tính năng Internet khi mất mạng và xác thực trước khi mở lại khi nối mạng,
xem [21-offline-network.md](21-offline-network.md).
Hướng dẫn thao tác đầy đủ: [license-server/README.md](../license-server/README.md).

## Lưu và xem Key — 0.3.3

Nhập Key một lần → **Lưu Key** → **Kiểm tra / cập nhật hạn** (nút Kiểm tra kết nối đã bỏ;
chấm trạng thái mạng cạnh tiêu đề, bấm vào chấm để kiểm tra lại mạng và xác thực Key đã lưu).
Key được lưu DPAPI trên tài khoản Windows, mở lại tự nạp và tự kiểm tra trước khi vào ứng dụng.
Ô Key mặc định ẩn, bật **Hiện Key** để xem/sao chép. Xác thực xong không xóa ô Key.
Key đã lưu chỉ đọc; thay bằng **Xóa Key → nhập mới → Lưu Key → Kiểm tra / cập nhật hạn**.

Lưu/xóa thực hiện trong worker và không cần Internet. Lưu chưa cấp quyền; lần kiểm tra đầu
gọi activate, các lần sau validate. Key cũ của phiên bản trước giữ nguyên, không cần nhập lại.
Xóa chỉ gỡ Key và token khỏi ứng dụng trên máy, khóa xử lý ngay; không sửa Google Sheets/binding.
Proof thiết bị vẫn được giữ mã hóa để nhập lại Key cũ trên máy không mất chứng thực đã gắn ở server.
Để chuyển sang máy khác dùng **Hủy kích hoạt thiết bị**, vẫn phải chờ lease đã cấp hết hạn.
Lỗi ghi đĩa giữ nguyên trạng thái trước thao tác; lưu/xóa không chạy đồng thời với xác thực.

123 test Python đạt; ảnh và báo cáo VI/EN tại `logs/saved-key-vi-0.3.3.png`,
`logs/saved-key-en-0.3.3.png`, `logs/saved-key-ui-0.3.3.json`. QA chỉ dùng Key giả/store tạm.
Đã build/cập nhật EXE 0.3.3; giữ Key và cache bản quyền đã có, không yêu cầu nhập lại.

## Dữ liệu do chủ sở hữu quản lý

Giữ nguyên chín cột trong bảng hiện có. C là ngày bắt đầu, D là ngày kết thúc, E là nhãn gói,
H là trạng thái; các giá trị này do chủ sở hữu nhập. API không tự tính ngày theo nhãn gói và không sửa
C/D/E/H. Với Key thường, kích hoạt lần đầu chỉ điền mã thiết bị đã băm vào G. Key thử chung giữ G,
ghi ledger riêng từng máy. Ghi chú không được gửi về ứng dụng.

Gói có hạn phải có cả C/D hợp lệ; gói `Vĩnh viễn` cho phép để trống D. H dùng `Hoạt động`, `Khóa`,
`Thu hồi`. Key trùng, trạng thái không rõ, thiếu ngày hoặc ngày sai đều bị từ chối.
Gia hạn bằng sửa D; mở khóa bằng sửa H về `Hoạt động` với ngày còn hiệu lực.

## Luồng xác thực

Client gửi Key, product ID, mã thiết bị SHA256, proof riêng của thiết bị và nonce ngẫu nhiên qua HTTPS.
Apps Script dùng ScriptLock để đọc Key và gắn thiết bị; trả token RS256 chứa sản phẩm, thiết bị,
nonce, ngày hiệu lực và hạn offline. Client xác minh bằng khóa công khai được đóng gói trong ứng dụng.
Khóa ký riêng chỉ có ở chủ sở hữu/Script Properties, không nằm trong EXE hoặc config khách hàng.

Tab ẩn `_LicenseBindings` giữ hash Key/proof, thiết bị và hạn lease đã cấp. Không xóa tab này.
Mỗi sản phẩm dùng tab dữ liệu riêng, khai báo trong `PRODUCT_SHEETS`; Key của sản phẩm khác không cấp quyền.

## Offline và chuyển máy

Mặc định 72 giờ kể từ lần xác thực thành công; luôn bị giới hạn bởi D, kể cả đang mất mạng.
Hạn thuê bao tháng/năm/vĩnh viễn khác với khoảng được phép mất mạng. Vĩnh viễn vẫn phải kiểm tra định kỳ.
Khi online, app kiểm tra lúc mở và khoảng 15 phút một lần; nhận từ chối có chữ ký thì khóa ngay,
không dùng cache cũ để vượt thu hồi. Lỗi mạng chỉ cho dùng token còn hạn.

Hủy kích hoạt/đặt lại G giữ thời gian chờ đến khi lease máy cũ hết hạn. Chỉ sau đó máy mới mới được
kích hoạt; xóa tay G không bỏ qua chờ. Máy offline không thể nhận ngay lệnh thu hồi trên Sheets.

Windows DPAPI bảo vệ Key/proof/token trong profile người dùng. Kiểm tra chữ ký ràng buộc thiết bị và
sản phẩm; thời gian máy chủ + monotonic clock và mốc đã lưu hạn chế lùi đồng hồ. Đây là bảo vệ desktop,
không cam kết chống người sửa mã hoặc phục hồi toàn bộ cache và đồng hồ.

## Build và bàn giao

`code/scripts/license_admin.py` tạo khóa RSA 3072-bit vào `.private/licensing`, không ghi đè khóa cũ.
Thư mục này không commit/đóng gói; phải sao lưu riêng và không gửi khách hàng.

Từ 0.3.1, `build.ps1` luôn tạo bản bắt buộc Key, mặc định dùng `.private/licensing/public-client.json`.
`-Licensed` vẫn được nhận để tương thích lệnh cũ; có thể đổi file bằng `-LicenseConfig` với URL `/exec` thật.
Script từ chối thiếu endpoint/khóa công khai hoặc có trường bí mật; policy được đưa vào PYZ,
không có cờ bật/tắt trong config.json. Sau build phục hồi module policy source để kiểm thử nội bộ;
chạy ứng dụng source bình thường vẫn dùng public-client.json với enabled bắt buộc.

## Kiểm tra ngay khi mở

Chỉ dựng MainWindow sau khi qua cửa sổ kiểm tra. Key đã lưu luôn được kiểm tra online trong worker,
nút vào ứng dụng bị khóa cả khi request còn đang xếp hàng. Online hợp lệ tự chuyển vào MainWindow;
chưa kích hoạt/hết hạn/khóa/thu hồi/chưa đến ngày/sai thiết bị hiển thị rõ và chặn.
Phân biệt hết hạn bản quyền với hết khoảng offline; khi hết hạn bản quyền hiển thị ngày hết hạn.
Nếu mạng lỗi và giấy phép offline có chữ ký còn hạn, hiện chế độ offline/hạn và cho người dùng xác nhận tiếp tục.
Hủy cửa sổ kiểm tra không mở ứng dụng và không chạy request bị xếp hàng sau khi đóng.

## Kiểm chứng

- 9 test JavaScript chạy Code.gs thật trong môi trường mô phỏng Google: ngày nhập tay, gia hạn,
  khóa/thu hồi, trùng Key, ngày cuối, một thiết bị và chờ chuyển máy.
- 23 test Python: xác minh chữ ký do JS tạo, chống token sai, nonce, offline/clock,
  denial latch, DPAPI thật trên Windows, redirect không gửi lại credentials, hủy request,
  cấu hình build công khai, chặn pipeline, kích hoạt UI chạy nền và khóa thao tác khi hết hạn.
  Có kiểm tra khởi động bắt buộc policy, chặn vào trước lượt online, từ chối các trạng thái lỗi,
  tự vào khi Key hợp lệ, offline có xác nhận và đóng trước lượt kiểm tra không phát request ngầm.
- Chưa xác minh quyền Google, deployment/quotas hoặc truy cập Sheet thực. Các phần này cần `/exec`.

0.3.1: toàn bộ 96 test Python + 22 test JavaScript đạt. Bản EXE chính và alias đã cập nhật với
policy bật trong PYZ. Test mở bình thường bằng profile Windows trống chỉ thấy cửa sổ Bản quyền,
MainWindow chưa được mở; đóng gate thoát mã 0. Smoke codec/FFmpeg/Deno/Whisper/Windows speech đạt.
File public policy cục bộ đã có URL từ ứng dụng quản lý; chưa xác minh kích hoạt với Google thực.
