# Video dài → nhiều Shorts — nguồn local 2026-12-15

Mở **Video dài → Shorts** trong các cách tạo video ở trang bắt đầu, hoặc tab Hình ảnh của
kết quả. Chọn video từ danh sách đã hoàn thành hoặc chọn tệp local.

## Quy trình

1. Nếu tệp đúng là đầu ra của tác vụ hoàn thành và còn phụ đề, ứng dụng dùng lại lời và
   timeline sau cắt. Không tự nhận dạng/dịch lại. Nếu thiếu phụ đề, bấm **Nhận dạng lời nói**;
   dùng Whisper/model/CPU-GPU trong cấu hình hiện tại và checkpoint nhận dạng.
2. Chọn số đoạn, độ dài tối thiểu/tối đa rồi bấm **AI chọn đoạn nổi bật**.
   Ollama local đọc transcript theo phần có overlap; kết quả từng phần được lưu để tiếp tục.
   AI chỉ được chọn mã câu có thật, thời gian lấy từ cue, không lấy timestamp do AI bịa.
3. Hoặc bấm **Thêm đoạn thủ công**; cách này không cần Whisper hay Ollama.
   Sửa trực tiếp thời gian bắt đầu/kết thúc và tiêu đề; chọn dòng để sửa caption/hashtag.
   Các đoạn tối đa 180 giây, nằm trong video nguồn; chọn tối đa 20 đề xuất mỗi lần AI,
   dự án giữ tối đa 100 đoạn. Điểm AI là ưu tiên biên tập, không phải xác suất viral.
4. **Khung hình / model nhận dạng** được thu gọn: chọn 9:16, 1:1, 16:9 hoặc giữ tỷ lệ;
   giữ toàn hình/thêm viền hoặc cắt đầy khung với vị trí ngang/dọc do người dùng chọn.
   Cắt khung cố định chưa bám khuôn mặt. Không bật thêm phụ đề nếu chữ đã được gắn vào nguồn.
   Chữ đã gắn cứng không thể xóa bằng sửa cue; muốn thay chữ nên chọn nguồn chưa gắn phụ đề.
5. **Xem thử đoạn chọn** dựng bản 480p local, chưa ghi vào Lịch sử hay lên lịch đăng.
   **Xuất các đoạn đã chọn** tạo MP4 và bộ nội dung đăng riêng cho từng đoạn.
6. Kết quả vào Lịch sử và bộ chọn video hoàn thành hiện có; có thể mở trong editor,
   chỉnh phụ đề hoặc tiếp tục luồng đăng hiện có. Không tự gửi bài lên nền tảng.

## Lưu và tiếp tục

- Nháp, danh sách gần đây, transcript/checkpoint và đề xuất AI ở `cache/shorts-projects/<id>`.
- Mỗi đoạn xuất xong có fingerprint/chứng thực SHA và thư mục `output/short-*` riêng.
  Hủy sau đoạn thứ nhất rồi xuất tiếp sẽ tái sử dụng đoạn đó, không cắt lại toàn bộ danh sách.
  Đoạn đang xuất chưa xong sẽ xuất lại; chưa chia checkpoint bên trong một lần FFmpeg cắt đoạn.
- Đổi thời gian/chữ/khung hình tạo đầu ra mới, giữ video trước. Đổi tệp nguồn yêu cầu chọn lại;
  so sánh đường dẫn/kích thước/mtime để tránh dùng nhầm transcript/đoạn cắt.
- MP4, `short.json`, `post.txt`, `transcript.txt`, caption và bản soạn từng nền tảng được lưu cùng nhau.
  Có lời thì thêm SRT/segments; video cắt tay không lời vẫn dùng được, không tạo manifest phụ đề rỗng lỗi.
- Không ghi đè bản soạn nền tảng đã được sửa. Tên tác vụ dùng tiêu đề và ngày giờ theo luồng tên hiện có.
- Thao tác nặng ở worker; dùng tài nguyên nhận dạng/dịch/xuất cùng cổng điều phối hiện tại,
  hủy/đóng cửa sổ chờ worker. VI/EN đổi tại chỗ.

## Giới hạn

Nguồn nhận tối đa 4 giờ theo validation; chưa đo thời gian/chất lượng trên video hàng chục phút
hoặc 4 giờ thật. Test media dùng clip tự tạo; test model thật dùng mẫu VieNeu/LumReels ngắn.
Model yếu có thể trả ít đoạn hoặc đề xuất chưa hay; người dùng cần duyệt và có thể thêm tay.
Chưa có tự tìm B-roll, tự theo người, auto zoom theo người nói hay dựng một timeline đa nguồn.
