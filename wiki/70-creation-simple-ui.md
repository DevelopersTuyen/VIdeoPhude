# Tạo video với ba bước ngắn

Nguồn local 2026-12-16. Màn Ý tưởng / sản phẩm được chia lại để nội dung không bị các nút cài đặt che mất.

1. **Mẫu và nhân vật**: chọn loại video, mẫu cảnh, bộ phim nếu cần. Tạo/sửa hồ sơ qua **Hồ sơ nhân vật…**.
   Bấm **Tiếp tục**. Lựa chọn bộ phim được gắn vào tập; hồ sơ tập cũ không tự đổi theo bản mới trong thư viện.
2. **Nội dung**: nhập tên, ý tưởng/kịch bản; chọn thời lượng, ngôn ngữ, giọng/nhạc nếu cần.
   Bấm **Tạo video** để chuẩn bị kịch bản/cảnh/ảnh/giọng và dựng bản xem trước, áp dụng cả ảnh và hoạt hình.
3. **Xem và chỉnh**: bấm **Xem video**, sửa lời/thời lượng trong bảng nếu cần.
   Nút chính đổi thành **Cập nhật video** khi bản xem trước không còn khớp nội dung.
   Khi đã kiểm tra, bấm **Duyệt và sử dụng**; không cần checkbox duyệt ở luồng thông thường.

Mở lại dự án đang nhập sẽ vào thẳng bước Nội dung; có preview hợp lệ sẽ vào bước Xem và chỉnh.
Sau khi dùng thành phẩm, nút chính chuyển thành **Xem video**.

## Các nút ít dùng

- **Dự án ▾**: dự án mới, mở/lưu JSON, dự án gần đây, tạo tập tiếp theo hoặc cập nhật hồ sơ vào tập đang mở.
- Bước 1 → **Cài đặt công cụ**: cài/kiểm tra bộ dựng, model tạo ảnh; chỉ mở khi thiết lập hoặc xử lý lỗi.
- Bước 1 → **Tùy chỉnh hình ảnh và chất lượng**: bố cục, logo, màu, độ phân giải, hồ sơ kênh.
- Bước 2 → **Thông tin bổ sung / ảnh sản phẩm**: dữ kiện và ảnh có sẵn.
- Bước 3 → **Chỉnh từng cảnh / thao tác thủ công**: thêm/xóa/di chuyển cảnh, ảnh/động tác, viết lại kịch bản,
  tạo lại tài sản và các thao tác duyệt/dựng thủ công cũ.
- Bước 3 → **Nội dung đăng bài**: caption/hashtag để chuyển sang luồng đăng hiện có.

Các phần này mặc định thu gọn. Mỗi bước thông thường hiện tối đa năm nút, với một nút chính tô màu.
Nháp vẫn tự lưu; tác vụ có tiến độ/hủy và đóng chờ worker. Không tự cài model hoặc đăng video.

## Khi lỗi hoặc cần sửa

Nếu đã có cảnh lưu, bước Xem và chỉnh giữ chúng và cho **Dựng / tiếp tục video** mà không viết lại kịch bản.
Nút hướng dẫn mở công cụ hoặc giọng xuất hiện theo nhóm lỗi. Đổi yêu cầu nội dung sẽ viết lại;
cùng yêu cầu thì dùng cảnh/lời đã chỉnh và cache theo luồng nối chức năng ở `69-linked-functions.md`.

Sửa lời, thời lượng, giọng hoặc dữ liệu liên quan làm preview hết khớp; phải cập nhật video rồi mới duyệt.
Duyệt là thao tác người dùng bấm rõ ràng, không tự duyệt khi render xong.
Mở dự án giữ riêng âm thanh của tập và hồ sơ kênh để preview cũ không bị đánh dấu thay đổi ngoài ý muốn.

VI/EN đổi tại chỗ, không dựng lại bảng hoặc xóa nội dung đang nhập. Nền/màu vẫn theo theme ứng dụng.
Đã xem native ở 980×760 và 800×600; ảnh/kiểm thử và giới hạn tại `13-validation.md`.
Chưa build product trong đợt tinh gọn này.
