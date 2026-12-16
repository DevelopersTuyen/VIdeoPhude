# Khám phá: tìm và sử dụng kết quả với ít thao tác

Nguồn local ngày 15/12/2026, chưa đóng gói product. Đây là bước đầu trong
[kế hoạch nâng cấp](../nangcap/TONG_HOP_NANG_CAP_VIDEO_OT.md), mục 2.4.

## Cách sử dụng

1. Mở Khám phá, nhập từ khóa.
2. Lần đầu tích Cho phép gửi từ khóa/bộ lọc rồi bấm Tìm video.
3. Chọn kết quả → Mở video, Xử lý video hoặc Lưu ý tưởng.

Bộ lọc / nâng cao chứa nền tảng, thị trường, hai lựa chọn ngôn ngữ, thời gian,
số kết quả, bản dịch có thể sửa và API tùy chọn. Lựa chọn tự lưu trên máy;
không lưu từ khóa hoặc API key vào tệp lựa chọn này. Key vẫn lưu mã hóa như trước.
Tìm video dùng luồng dịch/tìm kết hợp hiện có; không cần bấm riêng Dịch hoặc chọn phương thức tìm.
Tìm nguyên từ khóa không bắt buộc gọi model. Bản dịch vẫn sửa được trong nâng cao.

Nếu muốn lần sau tìm ngay, chủ động tích **Ghi nhớ cho phép tìm trên các nền tảng
đã chọn ở máy này** trong Bộ lọc. Chỉ áp dụng cho từ khóa/bộ lọc khi bấm Tìm;
không mở quyền cho giọng hoặc AI online. Bỏ Cho phép để thu hồi. Thêm nền tảng mới
cần cho phép lại; không có quyền được tích sẵn cho lần cài đầu.

- **Kết quả** giữ lần tìm đang xem, không mất khi chuyển tab.
- **Đã lưu** hiện ý tưởng cùng ghi chú/trạng thái có thể sửa; Lưu ý tưởng để lưu sửa đổi.
- **Lịch sử** chọn là xem ngay lần tìm đã lưu, không chạy mạng và không thay từ khóa đang nhập.
- **Thêm** gồm phân tích AI, sao chép link/hashtag, xuất CSV, mở kiểm tra xu hướng và xóa ý tưởng.
- **Dừng** chỉ hiện khi chạy; các tab/bộ lọc khóa trong khi worker đang hoạt động.

Douyin/Rednote không bắt người dùng bấm Kiểm tra trước mỗi lượt. Khi nguồn trả yêu cầu
đăng nhập, nút đăng nhập xuất hiện tại nguồn đó, giữ kết quả của nguồn khác.
Có thể chủ động kiểm tra/đăng nhập bằng Bộ lọc. Không vượt xác minh hoặc coi cấu hình cũ
là bằng chứng đã đăng nhập. Mất mạng vẫn xem Đã lưu/Lịch sử, sao chép và xuất dữ liệu được.

## Triển khai và kiểm chứng

- `ui/research_dialog.py`: giao diện, tab, menu, lưu lựa chọn và quyền theo nền tảng;
  dùng lại provider/worker, không thêm request vào Qt main thread.
- `storage/content.py`: lựa chọn tại `cache/discovery-preferences.json`, ghi nguyên tử,
  kiểm tra giá trị; tách khỏi history để tránh bị đọc nhầm hoặc dọn cùng lịch sử.
- `ui/i18n.py`: Việt/Anh, đổi tại chỗ giữ bảng, từ khóa và dữ liệu.
- `test_discovery_simple.py`: quyền lần đầu/nhớ/thu hồi/thêm nền tảng, lựa chọn hỏng,
  một nút tìm qua worker, tab không chạy mạng, offline, ngôn ngữ và chuyển link tạo tác vụ.
- 1071 ca toàn `code/tests` đạt trong 207,47 giây; 23 ca admin đạt riêng.
  140 ca liên quan ban đầu và các ca chốt UI/menu/session đạt; không cộng các lần chạy lặp.
  Chi tiết và giới hạn tại `13-validation.md`.
- Windows native đã xem ảnh Việt/Anh, bộ lọc, Đã lưu/Lịch sử, 1040×780 và 800×600;
  ba nút chính hiện trên footer. Dữ liệu trong phép kiểm UI là fixture, không phải
  kết quả tìm thật. Bằng chứng `logs/discovery-simple-native.json` và ảnh cùng tiền tố.

Chưa thay thuật toán tìm kiếm, chưa kiểm live lại toàn bộ nền tảng hoặc đóng gói EXE.
Đã nối tiếp chức năng tạo kịch bản/video từ kết quả ở F89: **Thêm → Tạo nội dung từ ý tưởng này**,
xem [60-creative-video.md](60-creative-video.md). Phân tích AI sau tìm vẫn là thao tác tùy chọn.
