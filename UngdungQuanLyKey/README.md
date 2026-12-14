# Quản lý Key — ứng dụng riêng cho chủ sở hữu

Phiên bản **1.2.0**: thêm Key dùng thử chung không giới hạn số máy, hết hạn theo ngày do bạn chọn.
Key trả phí vẫn chỉ một máy. Giữ nền ảnh, lịch chọn ngày, Gen Key và cấu hình kết nối cũ.

## Tạo một Key thử cho cả nhóm khách

1. Mở **Cài đặt kết nối → Sao chép Code.gs mới**. Dán thay mã trong Apps Script của bảng đang dùng.
2. Trong Apps Script chọn **Triển khai → Quản lý các tùy chọn triển khai → bút chì → Phiên bản mới → Triển khai**
   trên Web App hiện có để giữ URL `/exec`. Giữ nguyên Script Properties, khóa ký, ADMIN_SECRET và quyền truy cập.
3. Quay lại app, bấm **Tải lại**. Server cần `admin_api_version = 4`; app chặn Lưu Key thử nếu server còn cũ.
4. **Tạo Key** → tích **Key dùng thử chung • Không giới hạn số máy**.
5. Tên có thể đặt cho cả nhóm, ví dụ `Dùng thử khách tháng 12`. Chọn ngày bắt đầu và ngày kết thúc,
   bấm **Gen Key ngẫu nhiên → Lưu lên Sheets**. Gửi cùng Key đó cho nhóm khách dùng thử.

Tất cả máy dùng cùng ngày hết hạn, không tính lại thời gian khi cài lại hoặc đổi máy. Key thử không có
tùy chọn vĩnh viễn. Có thể gia hạn ngày kết thúc, Khóa hoặc Thu hồi toàn bộ Key như bình thường;
giấy phép offline đã cấp còn hiệu lực tới hạn của nó, luôn không vượt ngày hết hạn của Key.
Khách dùng Video.O.T 0.5.2 hiện có, không phải cài bản riêng cho dùng thử.

Bảng A–I giữ nguyên; cột E có dạng `Dùng thử chung · 7 ngày`, G không bị thay bằng mã của một khách.
App hiển thị `Không giới hạn máy` ở cột Thiết bị. Tab ẩn `_TrialBindings` giữ chứng thực từng máy;
không xóa tab này hoặc `_LicenseBindings`. Không cần bấm Đặt lại thiết bị với Key thử chung.
Key đã cấp giữ nguyên loại; tạo Key mới nếu muốn đổi giữa một máy và dùng thử chung.

Kiểm chứng: 351 test Python (cả sản phẩm và quản lý) + 37 test API mô phỏng; có thử cùng một Key trên
45 thiết bị và kiểm tra token bằng client hiện tại. Không tự tạo/sửa Key khách trên Google khi kiểm thử.
Lần kiểm tra read-only gần nhất: máy chủ thực đang API v3, **cần cập nhật Code.gs và triển0000 khai phiên bản mới**.

Ứng dụng Windows xem và sửa bảng Google Sheets đang dùng cho Video.O.T.
Chạy trên máy của bạn, không yêu cầu Key của ứng dụng khách, không cần cài model AI.
Giao diện Tiếng Việt / English, tìm kiếm và lọc, mỗi trang 200 khách hàng.

## Mở ứng dụng

Bản EXE sau khi build: `dist/QuanLyKey/QuanLyKey.exe`. Giữ thư mục `_internal` bên cạnh EXE.
Chạy source: bấm chuột phải `run.ps1` → Run with PowerShell, hoặc:

```powershell
powershell -ExecutionPolicy Bypass -File .\ungdungquanlykey\run.ps1
```

Kết nối trên máy phát triển đã điền link Sheet và URL Web App đang tải được dữ liệu.
Mã quản trị đã tạo riêng và lưu cục bộ. Không dùng khóa `signing-private.pem` làm mã quản trị.

## Kết nối lần đầu

1. Trong ứng dụng mở **Cài đặt kết nối**. Link Sheet đã có; điền URL Web App đuôi `/exec`.
2. Bấm **Sao chép Code.gs mới**. Trong Apps Script gắn với Sheet, thay toàn bộ Code.gs bằng mã vừa sao chép.
   Mã mới chứa cả API bản quyền khách hàng và API quản trị. Không giữ thêm bản sao hàm `doPost` cũ.
3. Bấm **Sao chép mã quản trị**. Apps Script → Project Settings → Script Properties:
   thêm **`ADMIN_SECRET`**, giá trị là mã vừa sao chép. Giữ nguyên các thuộc tính ký bản quyền đã có.
   Nếu chạy source, có thể đọc mã này ở `.private/admin-properties.json` trong thư mục ứng dụng quản lý.
4. Nếu chưa làm trước đó, chọn đúng tab khách hàng, chạy **setupLicenseSheet**, cấp quyền.
5. Apps Script → **Deploy → Manage deployments → Edit → New version → Deploy**.
   Với deployment đầu tiên chọn **New deployment → Web app**. Đặt **Execute as: Me**, **Who has access: Anyone**.
   Sheet vẫn để riêng tư. Sao chép URL `/exec` vào ứng dụng, mã sản phẩm mặc định `video-o-t`.
6. **Lưu kết nối → Tải lại**. Chỉ khi kết nối thành công mới hiện dữ liệu thật từ bảng.

Link Google Sheets dùng để mở bảng trong trình duyệt. API thao tác tab theo `PRODUCT_SHEETS` đã cấu hình
trên Apps Script; nhập một link Sheet khác không tự đổi bảng mà server đang quản lý.

## Quản lý khách hàng

- **Tạo Key**: bấm **Gen Key ngẫu nhiên**, Key hiện ngay trên máy, độc lập với tên/ngày/trạng thái.
  App đối chiếu Key qua tất cả các trang API danh sách, không phụ thuộc thao tác Gen mới trên Apps Script.
  Nếu trùng sẽ sinh lại; nếu lỗi mạng, Key vẫn giữ trong ô và có thông báo chưa đối chiếu được.
  Key chưa được ghi vào bảng ở bước này; khi Lưu server kiểm tra trùng lần nữa.
- **Tên khách hàng** nhập tự do, gồm cả tiếng Việt, emoji, số và ký tự đặc biệt. Khi Lưu chỉ kiểm tra
  tên không trùng dòng khác trong cùng tab sản phẩm; bỏ qua hoa/thường và khoảng trắng thừa, giữ phân biệt dấu.
  Sửa cùng một khách hàng không bị coi là tự trùng tên; chữ bắt đầu bằng `=` cũng được lưu dưới dạng văn bản.
- Chọn ngày bắt đầu/kết thúc bằng lịch. **Thời gian / gói** tự tính số ngày, gồm cả hai ngày đầu/cuối:
  ví dụ 01/12–31/12 là 31 ngày. Chọn **Vĩnh viễn / Không hết hạn** nếu không giới hạn ngày kết thúc.
  Phạm vi ngày 1970–2200; dòng cũ có năm ngoài phạm vi phải chọn lại hoặc đổi sang vĩnh viễn.
  Bấm **Lưu lên Sheets** mới ghi Key và các trường dữ liệu. Khi lưu máy chủ kiểm tra trùng lần nữa trong lock.
- Chọn dòng → **Sửa / gia hạn** hoặc bấm đúp: sửa dữ liệu rồi lưu. Key hiện có được giữ nguyên.
  Cột thời gian được tính lại từ ngày khi lưu bằng ứng dụng; không tự đổi ngày bạn chọn.
- **Khóa / Mở khóa / Thu hồi** đổi cột trạng thái; có xác nhận trước khi gửi thay đổi.
- **Đặt lại thiết bị** dùng ledger của API bản quyền, giữ thời gian chờ đến khi lease offline máy cũ hết hạn.
  Sửa thông tin/gia hạn không xóa hoặc đổi thiết bị đã kích hoạt.
- **Sao chép Key** để bạn tự gửi khách hàng; ứng dụng không tự gửi email/tin nhắn.
- Tìm kiếm gõ rồi Enter; lọc trạng thái và nút Trước/Tiếp để xem các trang khác.

Dòng đã có tên nhưng thiếu Key: mở **Sửa / gia hạn → Gen Key ngẫu nhiên → Lưu lên Sheets**.
Ứng dụng cấp Key ngay trên dòng đó, không tạo thêm khách trùng. Dòng đã có Key không cho đổi Key qua nút Gen.
Nếu dòng bị di chuyển/sửa hoặc được cấp Key trong lúc form mở, server từ chối bản cũ và yêu cầu tải lại.
Key trùng đã có sẵn trên Sheet phải sửa trên Sheets trước khi chỉnh dòng trong ứng dụng.

**Cập nhật từ 1.0.0:** mở **Cài đặt kết nối → Sao chép Code.gs mới**, thay mã trên Apps Script rồi
**Deploy → Manage deployments → Edit → New version → Deploy**. Không đổi ADMIN_SECRET hoặc khóa RSA.
API mới bổ sung Gen Key và cấp Key cho dòng trống; nếu server báo chưa hỗ trợ thao tác thì cần deploy lại.

**Cập nhật lên 1.1.1:** cần cập nhật Code.gs và deploy phiên bản mới để Lưu có kiểm tra trùng tên.
API mới trả `admin_api_version: 3` trong danh sách. App nhận biết bản server cũ và hướng dẫn cập nhật,
không gửi thao tác Lưu rồi báo sai rằng tên không hợp lệ. Gen Key vẫn hoạt động với API danh sách cũ.
Ô Tình trạng trống phải chọn Hoạt động/Khóa/Thu hồi trước khi Lưu; không cản Gen Key.

Sửa trực tiếp trên Sheets có thể làm bản đang xem cũ đi. Ứng dụng kiểm tra revision khi lưu; xung đột
yêu cầu tải lại thay vì ghi đè. Sắp xếp/chèn dòng trên Sheets không làm app sửa nhầm khách hàng vì tìm theo Key.
Lỗi mạng lúc lưu có thể xảy ra sau khi Google đã ghi: tải lại để kiểm tra trước khi thao tác lại.

Khóa/thu hồi có hiệu lực ở lần khách online tiếp theo. Giấy phép offline đã cấp vẫn có thể còn hạn;
ngày kết thúc và khoảng offline là hai giới hạn riêng. Không có dữ liệu giả khi chưa kết nối.

## Dữ liệu riêng và triển khai

`.private/settings.bin` mã hóa bằng Windows DPAPI, gắn với tài khoản/máy. Mã quản trị không nằm trong
mã nguồn/EXE và không được gửi nguyên văn qua API; request và response xác thực HMAC-SHA256, nonce và thời gian.
Không gửi thư mục/bản EXE đã cấu hình cho khách hàng. Chỉ sao lưu private config cho chính bạn.
Ứng dụng này không đọc hoặc đóng gói khóa RSA ký bản quyền khách hàng.

Google APIs có quota; ứng dụng chỉ gọi khi tải dữ liệu hoặc khi bạn thao tác, không polling liên tục.
API được chuẩn bị trong `../license-server/Code.gs`. Đã thử đọc 2 dòng và Gen/đối chiếu Key bằng Google thật;
chưa Lưu hoặc sửa dữ liệu khách trong kiểm thử. Cần deploy Code.gs mới để Lưu có chống trùng tên.

Build lại từ gốc dự án:

```powershell
powershell -ExecutionPolicy Bypass -File .\ungdungquanlykey\build.ps1
```

Build có sẵn bản cũ sẽ tạo thư mục release khác để giữ cấu hình cũ. Khi đã cấu hình kết nối trên EXE,
bản source có settings riêng; nếu cần build lại, chuyển settings qua giao diện hoặc sao chép file DPAPI
trên cùng tài khoản Windows. Không tự ghi đè settings của bản đang dùng.

Tài liệu chính thức: [HMAC Utilities](https://developers.google.com/apps-script/reference/utilities/utilities),
[Content Service / redirect](https://developers.google.com/apps-script/guides/content).
