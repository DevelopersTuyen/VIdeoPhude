# Hoạt hình nhân vật 2D theo mẫu

Luồng riêng trong **Tạo video từ ý tưởng / sản phẩm → Hoạt hình 2D mẫu · Vịt–Heo–Chó**.
Đây là diễn hoạt SVG theo thời gian, có cử động chân, thân, tay, ngã, chạy, ăn và hiệu ứng lửa.
Không dùng ảnh sinh rồi zoom để thay thế chuyển động nhân vật.

## Sử dụng

1. Chọn chế độ hoạt hình ở đầu trang. Bấm **Tải / cài bộ hoạt hình 2D** lần đầu rồi **Kiểm tra**.
   Bộ dựng LumReels/Node/FFmpeg được cài riêng và kiểm chứng bằng một cảnh thử.
2. Dán ý tưởng/kịch bản; với lời thoại đã viết sẵn, nhập cả hành động, mốc thời gian và lời từng cảnh.
   Cài/chọn model Ollama local ở Cài đặt AI; chọn giọng tại **Giọng đọc / nhạc**.
3. **AI tạo cảnh, động tác và dựng bản xem trước** tạo kịch bản và dữ liệu diễn xuất rồi dựng preview.
   Không tự duyệt, không tự đăng. Có thể chỉ viết kịch bản, sửa rồi hoàn thiện động tác riêng.
   Với kịch bản đã có `0–5s`, hành động và `Lời thoại:`/tên nhân vật, ứng dụng đọc trực tiếp các cảnh
   liên tục để giữ lời và thời lượng, không bắt model viết lại. Ý tưởng tự do dùng một lượt AI cho
   kịch bản và động tác; chỉ gọi lại riêng những cảnh thiếu hoặc được yêu cầu chọn lại.
4. Trong bảng cảnh, sửa lời/thời lượng. Chọn dòng → **Chỉnh động tác cảnh chọn** để đổi động tác
   của Vịt, Heo, Chó; hoặc yêu cầu AI chọn lại riêng cảnh đó. Nhân vật không chọn vẫn đứng trong cảnh.
5. Xem preview, duyệt kịch bản và duyệt thành phẩm để đưa vào Lịch sử/editor/bộ nội dung đăng.
   Đánh dấu duyệt không làm dựng lại video nếu nội dung không đổi.

Các cảnh và WAV hoàn thành được giữ để chạy tiếp. Dự án lưu trong cache riêng; thay đổi kịch bản,
động tác hay giọng làm mất hiệu lực preview cũ. Không ghi đè revision đã duyệt.

## Phạm vi

- Cố định ba nhân vật Vịt Đỏ Đen, Heo Đen, Chó Vàng và sân vườn/bàn picnic. Mẫu dọc 9:16,
  kích thước 480/720/1080. Chưa có tự tạo nhân vật, cảnh nền hay hành động tùy ý.
- Thư viện: Vịt chỉ tay/ngã/vung tay/chạy; Heo rón rén/ăn/đắc ý/phun lửa;
  Chó ngủ/thức/đi tới/đưa tương ớt/nướng thịt. Cả ba có tư thế đứng yên.
- Nhạc, giọng và phụ đề dùng pipeline hiện có. Hiện một giọng cho toàn bộ lời thoại;
  cử động miệng minh họa, chưa khớp khẩu hình hoặc tự phân vai giọng.
- AI chọn enum dữ liệu đã kiểm tra; không chạy HTML/JS do model tạo ra. Rig HTML là asset tin cậy
  của ứng dụng. Nội dung người dùng được escape khi đặt vào SVG/JSON.
  Thư viện từ khóa Việt/Anh giữ các động tác được mô tả rõ trong cảnh, tránh model chọn sai tư thế
  đứng yên. Đây là quy tắc cho bộ nhân vật mẫu, không phải hiểu ngôn ngữ/hành động tổng quát.
  Những động tác người dùng sửa tay được giữ nguyên.
- Bộ cài cần Internet lần đầu. Sau khi cài đủ runtime/model/giọng offline có thể dựng offline.
  Giọng online vẫn cần cấu hình, đồng ý gửi nội dung và kết nối theo chính sách hiện có.
- Đây là nhánh hoạt hình 2D theo mẫu. 3D và sinh video tự do từ kịch bản chưa hoàn thành.

Luồng **Video từ ảnh** vẫn tách riêng, giữ ảnh có sẵn, AI tạo ảnh local và các mẫu bố cục trước đó.
Kết quả nghiệm thu kỹ thuật và giới hạn chất lượng ghi tại `13-validation.md`.
