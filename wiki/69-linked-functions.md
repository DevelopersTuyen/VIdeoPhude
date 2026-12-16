# Nối các chức năng và Shorts tự động

Hướng sản phẩm người dùng chốt ngày 16/12/2026: AI tự làm nhiều hơn, ít thao tác tay, ít thông số
cố định, chức năng nào nối được với nhau thì nối.

## Nguyên tắc nối

Mỗi chức năng khai báo loại nội dung nó nhận trong `MainWindow._build_flow`: `video`, `image`, `link`,
`idea`, cùng số lượng tối thiểu/tối đa. Màn nào có kết quả chỉ hỏi `domain/flow.py` xem việc gì làm được.
Muốn thêm chức năng mới: đăng ký một dòng và thêm khóa `flow.<id>` đủ VI/EN; không sửa các màn khác.

| Chức năng | Nhận | Số lượng |
|---|---|---|
| Dịch / phụ đề / lồng tiếng | link, video | 1 |
| AI cắt thành nhiều Shorts | link, video | 1 |
| AI viết kịch bản và dựng video | ý tưởng, ảnh (trộn được) | 1–20 |
| Ghép ảnh thành video | ảnh | 1–100 |
| Xử lý hàng loạt | link, video (trộn được) | 2–200 |
| Đăng / lên lịch | video | 1–50 |

Nơi dùng: ô nhập ở trang đầu (nút “Dùng để”, phím Enter), kéo thả vào cửa sổ chính, và nút “Làm tiếp”
ở trang kết quả, cửa sổ Shorts và cửa sổ Tác vụ.

## Shorts tự động

- Một nút chạy: lấy nguồn (tệp hoặc link, link chỉ tải một lần) → nhận dạng → AI chọn → xuất.
- AI tự quyết số đoạn (tối đa 20) và độ dài (8–180 giây). Đoạn từ 60 điểm được chọn sẵn;
  đoạn yếu hơn vẫn nằm trong bảng. Không đoạn nào đạt thì chọn 3 đoạn cao nhất.
- Đoạn dài hơn 60 giây được hỏi lại một lần để tách nếu AI đã gộp nhiều chủ đề; không tách được thì giữ nguyên.
- Video ngang giữ đủ hình trên nền mờ; phụ đề bật sẵn, trừ video do ứng dụng xuất đã gắn chữ.
- Đoạn tự thêm hoặc đã sửa không bị AI thay. Phần AI trả lời sai được hỏi lại một lần, rồi chỉ bỏ phần đó
  và báo số phần đã bỏ; model mất kết nối vẫn báo lỗi.
- Bản nháp cũ giữ nguyên số đoạn/độ dài đã nhập (`auto=False`).
- Không tự đăng. Đăng nhiều video vẫn cần chọn nơi đăng và tích đồng ý.

## Các màn khác

- Đăng bài: nhiều video, mỗi video một bài với nội dung riêng, cách nhau số giờ tùy chọn. Video bị từ chối
  ở lại danh sách, không chặn video khác.
- Hàng loạt: một nút “Kiểm tra và chạy”, kiểm tra 4 link cùng lúc (Douyin lần lượt), đổi tùy chọn không phải
  kiểm tra lại, danh sách dở được giữ khi đóng.
- Ý tưởng / sản phẩm: có ảnh riêng thì không cần model tạo ảnh. Bấm lại “Tạo video” với cùng yêu cầu giữ lời
  đã sửa; đổi yêu cầu thì viết lại và cất bản trước vào danh sách gần đây.
- Video từ ảnh: menu “Dự án trước” mở lại các dự án đã cất.

## Chưa làm

AI tự chọn mẫu/giọng/nhạc/độ dài cho màn Ý tưởng; ảnh + nhạc không lời; mỗi video hàng loạt một cách xử lý;
kế hoạch AI để duyệt trước khi chạy; nhớ thói quen theo kênh; tự kiểm tra thành phẩm; khung bám khuôn mặt;
chế độ tự đăng không cần duyệt. Chưa đo chất lượng chọn đoạn trên video thật dài của khách.
