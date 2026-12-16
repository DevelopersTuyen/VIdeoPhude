# Thư viện 24 mẫu video từ ảnh

Nguồn local ngày 2026-12-16. Mở **Tạo video từ ý tưởng / sản phẩm → Chọn mẫu video**.
Thư viện tăng từ 5 lên 24 mẫu, giữ lại các ID cũ để dự án đã lưu tiếp tục mở được.

Cập nhật cùng ngày: thư viện chung hiện có **30 mẫu**, gồm 24 bố cục ảnh dưới đây và 6 mẫu nhân vật
chuyển động 2D/3D. Hướng dẫn chọn/xem chuyển động/cài bộ dựng ở `67-animated-template-library.md`.

| Nhóm | Số mẫu | Các mẫu |
| --- | ---: | --- |
| Bán hàng / sản phẩm | 6 | Giới thiệu sản phẩm, Sản phẩm dưới ánh đèn, Thẻ danh mục sản phẩm, Thông điệp bán hàng, Mỹ phẩm nhẹ nhàng, Bán hàng màu nổi |
| Kể chuyện / du lịch | 4 | Điện ảnh, Chân dung và trích dẫn, Bưu thiếp du lịch, Chuyện kể tư liệu |
| Kiến thức / hướng dẫn | 4 | Giải thích chia khung, Danh sách mẹo, Hướng dẫn từng bước, Bảng kiến thức |
| Review / công nghệ | 3 | Review thiết bị, Giới thiệu ứng dụng, Podcast / trò chuyện |
| Ẩm thực / phong cách sống | 2 | Ẩm thực / thực đơn, Thể thao năng lượng |
| Tranh minh họa | 3 | Kể chuyện tranh minh họa, Khung truyện tranh, Tranh giấy xếp lớp |
| Bản tin / cập nhật | 2 | Bản tin tiêu đề, Bản tin mạng xã hội |

- Gõ từ khóa có dấu hoặc không dấu, hoặc chọn nhóm. Bộ đếm cho biết số mẫu phù hợp trên tổng 30.
  Không tìm thấy sẽ có hướng dẫn đổi từ khóa; nút Sử dụng không nhận mẫu đã bị lọc ẩn.
- Chọn thẻ để đọc mô tả rồi bấm **Sử dụng mẫu này**. Mẫu áp dụng bố cục, màu, hướng tạo ảnh và chuyển động;
  người dùng vẫn sửa nội dung, ảnh, giọng, màu hoặc hồ sơ kênh trong luồng hiện có.
- Hỗ trợ khung dọc, ngang và vuông theo cấu hình dự án. Vùng mô tả chừa chỗ cho phụ đề giọng đọc.
  Thẻ Hướng dẫn dùng số thứ tự cảnh thật; các họa tiết khác chỉ là trang trí.
- Ảnh thumbnail được dựng bởi cùng renderer với ảnh cảnh xuất video, trên worker có hủy/chờ đóng,
  cache riêng theo mẫu/ngôn ngữ/khung hình/phiên bản. Đổi Việt–Anh cập nhật tại chỗ và giữ widget/lựa chọn.
  Mở thư viện không gọi model hoặc gửi dữ liệu mạng.
- Dùng ảnh mẫu của ứng dụng để minh họa bố cục; ảnh này không phải kết quả AI dành riêng cho sản phẩm
  của người dùng. Sau chọn mẫu, dùng ảnh sản phẩm thật hoặc chức năng tạo ảnh local hiện có.
- Các mẫu này là trình bày ảnh/chữ, với zoom, pan, chuyển dọc, phóng nhẹ theo nhịp hoặc đứng yên.
  Mẫu nhân vật 2D/3D nằm trong cùng thư viện; chọn mẫu sẽ chuyển sang đúng bộ dựng riêng,
  được mô tả tại `64-actor-animation-2d.md` và `67-animated-template-library.md`.

Mã chính: `domain/creative_templates.py`, `media/catalog_layouts.py`, `media/creative_templates.py`,
`ui/template_gallery.py`. Không đổi dependency, không cần tải thêm model chỉ để chọn mẫu.
Kết quả kiểm tra, ảnh xem thật và giới hạn ở `13-validation.md`. Chưa build product đợt này.
