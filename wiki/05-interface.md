# Giao diện và tương tác

Màu sắc tham khảo [`download.svg`](../Ảnh%20giao%20diện/download.svg).
Bố cục đã đổi theo yêu cầu người dùng: **sidebar tiến độ tác vụ** thay cho menu 8 module.
Quy trình đầy đủ ở [URL workflow](12-url-workflow.md).

## Bố cục hiện tại (sắp xếp lại 2026-12-08)

- **Header**: logo Video.O.T + chấm mạng, rồi 4 nhóm có nhãn nhỏ, ngăn bằng vạch:
  **TẠO MỚI** (Tác vụ mới — nút chính, Ctrl+N; Khám phá) · **THEO DÕI** (Tác vụ (n); Lịch sử) ·
  **ĐĂNG BÀI** (Nền tảng; Telegram) · **HỆ THỐNG** (Cài đặt AI; Bản quyền). Mỗi nút có tooltip mô tả.
- **Chân trang**: Ngôn ngữ (trái); phiên bản và Hỗ trợ (phải). Telegram đã chuyển lên nhóm Đăng bài.
- **Sidebar**: 7 bước, số thứ tự, icon trạng thái và màu tương ứng (giữ nguyên).
- **Trang bắt đầu**: ô link/Chọn tệp; thẻ **Cách tạo khác** gồm Tạo video từ ảnh và Xử lý hàng loạt kèm mô tả
  (chỉ ở trang này, không còn lơ lửng ở mọi bước).
- **Tùy chọn**: lưới 2×2 — 1. Nhu cầu và ngôn ngữ · 2. Mô hình AI · 3. Video xuất ra ·
  4. Tùy chỉnh thêm (Âm thanh/giọng đọc, nền & chữ phụ đề, cắt video, khung che). **Bắt đầu tự động** ghim ở
  thanh dưới vùng cuộn, luôn thấy.
- **Hoàn thành & chỉnh sửa**: trình phát + bảng phụ đề (bảng được ưu tiên chiều cao); Thêm dòng/Xóa/Xuất SRT;
  3 thẻ **Phụ đề trên video** · **Âm thanh** (giọng đọc, giọng theo nhân vật) · **Hình ảnh và khung hình**
  (cắt video, khung che, Edit video, mở ảnh); thanh hành động: **Lưu / xuất lại video** (nút chính), Mở video,
  Mở thư mục kết quả, Đăng lên nền tảng. Nút "Video mới" trùng với Tác vụ mới nên không hiển thị.
- **Vai trò nút** (`ui/theme.py`): chính (xanh đặc, 1 nút/khu vực), phụ (viền), nhẹ (ghost, cho cài đặt/hỗ trợ),
  gọn (`compact`) cho thanh công cụ. Nhãn chứa "&" được nhân đôi để hiện đúng chữ "&" thay vì gạch dưới.
- Kiểm tra: `code/tests/test_layout.py` (nhóm header, ngôn ngữ ở chân, Bắt đầu không cuộn mất, 3 thẻ đổi VI/EN
  tại chỗ, "&"). Đo không nút nào bị cắt chữ ở 1240 và 960 px, cả VI/EN.
- Thanh trạng thái: thao tác đang chạy, kết quả hoặc nguyên nhân dừng.

### Hộp thoại Nền tảng và Cài đặt AI (sắp xếp lại 2026-12-08)

- **Nền tảng** (`ui/publish_dialog.py`): 3 thẻ — **Soạn và đăng thủ công** (nền tảng + Mở nền tảng, video,
  nội dung, hashtag; nút chính Mở trang đăng, phụ Sao chép caption/Mở thư mục/Lưu bài soạn) · **AI gợi ý nội dung**
  (ngôn ngữ, đối tượng; AI đề xuất nội dung là nút chính, Dừng, Tìm video liên quan; phương án + xem trước;
  Áp dụng phương án tự chuyển về thẻ soạn; Lưu lời thoại TXT) · **Đăng tự động** (mô tả + mở hàng đợi OpenClaw).
  Trạng thái và Đóng nằm dưới, dùng chung.
- **Cài đặt AI** (`ui/dialogs.py` SettingsDialog, giữ nguyên `AISettingsPanel`): 4 thẻ, mỗi cài đặt ở đúng một chỗ —
  **Dịch (Ollama)**: địa chỉ Ollama, hướng dẫn, model dịch và các nút, model dịch dự kiến ·
  **Nhận dạng giọng nói (Whisper)**: model Whisper + thiết bị/kiểu tính toán/ngôn ngữ gốc ·
  **Phần cứng và GPU**: cấu hình máy & đề xuất, CPU/GPU thực tế, kiểm tra/cài thành phần GPU (trước lặp ở 2 thẻ) ·
  **Chung**: thư mục kết quả, cài đặt OpenClaw, ghi chú giọng đọc. Trạng thái/tiến độ/Dừng ở dưới các thẻ.
  Lưu cài đặt là nút chính; Chọn model đề xuất, Kiểm tra CPU/GPU, Hướng dẫn CUDA là nút phụ.
  `SettingsDialog.show_tab(name)` chọn thẻ theo tên (không theo số thứ tự).
- "&" trong tiêu đề nhóm/thẻ/nút của hai hộp thoại này và hộp Đăng tự động hiện đúng (`theme.literal_ampersands`).
- Kiểm tra: `code/tests/test_dialog_layout.py`; đo không nút nào bị cắt chữ ở chiều rộng tối thiểu (640/760 px), VI/EN.


## Các bước

| Bước | Hành vi |
| --- | --- |
| 1. Link video | Tự nhận diện sau debounce 700 ms; chưa tải toàn video |
| 2. Chọn cách xử lý | Tải, phụ đề gốc hoặc dịch; ngôn ngữ đích; model; có xuất MP4 |
| 3. Tải video | Tiến độ từ yt-dlp, không dùng đồng hồ giả |
| 4. Nhận dạng lời nói | Chuẩn bị model rồi transcribe; tiến độ từ timestamp khi có |
| 5. Dịch phụ đề | Ollama local, tiến độ theo số segment đã dịch |
| 6. Tạo phụ đề / xuất | SRT/JSON; MP4 nếu được chọn; indeterminate khi chưa có phần trăm thật |
| 7. Hoàn thành & chỉnh sửa | Bảng thời gian/lời gốc/phụ đề; lưu; mở video/thư mục; video mới |

Chỉ bước đã tới mới chọn được. Bước bỏ qua theo tùy chọn hiện rõ trạng thái skipped.
Khi chạy, ô link và tùy chọn bị khóa; vẫn đổi ngôn ngữ UI được. Lỗi/hủy dừng ở đúng bước,
không chuyển sang hoàn thành giả. Trong lúc bận có nút Dừng xử lý.

## Panel tùy chọn

Panel tự hiện khi metadata thật trả về. Link sai chỉ hiển thị lỗi; không tạo metadata mẫu.
Người dùng chọn một lần rồi bấm Bắt đầu tự động. Không yêu cầu bấm tiếp giữa các stage.
Chọn chỉ tải thì vô hiệu hóa model/ngôn ngữ/embedding. Chọn phụ đề gốc bỏ qua bước dịch.

## Editor

Start/end tính bằng giây; cột lời gốc chỉ đọc, cột phụ đề được sửa. Kiểm tra số hữu hạn,
start không âm, end > start và văn bản không trống. Lưu cập nhật SRT/JSON; nếu có MP4,
chạy lại riêng bước xuất từ video đã tải. Đã có thêm/xóa dòng, tự lưu bản nháp và player
phát/tạm dừng/seek với caption từ bảng. Chưa có timeline đồ họa.

## Bản địa hóa

Tất cả nhãn, tùy chọn, thông báo tiến độ/lỗi được lấy từ catalog `ui/i18n.py`.
Đổi VI/EN giữ widget, lựa chọn, job và nội dung editor. Tên video, lời gốc và phụ đề là dữ liệu,
không tự dịch theo ngôn ngữ UI. Ngôn ngữ đích video là tùy chọn độc lập.
