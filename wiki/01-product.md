# Sản phẩm và phạm vi

## Mục tiêu

Video AI Studio hỗ trợ người dùng Windows chuyển video có lời thoại sang phụ đề
tiếng Việt, tùy chọn lồng giọng đọc. Giao diện lấy định hướng từ
[`download.svg`](../Ảnh%20giao%20diện/download.svg).

Luồng ưu tiên hiện tại: dán link → tự nhận diện → chọn nhu cầu → tự tải/nhận dạng/dịch/
tạo phụ đề → hoàn thành và chỉnh sửa. Sidebar thể hiện tiến độ 7 bước; chi tiết ở
[URL workflow](12-url-workflow.md). Nhập file local giữ trong backlog cho bước tiếp theo.

Giao diện hỗ trợ tiếng Việt và tiếng Anh, cho đổi ngay và ghi nhớ lựa chọn.
Ngôn ngữ giao diện độc lập với ngôn ngữ nguồn/đích của phụ đề.

## MVP theo từng bước — kế hoạch ban đầu

Thứ tự dưới đây là tham chiếu cũ; triển khai hiện tại ưu tiên URL theo yêu cầu mới.
Trạng thái thực tế được ghi tại `10-status.md` và `08-roadmap.md`.

1. Mở app, chọn file local và kiểm tra môi trường.
2. Xử lý video local thành SRT tiếng Việt và JSON, có tiến độ và lỗi rõ ràng.
3. Xuất MP4 có track phụ đề mềm; xem video bằng Qt Multimedia.
4. Tải video từ URL; sửa phụ đề dạng bảng trước khi làm timeline phức tạp.
5. Giọng đọc Piper tiếng Việt, ghép âm thanh và điều chỉnh âm lượng gốc.

CPU/int8 là cấu hình khởi đầu. GPU là tùy chọn sau khi xác minh môi trường.
Kết quả phải giữ Unicode và đường dẫn Windows có khoảng trắng.

## Giai đoạn sau

- Dịch âm thanh hệ thống bằng WASAPI, ưu tiên chỉ hiển thị phụ đề.
- Fallback dịch online và Edge-TTS, chỉ khi người dùng chủ động cho phép.
- Timeline chỉnh thời gian, hàng đợi, SQLite, resume, cache và đóng gói EXE.
- Tách giọng/nhạc, phân biệt người nói, hard subtitles và nhiều profile xuất.

## Tiêu chí sử dụng được

- Xử lý một video thử có quyền sử dụng từ đầu đến SRT/MP4 thật.
- Người dùng biết bước đang chạy và mở được thư mục kết quả.
- Lỗi thiếu model/công cụ không làm app treo; có hướng xử lý.
- Tắt online fallback thì không có request tới dịch vụ xử lý nội dung bên ngoài.
- Không báo thành công khi artifact thiếu, rỗng hoặc FFmpeg thất bại.
- Không tuyên bố realtime trước khi đo độ trễ và tỉ lệ bỏ block.
