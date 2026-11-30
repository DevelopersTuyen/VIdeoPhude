# Mất mạng và chức năng offline — 0.3.2

Trạng thái kết nối là **chấm màu cạnh chữ Video.O.T** ở thanh tiêu đề (`ui/network_status.py`),
cập nhật tại chỗ bằng VI/EN:

| Chấm | Ý nghĩa | Chữ hiển thị |
| --- | --- | --- |
| Xanh | Có Internet, bản quyền đã xác thực online | Không có chữ (rê chuột xem chú thích) |
| Vàng | Đang kiểm tra kết nối | Không có chữ |
| Vàng | Có mạng nhưng chưa xác thực bản quyền online | "Chưa xác thực bản quyền online…" |
| Đỏ | Mất Internet | "Không có kết nối Internet. Vui lòng kiểm tra lại kết nối Internet." |

Đã bỏ nút **Kiểm tra kết nối**: ứng dụng tự kiểm tra mỗi 15 giây và ngay khi Windows báo đổi mạng;
bấm vào chấm/chữ để kiểm tra lại ngay. Không cần khởi động lại ứng dụng khi mạng trở lại.
Hộp Bản quyền dùng cùng chấm cạnh tiêu đề (chỉ xét kết nối); Cài đặt AI và hộp Nền tảng chỉ hiện
chấm + chữ khi không online. Khi đang kiểm tra hoặc mất Internet, các chức năng cần Internet bị khóa.

| Chức năng | Khi offline |
| --- | --- |
| Nhập/nhận diện/tải link video | Khóa; dùng Chọn tệp để mở video trên máy |
| Tải model Ollama, Whisper | Khóa |
| Giọng Edge online, nghe thử và xuất có giọng Edge | Khóa; có thể chọn giọng Windows đã cài hoặc tắt giọng đọc |
| Link hướng dẫn mở trình duyệt | Khóa |
| Kích hoạt/hủy kích hoạt Key | Khóa; cần Internet |
| Nhận dạng Whisper | Chỉ model có cache đầy đủ, không tự tải thiếu |
| Ollama loopback, kiểm tra/nạp model đã cài | Cho phép; không gọi endpoint ngoài máy |
| Video local, chỉnh phụ đề, xuất SRT/MP4 local, lịch sử | Cho phép theo giấy phép offline còn hạn |

## Theo dõi và bảo vệ thao tác

`ui/connectivity.py` dùng `QNetworkInformation` để nhận thay đổi mạng Windows và captive portal.
Vì trạng thái hệ điều hành chỉ là chỉ báo, ứng dụng kiểm tra HTTPS bằng HEAD tới trang chủ
Microsoft, dự phòng Google, mỗi 15 giây; timeout tối đa 4 giây mỗi địa chỉ, không theo redirect.
Request bất đồng bộ trên Qt, không khóa UI và không gửi URL video, phụ đề, Key hay thông tin thiết bị.
Đây là kiểm tra khả năng ra Internet, không đảm bảo mọi dịch vụ đích đều truy cập được.
Tham chiếu: [Qt QNetworkInformation](https://doc.qt.io/qt-6/qnetworkinformation.html).

`services/connectivity.py` mặc định trạng thái chưa biết và chặn Internet cho tới khi xác định được kết nối.
Quyền dùng tính năng online còn yêu cầu lần xác thực bản quyền online hợp lệ. Downloader, model manager,
ASR, giọng đọc và HTTP translation kiểm tra chính sách ở lớp xử lý, kể cả khi gọi trực tiếp không qua nút UI.
Tác vụ Internet đăng ký cancellation; mất mạng hủy chúng, không hủy suy luận local đang chạy.
Chỉ hostname `localhost` hoặc địa chỉ IP loopback được miễn kiểm tra Internet cho dịch vụ local;
`localhost.example.com` không được coi là loopback. Link video luôn yêu cầu Internet.

Whisper dùng `model.bin`, `config.json` và `tokenizer.json` đã có trong cache trước khi nạp.
Không chỉ dựa vào `local_files_only`: faster-whisper 1.2.1 vẫn có nhánh gọi tokenizer online khi thiếu file.
Thiếu cache khi offline sẽ báo rõ cần tải model khi có mạng, không âm thầm gọi mạng.

## Bản quyền khi nối lại

Mất Internet đánh dấu kết quả xác thực là offline; không tạo mới hoặc kéo dài lease.
Chỉ giấy phép RS256 đã cấp, còn hạn và đúng thiết bị mới cho xử lý local. Hết hạn vẫn bị chặn.
Khi mạng trở lại, UI tiếp tục khóa tính năng online cho tới khi kiểm tra Key thành công.
Khóa/thu hồi/hết hạn được áp dụng qua cơ chế bản quyền hiện có; điều kiện offline không bỏ qua kiểm tra này.
Chính sách mặc định vẫn tối đa 72 giờ và không vượt ngày kết thúc do chủ sở hữu nhập.
Khóa/thu hồi trong thời gian máy mất mạng được nhận ở lần kiểm tra online tiếp theo.

## Kiểm chứng

- 114 test Python, gồm 13 test mạng mới: mặc định đóng, loopback, hủy tác vụ, chặn provider,
  cache tokenizer, UI chính/AI/giọng đọc/bản quyền và nối lại với Key hợp lệ hoặc bị thu hồi.
- Trạng thái mạng Windows `networklistmanager` và HEAD HTTPS thật báo online.
- Whisper base CPU + decoder/VAD thật chạy offline trên file im lặng; nhánh tải tokenizer không được gọi.
  Đây là kiểm tra cache và decoder, không đo chất lượng nhận dạng lời nói.
- Ảnh và báo cáo UI tại `logs/offline-*-0.3.2.json`, `logs/offline-main-vi.png`, `logs/offline-main-en.png`.
- Tình huống mất mạng được mô phỏng bằng chính sách trong tiến trình riêng; không thay đổi firewall/card mạng máy người dùng.
  Chưa xác minh trên máy Windows sạch khác.
- EXE 0.3.2 đã cập nhật tại `dist/VideoAIStudio/Video.O.T.exe` và alias `VideoAIStudio.exe`.
  16 module PYZ khớp source đã kiểm thử. Smoke thực tế đạt decoder, Whisper base cache,
  giọng Windows, FFmpeg, Deno và backend mạng Windows; chưa kích hoạt thì online vẫn khóa.
  Mở EXE bình thường bằng profile QA mới hiện cửa sổ Bản quyền, không vào MainWindow.
  Báo cáo: `logs/offline-packaged-smoke-0.3.2.json`, `logs/native-license-canonical-0.3.2.json`.
  Giữ nguyên cấu hình/dữ liệu portable và MSVC runtime 14.51.36247.0; không đóng gói model hay khóa riêng.

Các chốt này ngăn thao tác sai luồng và request ngoài ý muốn trong ứng dụng; không thay thế
chữ ký bản quyền, xác thực phía server hoặc cơ chế bảo vệ của hệ điều hành.
