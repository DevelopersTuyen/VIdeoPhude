# Tìm ngầm trên nền tảng

**Mã nguồn sau 0.5.8 đã đổi sang phiên riêng được lưu** cho Khám phá, có Kiểm tra/Mở đăng nhập Douyin/Rednote.
Xem `45-task-names-and-platform-login.md`; đã build trong 0.5.9. Mô tả profile tạm bên dưới là thiết kế bản trước.

Bản sửa tìm kiếm đã đóng gói trong **0.5.7**; xem `43-discovery-quality.md`.

Đã đóng gói product **0.5.6**, build `rebuild-0.5.6-20261204-180046` ngày 2026-12-04; EXE và ZIP giải nén đã kiểm tra.

## Hành vi bản 0.5.6–0.5.8 trước khi bổ sung phiên đăng nhập

Nút **Tìm ngầm trên nền tảng** thay cho thao tác mở tab ngoài trước đây.
Chọn nền tảng, từ khóa/ngôn ngữ, cho phép gửi từ khóa rồi bấm nút:

1. Dùng bản dịch đã xem/sửa, hoặc dịch trong worker khi thiếu, như nút Tìm video.
2. Mở một phiên headless riêng của Edge/Chrome/Cốc Cốc theo cơ chế nhận diện trình duyệt hiện có.
3. Lần lượt vào trang tìm kiếm trực tiếp của từng nền tảng/ngôn ngữ; đọc link, tiêu đề,
   trích đoạn và hashtag từ các thẻ DOM công khai. Không gọi API tìm kiếm riêng của nền tảng.
4. Cuộn có giới hạn để đọc thêm; lọc keyword, chống trùng và giữ kết quả từng nền tảng.
   Bảng nhận kết quả từng phần khi các nền tảng hoàn tất.
5. Đóng phiên qua CDP Browser.close, dọn process/profile app sở hữu, kiểm tra cổng CDP đã đóng.
   **Chỉ sau đó mới phát 100%**. Thanh tiến độ giữ 100% khi xong, không biến mất ngay.

Không gọi QDesktopServices để tìm; không mở tab trong trình duyệt đang dùng.
Nút Mở video vẫn mở link riêng khi người dùng chủ động bấm.

## Vòng đời và lỗi

Một browser phục vụ toàn bộ lượt tìm, dùng profile tạm mới. Không dùng tài khoản/cookie cá nhân.
Mỗi truy vấn xóa DOM cũ qua about:blank trước khi điều hướng để không đọc nhầm thẻ
hoặc thông báo chặn của nền tảng trước. Chờ đúng URL/từ khóa mới rồi đọc kết quả.

Dừng, offline, lỗi hoặc đóng cửa sổ đều đi qua finally để đóng browser.
Hủy không báo 100%. Nếu cổng CDP chưa đóng, không đánh dấu hoàn tất.
Chỉ Browser endpoint của cổng/profile app vừa tạo được đóng; không đóng browser cá nhân.

Phần trăm dựa trên số truy vấn đã xử lý, tối đa 95% trước dọn session, không tăng giả theo timer.
Trạng thái đọc thẻ thể hiện số thẻ thực nhận; 100% có thể có 0 kết quả nếu nguồn bị chặn,
kèm lý do riêng từng nền tảng. Không tạo link/video giả để lấp bảng.

## Giới hạn thật đã đo

Đã thử trực tiếp trên Windows:

- **YouTube:** đọc được ba video công khai cho `makeup foundation` bằng phiên ngầm,
  cả luồng UI → Worker → browser → bảng → đóng → 100%, không mở tab ngoài.
- **Douyin:** trang xác minh, tiêu đề `验证码中间页`; không đọc kết quả qua trang này.
- **Rednote:** chuyển tới trang hạn chế với thông báo IP at risk, mã 300012.
- **TikTok:** trang tìm hiển thị lỗi dịch vụ Something went wrong.

Ứng dụng phân biệt xác minh, đăng nhập, hạn chế truy cập, lỗi dịch vụ và kết quả trống.
Không vượt CAPTCHA hoặc tiếp tục đọc thẻ phía sau hộp yêu cầu đăng nhập.
Các nền tảng có thể thay DOM, yêu cầu tài khoản hoặc chặn phiên/mạng; không bảo đảm luôn lấy được link.

Tìm ngầm dùng từ khóa/ngôn ngữ đã chọn. Bộ lọc thị trường/thời gian phụ thuộc trang nền tảng;
chưa xác minh ngày đăng từng video. Nút Tìm video qua chỉ mục/API vẫn có bộ lọc riêng.
Giao diện có ghi rõ khác biệt này.

## Mã và kiểm chứng

- `providers/platform_search.py`: CDP/page DOM, duyệt nhiều nền tảng, partial results,
  cleanup và kiểm tra cổng trước 100%.
- `ui/research_dialog.py`: tác vụ nền, cập nhật bảng, giữ thanh tiến độ và không mở tab ngoài.
- `ResearchResults.method = platform_browser`: giữ nguồn phương thức trong lịch sử và khi AI phân tích.
- Không thêm dependency hoặc đổi lock; dùng aiohttp và browser_session đã có.
- `code/tests/test_platform_search.py`: 17 ca về chia sẻ session, partial/blocked,
  hủy/offline/lỗi, không báo 100 khi browser chưa đóng, URL cũ, bảng nội bộ và mã lỗi nền tảng.
- `logs/platform-browser-focused-final.txt`: 85 ca liên quan đạt.
- `logs/platform-browser-regression.txt`: lượt trước bổ sung nhận diện lỗi trang, 567 Python đạt.
- `logs/platform-browser-regression-verified.txt` và `.json`: lượt chốt **571 Python đạt**,
  111,29 giây, process exit 0. Ruff check/format 137 file đạt.
  Lượt `platform-browser-regression-final.txt` không hoàn tất, không dùng làm bằng chứng đạt.
- `logs/platform-browser-native.json`: DOM thật trong browser với bốn trang fixture,
  hủy thật và kiểm tra browser đóng trước 100%; kết quả YouTube live ghi riêng.
- `logs/platform-browser-ui-native.json`: giao diện Qt Windows có link YouTube thật,
  `external_tabs_opened = 0`, progress 100 và cổng session đóng. Ảnh trong folder của báo cáo.
- `logs/platform-page-inspection.json`: trạng thái trang thật và ảnh của ba nền tảng bị chặn/lỗi.
  Ảnh/HTML fixture được ghi rõ riêng, không coi đó là bằng chứng lấy video live của cả bốn nền tảng.

Tham chiếu CDP: [Browser.close](https://chromedevtools.github.io/devtools-protocol/tot/Browser/#method-close),
[Page.navigate](https://chromedevtools.github.io/devtools-protocol/tot/Page/#method-navigate),
[Runtime.evaluate](https://chromedevtools.github.io/devtools-protocol/tot/Runtime/#method-evaluate).
