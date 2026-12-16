# Tạo video từ ý tưởng và ảnh sản phẩm

Nguồn local ngày 15/12/2026, chưa build EXE. Đây là lát cắt đầu của F89 trong
[kế hoạch nâng cấp](../nangcap/TONG_HOP_NANG_CAP_VIDEO_OT.md): từ ý tưởng đến video
có giọng, phụ đề và bộ nội dung đăng, dùng lại hệ thống hiện có.

## Cách sử dụng

Mở **Tạo video từ ý tưởng / sản phẩm** trong Các cách tạo video khác ở màn bắt đầu.
Hoặc trong Khám phá, chọn kết quả → **Thêm → Tạo nội dung từ ý tưởng này**.
Lấy ý tưởng dùng tiêu đề/trích đoạn và link gốc; không tự tải video hay khẳng định đã xem nội dung.

1. Nhập ý tưởng/yêu cầu và các thông tin đã xác nhận. Với sản phẩm, điền giá/đặc điểm thật;
   không trông chờ AI tự biết thông tin còn thiếu. Thêm ảnh của mình nếu có.
2. Bấm **AI viết kịch bản và chia cảnh**. Dùng Ollama/model hiện có trong Cài đặt AI,
   không gửi cloud. Chưa có model vẫn có thể thêm cảnh và nhập lời đọc thủ công.
3. Tab **Cảnh và bài đăng** cho sửa tiêu đề, lời đọc, chữ trên cảnh, ảnh riêng; thêm/bỏ/đổi
   thứ tự cảnh. Kiểm tra caption và hashtag; hashtag là gợi ý, chưa xác nhận đang hot.
   AI viết 2–8 cảnh; nhập tay tối đa 20 cảnh, mỗi lời đọc tối đa 700 ký tự. Ảnh được phân
   theo số cảnh tạo được; kiểm tra lại từng cảnh khi đã chọn nhiều ảnh sản phẩm.
4. **Giọng đọc / nhạc** dùng thư viện giọng hiện có; chọn model/giọng đã có trên máy hoặc
   giọng online với quyền gửi văn bản rõ ràng. Chọn file nhạc nền nếu cần.
5. Tích **Tôi đã kiểm tra và duyệt nội dung kịch bản này**, rồi **Dựng xem trước**.
   Sửa nội dung sau duyệt làm mất phê duyệt cũ. Thời lượng mục tiêu là gợi ý cho AI;
   thời lượng video thực theo giọng đọc và được hiện sau khi dựng.
6. **Mở bản xem trước** để xem bằng trình phát trên máy. Sau kiểm tra, bấm
   **Duyệt thành phẩm / Sử dụng** để ghi kết quả vào Lịch sử và mở ở màn chỉnh sửa.
   Video, bài soạn và lựa chọn nơi đăng vẫn do người dùng quyết định; không tự đăng.

## Hồ sơ kênh và lưu công việc

- Hồ sơ kênh giữ tên, logo, màu, mẫu thẻ, CTA, giọng và ngôn ngữ. Lưu tên trùng
  sau chuẩn hóa sẽ cập nhật hồ sơ đó; đổi hồ sơ không tự gọi AI hoặc tự đăng.
- Có năm bảng màu/mẫu thẻ sáng, nổi bật, ấm, tối, sản phẩm. Dùng ảnh tĩnh hoặc thẻ
  được dựng trên máy; không phải cảnh chuyển động tạo bằng model video.
- Dự án tự lưu trong `cache/creative-projects/<id>/project.json`. **Dự án gần đây**
  dùng tên/thời gian UTC+7 để mở lại, không yêu cầu nhớ dãy ID.
- **Dự án mới** giữ dự án cũ trong thư mục riêng. **Lưu dự án JSON / Mở dự án**
  cho lưu/mở tệp riêng; JSON tham chiếu ảnh/logo/nhạc trên máy, không tự đóng gói toàn bộ
  nguồn ảnh. Khi chuyển/mất file gốc cần chọn lại. Các bản dựng đã xuất vẫn ở output.
- Kịch bản đã duyệt có snapshot theo hash trong `approved/`; bản sửa không ghi đè snapshot cũ.
- Cache WAV dùng chung, thẻ/cảnh có fingerprint và checksum. Sửa một cảnh dùng lại cảnh phù hợp;
  lỗi ở ghép nhạc dùng lại hình/phụ đề đã đạt. Kiểm tra nội dung/tệp khi khôi phục bản xem trước.
- Mỗi bản dựng sau thay đổi có revision riêng; không ghi đè video/bộ nội dung đã duyệt trước.
  Mất mạng vẫn dùng được dữ liệu và giọng local đã cài; Edge online vẫn theo cổng mạng hiện có.

## Đầu ra và kết nối phần đăng bài

Trong output `creative-<id>/revisions/<revision>/` có video, phụ đề SRT/JSON,
`transcript.txt`, `post.txt`, `cover.png`, `creation.json` và thông tin duyệt thành phẩm.
Ảnh bìa là thẻ cảnh đầu, không tự chụp/thu thập ảnh người khác.

`job.json` hoàn thành chỉ ghi sau duyệt thành phẩm; trước đó dùng manifest xem trước riêng,
không đưa bản chưa duyệt vào Lịch sử. Caption/hashtag tạo sẵn cho phần đăng hiện có nếu chưa
có bài soạn của nền tảng; giữ bài soạn khách đã chỉnh. Bộ nội dung mới luôn còn trong revision.
Mở kết quả ở editor dùng video nguồn chưa cháy phụ đề, giữ lựa chọn gắn chữ và nhạc để chỉnh tiếp.

## Triển khai

- `domain/creation.py`: dự án, cảnh, hồ sơ, kiểm tra dữ liệu, hash/phê duyệt; không phụ thuộc Qt/SDK.
- `storage/creation.py`: dự án đang dùng/gần đây, hồ sơ và snapshot duyệt, ghi nguyên tử.
- `services/creation.py`: phản hồi AI có schema, giữ nguồn, chuẩn bị media, dùng lại
  `ImageVideoService`, phụ đề/nhạc và kiểm tra đầu ra, phê duyệt cuối/bài soạn.
- `media/story_cards.py`: thẻ nội dung cục bộ, màu/logo/ảnh người dùng, ngắt chữ theo vùng.
- `ui/creation_dialog.py`: worker, sửa cảnh, thư viện giọng, draft, preview và duyệt;
  đổi Việt/Anh tại chỗ. ResourceGate dùng chung khi nhận dạng/giọng/render đang chạy.
- `ImageVideoService` thêm tùy chọn cache scene/không commit manifest trung gian; luồng ảnh cũ
  giữ mặc định. `storage/jobs.py` hỗ trợ tên manifest nội bộ, tên file tạm ngắn hơn để tránh
  vượt giới hạn đường dẫn Windows khi tên đích là hash dài.

## Kiểm chứng và giới hạn

- 17 ca mới: MP4 thật với giọng giả có ghi rõ, hai cổng duyệt, sửa một cảnh, khôi phục,
  lỗi nhạc/hủy, bảo toàn revision, nguồn Khám phá → màn tạo, lưu giọng/ngôn ngữ theo hồ sơ,
  đổi ngôn ngữ, main đóng chờ worker; kết quả trong `13-validation.md`.
- Đã chạy service bằng **Qwen 3.5 4B và VieNeu Adam bựa thật**: hai cảnh, MP4 khoảng 8,81 giây,
  phụ đề/giọng, bài soạn và duyệt cuối. Chưa phải kiểm chứng toàn luồng UI trên máy khách.
- Giao diện Windows đã xem Việt/Anh, hồ sơ/cảnh và 800×600, không có worker lỗi trong phép kiểm UI.
- Phụ đề chia theo cụm và nội suy trong khoảng audio thực, không phải căn chính xác từng từ.
  Nội dung AI, từ chuyên môn và timing cần người dùng xem/sửa.
- Chưa có kho nguồn khoa học/RAG hay kiểm chứng thông tin tự động. Thông tin từ tìm kiếm
  không phải bằng chứng chuyên môn; không khẳng định đúng giá/công dụng hoặc đảm bảo viral.
- LumReels chuyển động và video dài → Shorts đã được bổ sung trong đợt kế tiếp cùng ngày;
  xem `61-lumreels-motion.md`, `62-long-video-shorts.md` và bằng chứng ở `13-validation.md`.
  Flow/Veo, clip B-roll, lệnh Telegram cho tạo kịch bản và tự xuất nhiều biến thể vẫn trong backlog.
- Không đổi dependency lock, model tải hoặc cấu hình/bản portable cá nhân; chưa build product.
