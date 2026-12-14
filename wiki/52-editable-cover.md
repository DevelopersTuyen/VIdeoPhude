# Khung che và chữ có thể sửa

Đã đóng gói trong **0.5.11**; kiểm tra EXE và ZIP giải nén mới đạt. Xem [bản phát hành](14-windows-release.md) để biết gói gửi khách và giới hạn kiểm chứng.

## Thao tác

Nút **Khung che & chữ** có ở phần chọn nhu cầu và bước hoàn thành, dùng được cả **Chỉ tải video**.
Bật khung, nhập nội dung hoặc để trống để chỉ che nền. Mặc định nền trắng/độ đậm 100%, chữ đen.
Kéo cả ngang/dọc trên ảnh xem trước, hoặc đặt vị trí, rộng/cao theo %; có màu nền/chữ, độ đậm, cỡ chữ.
Áp dụng rồi **Lưu / xuất lại video** để tạo bản mới. Khung là một lớp tĩnh xuyên suốt video;
phụ đề có cấu hình riêng, được vẽ sau khung, nên đặt hai vùng tránh nhau nếu muốn thấy cả hai.

Với album, revision có thêm `album-images/001.png`, `002.png`… và `details.json`.
Nút **Mở ảnh album** ưu tiên thư mục ảnh đã chỉnh của bản hiện tại, nếu chưa có thì mở ảnh nguồn.
Ảnh xuất theo kích thước/khung crop/fit của video, không thay thế file ảnh nhận được từ Douyin.
Sửa chữ/vị trí rồi xuất lại tạo revision khác; tắt khung và lưu để dùng nguồn chưa che.
Tính năng này phủ nền và chữ, không khôi phục phần hình đã bị chữ gốc che khuất.

Chỉ có một khung chung; chưa có nhiều khung hoặc nội dung riêng theo từng ảnh/đoạn.
Chữ tối đa 500 ký tự; nếu chưa vừa khung thì tăng khung hoặc giảm cỡ, không âm thầm cắt chữ.
Khi chưa tải nguồn, xem trước là minh họa; sau tải có khung nguồn thật, đọc trong worker.

## Thực hiện

- `VideoOverlay` độc lập trong domain/Options, được lưu vào job, queue, draft và đọc lại qua lịch sử.
  Các chuỗi UI VI/EN đổi tại chỗ, nội dung người dùng không bị dịch. Preview cho kéo vị trí hai chiều,
  giới hạn khung nằm trong hình. Edit video/preview vị trí phụ đề cũng hiển thị lớp đã cấu hình.
- `media/video_overlay.py` dùng chung hình học và đo chiều rộng font cho xuống dòng.
  Video dùng ASS vector/chữ Unicode, ảnh dùng Pillow. Có font Arial và chọn YaHei khi có chữ CJK;
  nội dung ASS được trung hòa dấu điều khiển. Không gửi nội dung/ảnh ra mạng hay gọi AI.
- Renderer chạy sau trim/framing và trước phụ đề, cả xuất ngắn và chunk. FFmpeg dùng đối số dạng list,
  file ASS/font trong thư mục tạm riêng, giữ đường dẫn Unicode/khoảng trắng. Có tiến độ/hủy/slot export.
- Album chỉ đọc ảnh gốc đã khớp hash, chuẩn hóa vào khung video rồi phủ cùng lớp; xuất PNG trong staging.
  Có checkpoint/hash từng ảnh chỉnh. Video và ảnh được commit cùng revision sau khi xong và kiểm tra quyền;
  nguồn/revision trước không bị ghi đè. Ảnh gốc bị sửa ngoài ứng dụng sẽ báo lỗi để tránh xuất sai nguồn.
- Chữ ký workspace chấp nhận tổ hợp mặc định cũ khi lớp tắt; bật/đổi lớp tạo chữ ký mới.
  Lưu bản nháp cả khi tác vụ chỉ tải, chưa có dòng phụ đề.

## Bằng chứng

- `test_video_overlay.py`: 20 ca gồm validation/migration, pixel ảnh/video thật, chữ trống/dấu ASS,
  các kiểu phụ đề burn/overlay/soft, album/âm thanh, giữ nguồn/revision, chunk resume, tương thích cache,
  worker Qt, kéo chuột, VI/EN, wizard/draft và chốt khoảng trắng/đo font CJK.
- Native: dùng album thật có dấu trong lượt thử trước, đặt khung trắng và `Tuyên · Video.O.T`;
  xuất lại MP4 **34,933333 giây** và đủ **6 PNG**, kiểm tra pixel trắng, ảnh trước/sau và UI VI/EN.
  SHA video/6 ảnh nguồn giữ nguyên. Report `logs/douyin-cover-native/result.json`,
  `cover-vi.png`, `cover-en.png`, `edited-image.png`, `video-frame.png`.
- Hồi quy **780 đạt**, 150,58 giây; chốt đo chữ/khoảng trắng thêm **20 ca đạt**, 9,93 giây.
  Lệnh/log chi tiết ở `10-status.md`. Không suy ra mọi codec/máy khách đều được kiểm tra từ clip mẫu.
