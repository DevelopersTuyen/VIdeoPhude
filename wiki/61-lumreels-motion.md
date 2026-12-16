# Chuyển động LumReels — nguồn local 2026-12-15

Đây là phần mở rộng màn **Tạo video từ ý tưởng / sản phẩm** hiện có, không phải một trình dựng khác.
Trong **Hồ sơ kênh / kiểu trình bày**, chọn Ảnh tĩnh hoặc LumReels: phóng nhẹ, trượt ngang,
chuyển động dọc nhẹ. Chuyển động áp dụng lên toàn thẻ ảnh/chữ đã dựng; chưa tách layer,
chưa nhập toàn bộ kho mẫu LumReels và không tạo video 3D từ ảnh.

## Sử dụng

1. Mở hồ sơ kênh, bấm **Tải / cài bộ chuyển động** khi có mạng. Cần Windows x64,
   Edge/Chrome/Cốc Cốc đã cài và ít nhất 2 GB trống.
2. Ứng dụng tải khoảng 161 MiB archive Node, nguồn LumReels, FFmpeg/FFprobe;
   npm tiếp tục tải các dependency theo lockfile. Kích thước cuối lớn hơn archive.
3. Bộ cài kiểm tra SHA-256, cài riêng, dựng cảnh thử rồi mới ghi trạng thái đã cài.
   Nút **Kiểm tra bộ chuyển động** kiểm tra lại thành phần. Cài lại có thể sửa bản hỏng,
   giữ thư mục cũ dưới `runtimes/old-*` thay vì xóa cấu hình/model của ứng dụng.
4. Chọn chuyển động, duyệt kịch bản và dựng xem trước như trước đây.
   Giọng/phụ đề/nhạc và duyệt thành phẩm dùng luồng hiện có. Cảnh hoàn thành được cache;
   thay chuyển động không dùng nhầm MP4 tĩnh, không cần tạo lại WAV còn hợp lệ.

Ảnh tĩnh mặc định không tải Node hoặc yêu cầu runtime này. Nút cài khóa khi mất mạng;
kiểm tra và dựng bằng bộ đã cài vẫn chạy local. Nếu chọn giọng Edge thì giọng đó vẫn cần mạng
và quyền gửi lời đọc như cài đặt âm thanh hiện có.

## Thành phần và cô lập

- [LumReels](https://github.com/lumtekvn/lumreels) ghim commit
  `161897ab2cf90f7e1396f157bd9ce6e8d2ad0d75` (0.5.0), Node 24.24.0 Windows x64,
  Gyan FFmpeg/FFprobe 9.0.2 essentials. Không nâng dependency Python/PyAV/Whisper.
- Bộ chạy ở `runtimes/lumreels-0.5.0-161897ab`; npm dùng cache/rc riêng và
  `ci --ignore-scripts`, kiểm tra registry HTTPS trong lockfile. Chỉ chạy `engine/setup.mjs`
  đã khảo sát để chép thư viện/font local. Không cài Node toàn máy, không sửa PATH hệ thống.
- Chỉ dựng HTML/JS mẫu cố định do ứng dụng sở hữu, với số đo lấy từ PNG và thời lượng PCM.
  Nội dung người dùng được vẽ sẵn vào PNG; không chạy mã AI sinh ra hay pack tải từ người dùng.
  Truyền WAV riêng để bỏ qua TTS/API âm thanh của LumReels.
- Tiến trình con nhận danh sách biến môi trường hạn chế, không truyền key/token/Node options/npm token.
  Trình duyệt headless dùng phiên riêng, không dùng phiên đăng bài hay cookie tài khoản.
  Bật jail/restrict/CSP upstream, giới hạn đầu ra, hủy cây tiến trình do ứng dụng tạo.
  Đây không phải sandbox bảo mật ở cấp hệ điều hành; không hỗ trợ chạy template tùy ý.
- Giữ `LICENSE`, `THIRD_PARTY_NOTICES.md`, giấy phép font/vendor/npm và giấy phép của FFmpeg
  trong runtime tải về. Mã LumReels MIT không có nghĩa mọi thành phần đi kèm đều MIT;
  trước khi phát hành kèm runtime phải rà soát nghĩa vụ của từng thành phần, đặc biệt bản FFmpeg GPL.
  Đợt này không đóng gói runtime vào bản product.

## Kiểm chứng và giới hạn

Bộ cài thật đã tải, kiểm SHA, npm ci và dựng thử thành công trong thư mục QA riêng.
Video trượt ngang 2 giây có 60 frame, H.264/audio và chênh lệch ảnh đầu/cuối đo được.
CreationService thật đã dùng VieNeu Adam bựa + hai cảnh LumReels, ghép và gắn phụ đề thành MP4.
Chi tiết và giới hạn ở `13-validation.md`.

Chưa benchmark trên máy khách/card khác, Windows ARM, máy không có browser hay clip dài.
Chuyển động có thể cắt một ít mép thẻ: cần xem trước trước khi duyệt.
