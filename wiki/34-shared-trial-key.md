# Một Key dùng thử chung cho nhiều máy

Ngày 2026-12-02. Chủ sở hữu chọn **không giới hạn số máy, hết hạn theo ngày đã đặt**.
Code.gs API quản trị v4 và app quản lý **1.2.0** đã hoàn thiện/build/kiểm chứng. Server Google đọc thật
vẫn báo API v3; chưa triển khai mã v4 hoặc tạo Key dùng thử trên Google. Sản phẩm Video.O.T 0.5.2 giữ nguyên.

## Thao tác của chủ sở hữu

1. Mở `UngdungQuanLyKey/dist/QuanLyKey/QuanLyKey.exe` (bản quản lý 1.2.0).
2. **Cài đặt kết nối → Sao chép Code.gs mới**, dán thay mã Apps Script đang dùng.
3. **Triển khai → Quản lý các tùy chọn triển khai → bút chì → Phiên bản mới → Triển khai**.
   Sửa deployment Web App hiện có để giữ URL `/exec`, giữ nguyên Script Properties/RSA/ADMIN_SECRET.
   Chỉ lưu mã trong editor không đổi deployment phục vụ khách. `doGet.version = 1` là giao thức
   khách hàng, không phải phiên bản API quản trị; khả năng v4 được báo từ operation list có xác thực.
4. Quay lại app → **Tải lại → Tạo Key → Key dùng thử chung • Không giới hạn số máy**.
5. Đặt tên nhóm khách/campaign, chọn ngày bắt đầu/kết thúc, **Gen Key ngẫu nhiên → Lưu lên Sheets**.
   Gửi cùng một Key cho các khách dùng thử. Ngày ví dụ trong ảnh kiểm chứng không phải hạn đã cấp thật.

Nếu server còn v3, app chặn thao tác lưu Key dùng thử trước khi gửi write, hướng dẫn triển khai lại;
không âm thầm tạo thành Key một máy. Các thao tác Key thường vẫn tương thích API v3.
Khách dùng bản Video.O.T 0.5.2 hiện có, nhập/lưu Key như bình thường, không cần bản EXE riêng cho dùng thử.

## Quy tắc

- Không đặt giới hạn số máy ở cấp bản quyền. Mọi máy dùng cùng ngày hết hạn cột D; cài lại/đổi máy
  không được cộng lại số ngày. Key thử luôn cần đủ ngày C/D, không dùng vĩnh viễn.
- Gia hạn bằng sửa D, Khóa/Thu hồi bằng H. Trạng thái khóa/thu hồi được nhận khi xác thực online;
  token offline còn hiệu lực chỉ đến min(hạn offline, D), không vượt ngày hết hạn chiến dịch.
- Mỗi máy có token RS256 riêng, ràng buộc product, device, nonce và proof; cùng Key không có nghĩa
  dùng chung token. Sai proof không xác thực được máy khác. Hủy kích hoạt chỉ tác động máy đang gọi.
- Key trả phí vẫn một thiết bị. Loại Key đã cấp không đổi qua API quản trị; cần loại khác thì tạo Key mới.
  Nếu chủ sở hữu đổi E thủ công từ shared sang paid, server phải chờ các lease shared đã cấp hết hạn.
- Chín cột A–I giữ nguyên. Loại được ghi ở E: `Dùng thử chung · N ngày`; nhãn nhập tay chính xác
  `Dùng thử chung` hoặc `Shared trial` cũng được nhận. Prefix của Key hoặc flag do client gửi không bật chế độ này.
- G không bị các máy thử ghi đè. App quản lý hiển thị `Không giới hạn máy` tại cột Thiết bị và khóa Reset.
  Tab ẩn `_TrialBindings` giữ ledger từng máy; `_LicenseBindings` giữ Key thường và guard lease chung.
  Không xóa hai tab này. Tất cả cấp/thu hồi lease vẫn đi qua ScriptLock, kiểm tra ngày, trạng thái và trùng Key.

## Bằng chứng

- `node --test license-server/tests/*.test.cjs`: **37 passed**. 12 ca mới gồm 45 máy dùng chung Key,
  fixed/inclusive expiry, khóa/thu hồi/gia hạn, ngày thiếu/chưa bắt đầu, proof/deactivate từng máy,
  không opt-in từ client cho Key paid, trùng Key/sai sản phẩm, chuyển loại thủ công có hold,
  CRUD shared, tương thích admin cũ và bất biến loại Key.
- `python -m pytest code/tests UngdungQuanLyKey/tests`: **351 passed in 106.10s**;
  `logs/shared-trial-full-tests.txt`. Trong đó kiểm tra Code.gs ký token cho hai máy khác nhau,
  client protocol hiện có xác minh chữ ký/ràng buộc thiết bị và chặn đúng hạn kể cả offline.
  Lint/format cả hai ứng dụng đạt, 125 file.
- App quản lý 1.2.0 candidate và canonical: smoke VI/EN, 9 cột, checkbox/required expiry,
  giữ widget khi đổi ngôn ngữ, không request mạng, không license khách. 6 module trong PYZ khớp source,
  Code.gs/logo/bg đi kèm khớp byte. File cấu hình DPAPI source/candidate/canonical giữ nguyên byte.
- `logs/shared-trial-owner-release.json`, `UngdungQuanLyKey/dist/LATEST_OWNER.json`;
  EXE SHA-256 `d90d5be0d44067e4a33f966d6e55133d567ed1986b42d5add05a540453ddc544`.
  Candidate `UngdungQuanLyKey/dist/release-20261202-160645/QuanLyKey`.
  Ảnh editor đã xem `logs/shared-trial-manager-installed-trial.png`; dữ liệu/Key trong ảnh là giả.
- Read-only live API dùng kết nối quản trị cũ: **admin_api_version = 3**. Không tạo/sửa Key thật,
  không đổi endpoint, sheet, RSA hoặc ADMIN_SECRET. Chưa chứng minh hoạt động trên Google sau deployment v4;
  bước này do chủ sở hữu thực hiện trên tài khoản Apps Script đang quản lý.

Mã chính: `license-server/Code.gs`, `UngdungQuanLyKey/key_manager/{client,editor,ui,i18n}.py`.
Không thay giao thức khách hàng hoặc build lại product trong đợt này; không có Key chung hardcode trong EXE.
