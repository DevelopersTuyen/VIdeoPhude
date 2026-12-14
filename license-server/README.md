# License Serverless cho Video.O.T

Google Sheets là nguồn quản lý; Apps Script đọc từng lần xác thực và trả giấy phép offline có chữ ký RSA.
Không chia sẻ công khai bảng tính, không đưa khóa ký riêng vào ứng dụng khách hàng.

## Key dùng thử chung nhiều máy — API quản trị v4

Giữ chín cột A–I. Dùng ứng dụng quản lý 1.2.0 để tạo Key mới, tích **Key dùng thử chung**, chọn đủ ngày
bắt đầu/kết thúc rồi Gen/Lưu. Cột E được ghi `Dùng thử chung · N ngày`; cũng nhận nhãn nhập tay chính xác
`Dùng thử chung` hoặc `Shared trial`. Không dùng nhãn này cho Key trả phí một thiết bị.

Key thử không giới hạn số máy ở cấp chính sách bản quyền; mọi máy dùng cùng mốc C/D. Server ký token
riêng theo thiết bị, nonce và proof; hạn offline = min(khoảng offline được cấu hình, ngày kết thúc Key).
Hết hạn vẫn chặn khi offline, không gia hạn bằng cách cài lại. Khóa/thu hồi có hiệu lực ở lần xác thực online
tiếp theo; offline chưa thể nhận lệnh từ Google. Không cần đổi khóa RSA, product ID hoặc cập nhật Video.O.T 0.5.2.

Tab ẩn `_TrialBindings` được tạo tự động khi dùng Key thử, lưu từng cặp Key/thiết bị dưới ScriptLock.
`_LicenseBindings` vẫn giữ Key một máy và mốc lease để ngăn đổi nhãn thủ công thành Key trả phí
khi còn giấy phép dùng thử offline chưa hết. Không xóa các tab này. Cột G không gán một máy cho Key thử.
Hủy kích hoạt chỉ tác động máy đang yêu cầu; không hủy các máy khác cùng Key.

Client không thể tự bật chế độ dùng thử bằng payload hoặc prefix Key: chế độ chỉ đọc từ cột E của
bảng do chủ sở hữu quản lý. API quản trị v4 thêm `shared_trial` boolean, giữ tương thích thao tác thông thường
của client quản trị cũ; sửa ngày từ app cũ không làm mất loại Key. Loại của Key đã cấp không được đổi qua API.

Sau khi cập nhật Code.gs, phải **sửa deployment Web App hiện có → phiên bản mới → Triển khai**.
Chỉ bấm Lưu hoặc Chạy trong editor không cập nhật mã đang phục vụ URL `/exec`.
Giữ nguyên Script Properties và URL; không tạo lại RSA/ADMIN_SECRET khi cập nhật.
Ứng dụng quản lý mới yêu cầu API v4 trước khi gửi thao tác tạo/lưu Key thử, tránh bị server cũ xử lý thành Key một máy.

Kiểm thử: `node --test license-server/tests/*.test.cjs` (37 ca),
`python -m pytest code/tests UngdungQuanLyKey/tests` (351 ca). Đây là mô phỏng API và chữ ký thật,
không phải đã triển khai code v4 hoặc tạo Key lên Google của chủ sở hữu.

## 1. Chuẩn bị khóa ký trên máy chủ sở hữu

Khóa đã được tạo ở `.private/licensing` trên máy phát triển hiện tại; giữ và sao lưu bộ khóa này.
Với dự án mới chưa có khóa, từ gốc dự án chạy một lần:

```powershell
.venv/Scripts/python.exe -X utf8 code/scripts/license_admin.py --output .private/licensing --key-id vot-2026
```

Thư mục `.private/licensing` không được commit và không đóng gói:

- `signing-private.pem`: khóa bí mật, lưu an toàn và sao lưu; **không gửi khách hàng**.
- `apps-script-properties.json`: các giá trị cần đặt trong Apps Script, chứa khóa bí mật.
- `signing-public.pem`, `public-client.json`: khóa công khai và cấu hình build khách hàng.

Không tạo lại khóa ký khi gia hạn. Đổi khóa ký mà không có kế hoạch tương thích sẽ khiến ứng dụng cũ
không xác minh được giấy phép mới. Script không ghi đè khóa đã tồn tại.

## 2. Gắn Apps Script vào bảng đang có

Mở bảng Key của bạn → **Tiện ích mở rộng / Extensions → Apps Script**:

1. Chép [Code.gs](Code.gs) vào trình soạn thảo.
2. Mở **Project Settings → Show appsscript.json**, thay manifest bằng [appsscript.json](appsscript.json).
3. Trong **Script Properties**, đặt `SIGNING_PRIVATE_KEY`, `SIGNING_KEY_ID` và `OFFLINE_HOURS`
   theo file riêng vừa tạo. Giá trị private key là toàn bộ PEM; hỗ trợ cả xuống dòng thật hoặc ký tự `\n`.
4. Chạy `setupLicenseSheet`, cấp quyền đọc/ghi bảng cho chính tài khoản quản lý. Hàm lấy bảng và tab
   đang chọn, nên không cần chép ID bảng vào mã. Không ghi đè các ô dữ liệu hiện có.
5. Nếu cần, tải lại Sheet để thấy menu **Video.O.T License**.

`setupLicenseSheet` nối sản phẩm `video-o-t` với tab đang chọn trong `PRODUCT_SHEETS`.
Nhiều sản phẩm: mỗi sản phẩm dùng một tab với cùng 9 cột, thêm mapping ID sản phẩm → gid tab trong
Script Property `PRODUCT_SHEETS`; ứng dụng từng sản phẩm có `product_id` tương ứng.
API không cấp quyền nếu Key chỉ có ở tab của sản phẩm khác.

## 3. Nhập dữ liệu khách hàng

Giữ nguyên 9 cột A–I:

| Cột | Ý nghĩa |
| --- | --- |
| A — STT | Bạn quản lý |
| B — Tên Khách Hàng | Tên hiển thị khi kích hoạt |
| C — Ngày kích hoạt / Ngày bắt đầu | **Bạn tự điền**, ngày bắt đầu hiệu lực, không bị API ghi lại khi khách kích hoạt |
| D — Ngày kết thúc | **Bạn tự điền**, ngày kết thúc hiệu lực |
| E — Thời gian | Nhãn gói như `1 tháng`, `1 năm`, hoặc `Vĩnh viễn` |
| F — Key | Key riêng, nên dùng menu **Tạo Key cho dòng đang chọn** |
| G — Thiết bị | Mã thiết bị đã băm, API điền khi kích hoạt |
| H — Tình trạng | **Bạn tự điền**: `Hoạt động`, `Khóa`, `Thu hồi` |
| I — Ghi chú | Bạn quản lý, không gửi về ứng dụng |

Ngày là ô Date của Sheets hoặc text `dd/MM/yyyy` / `yyyy-MM-dd`. Ngày kết thúc chỉ có ngày được tính
đến cuối ngày đó; nếu có giờ cụ thể thì dùng đúng giờ. Ô Date theo timezone của bảng, text ngày dùng UTC+7.

Gói tháng/năm: tự điền C, D và H = `Hoạt động`; E chỉ là nhãn, không tự tính hoặc sửa D.
Gói vĩnh viễn: C hợp lệ, E = `Vĩnh viễn`, D để trống. Nếu vẫn điền D thì ngày D vẫn giới hạn bản quyền.
Sai ngày, thiếu ngày của gói có hạn, trạng thái trống/không nhận biết hoặc Key trùng đều không được cấp quyền.

Gia hạn: sửa D. Khóa/thu hồi: sửa H. **Không cập nhật lại ứng dụng và không deploy lại Apps Script
khi chỉ thay dữ liệu trong Sheet.** Mở khóa: đổi H về `Hoạt động` với C/D còn hiệu lực.

## 4. Triển khai Web App

Trong Apps Script: **Deploy → New deployment → Web app**:

- **Execute as:** tài khoản của bạn (owner).
- **Who has access:** **Anyone** / truy cập ẩn danh.
- Sao chép URL kết thúc bằng **`/exec`**, không dùng `/dev`.

Google có thể yêu cầu bạn cấp quyền cho script do chính bạn sở hữu. Không đưa access token OAuth,
email đăng nhập hoặc khóa ký riêng cho khách hàng. Nếu tài khoản Workspace không cho Web App ẩn danh,
cần điều chỉnh chính sách hoặc dùng tài khoản triển khai cho phép; không mở công khai Sheet để thay thế.

Thay mã Apps Script cần deploy phiên bản mới; chỉ sửa ngày/trạng thái trong Sheet thì không cần.
`doGet` chỉ trả tên dịch vụ, không trả danh sách Key/khách hàng.

## 5. Build bản khách hàng

Điền URL `/exec` vừa triển khai vào trường `endpoint` trong `.private/licensing/public-client.json`.
Sau đó chạy:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Licensed -LicenseConfig .\.private\licensing\public-client.json
```

Build sẽ **thất bại** nếu thiếu URL/key công khai hoặc vô tình đưa trường khóa riêng vào file này.
Cấu hình được biên dịch vào ứng dụng; không đọc cờ bật/tắt bản quyền từ `config.json` của khách hàng.
Khóa ký riêng không nằm trong EXE. Sau build, module policy source được phục hồi.

Từ 0.3.1, **mọi build thông thường đều bắt buộc bản quyền**, kể cả không ghi `-Licensed`.
Build mặc định đọc `.private/licensing/public-client.json`. `-Licensed` chỉ được giữ để tương thích lệnh cũ.
Chạy source cũng nạp policy có bật bản quyền từ file công khai này; EXE chỉ dùng policy đã nhúng.
Thiếu cấu hình phải báo lỗi, không mở màn hình xử lý như một bản bỏ qua Key.

Mỗi lần mở, cửa sổ Bản quyền kiểm tra Key đã lưu trước khi dựng MainWindow. Trong lúc kiểm tra không
cho dùng cache để bấm vào sớm. Online hợp lệ tự mở ứng dụng; hết hạn/khóa/thu hồi hiển thị lý do và chặn.
Nếu mạng lỗi nhưng cache còn hạn thì hiển thị chế độ offline và yêu cầu bấm Mở ứng dụng để tiếp tục.

## 6. Offline, khóa Key và chuyển máy

`OFFLINE_HOURS` mặc định 72, cho phép 1–168 giờ. Giấy phép offline được giới hạn bởi **cả** thời gian
này **và** ngày D; vĩnh viễn vẫn cần xác thực lại định kỳ. Client kiểm tra online khi mở và khoảng 15 phút
một lần khi đang chạy. Không mạng/API lỗi chỉ dùng lại giấy phép có chữ ký còn hạn.

Khóa/thu hồi có hiệu lực ở lần online tiếp theo; thiết bị offline có thể dùng đến hết giấy phép đã cấp.
Không hệ thống chỉ dựa vào kết nối mạng có thể biết ngay một thay đổi trong Sheet khi máy không có mạng.

Mỗi Key chỉ gắn một thiết bị. Hủy kích hoạt hoặc menu **Đặt lại thiết bị** giữ thời hạn chờ đến khi
giấy phép offline máy cũ hết hạn rồi mới cho máy khác kích hoạt; điều này tránh cấp hai lease còn hiệu lực
cho hai thiết bị. Xóa tay cột G cũng không bỏ qua thời hạn chờ. Không xóa tab `_LicenseBindings`.

Trên client, cache/Key/proof được Windows DPAPI bảo vệ theo tài khoản/máy; lease được kiểm tra chữ ký,
sản phẩm, mã thiết bị, hạn offline và ngày kết thúc. Có kiểm tra lùi đồng hồ cơ bản. Mất profile Windows,
cài lại hệ điều hành hoặc mất proof có thể cần chủ sở hữu đặt lại thiết bị.

Đây là bảo vệ ở ứng dụng desktop; người kiểm soát máy hoặc sửa mã chương trình vẫn có thể tìm cách
vượt kiểm tra. Không cam kết DRM bất khả phá, hay chống tuyệt đối việc phục hồi cả đồng hồ lẫn cache cũ.

## 7. Ứng dụng quản lý riêng cho chủ sở hữu

Xem [ungdungquanlykey/README.md](../ungdungquanlykey/README.md).
`Code.gs` mới có API quản trị trong cùng Web App, chỉ mở cho yêu cầu ký HMAC bằng `ADMIN_SECRET` riêng.
Thêm thuộc tính này theo mục Cài đặt kết nối của ứng dụng quản lý; không dùng khóa RSA ký khách hàng làm mã quản trị.
Nếu trước đó đã dán Code.gs, cần thay bằng bản mới rồi **Deploy → Manage deployments → Edit → New version**.
Giữ nguyên deployment để URL `/exec` đang dùng không đổi. Không xóa thuộc tính ký bản quyền cũ.

API quản trị xem/tìm/lọc/phân trang 200 dòng, tạo khách hàng/Key, sửa dữ liệu, đổi trạng thái và reset thiết bị.
Mỗi lần sửa kiểm tra revision của dòng tìm theo Key để tránh ghi đè bản cũ; thay đổi thiết bị không làm
xung đột với cập nhật thông tin khách hàng và luôn được giữ khi lưu. Reset dùng đúng thời hạn chờ lease đã cấp.
Không có API xóa toàn bộ bảng hoặc xuất khóa ký bí mật. Ô nhập bắt đầu bằng công thức bị từ chối.

Các thao tác API đều dùng ScriptLock. Chỉnh tay ngay trên Google Sheets không bị ScriptLock khóa;
revision hạn chế ghi đè từ bản cũ, không phải transaction với thao tác sửa tay diễn ra đúng lúc server ghi.
Nếu nhiều người quản lý đồng thời, tránh sửa cùng một dòng trong lúc app đang lưu.

## Kiểm thử và giới hạn triển khai

```powershell
node --test license-server/tests/server.test.cjs
.venv/Scripts/python.exe -X utf8 -m pytest code/tests/test_licensing.py -q
```

Test JavaScript dùng cùng Code.gs, giả lập dịch vụ Sheets/Lock/Properties và ký RSA thật qua Node.
Python xác minh token do chính mã JS tạo; kiểm tra offline, thu hồi, nonce, thiết bị, DPAPI, chuyển máy
và chặn backend trước khi tải/xuất. Đây **không phải** kiểm thử một Web App Google đã deploy.

Apps Script/Sheets có quota, giới hạn đồng thời và có thể lỗi. Cần thử với deployment và tài khoản thực
trước khi bán, đồng thời sao lưu Sheet, tab binding và khóa ký. Không coi serverless là không có giới hạn.

Tài liệu chính thức: [Web Apps](https://developers.google.com/apps-script/guides/web),
[RSA signing](https://developers.google.com/apps-script/reference/utilities/utilities#computersasha256signaturevalue,-key),
[LockService](https://developers.google.com/apps-script/reference/lock/lock-service),
[quota](https://developers.google.com/apps-script/guides/services/quotas).
