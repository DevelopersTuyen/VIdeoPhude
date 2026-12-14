# Cải thiện số lượng và độ khớp kết quả Khám phá

Ngày kiểm tra: 2026-12-04. Product **0.5.7**, build `rebuild-0.5.7-20261204-184436`, đã kiểm tra EXE/ZIP. Xem `14-windows-release.md`.

## Lỗi tái hiện từ phản hồi khách hàng

Dùng đúng ba từ khóa khách gửi, không dịch từ khóa, tối đa 10 video trên mỗi nền tảng:

| Từ khóa | Nút Tìm video cũ qua chỉ mục, chọn YouTube | Tìm ngầm cũ trên YouTube | Tìm video kết hợp sau sửa, YouTube |
| --- | ---: | ---: | ---: |
| video hài | 0 | 0 | 10 |
| phấn phủ | 0 | 10 | 10 |
| video ai | 0 | 10 | 10 |

Bản cũ đọc được 28 thẻ YouTube cho `video hài` nhưng loại cả 28 vì bắt khớp cả từ chung `video`.
Chỉ mục lỗi/chặn nguồn đầu thì thoát luôn, bỏ qua Google/browser fallback. Có vài kết quả cũng dừng tìm
bổ sung; truy vấn luôn bắt khớp nguyên văn và giới hạn dựa trên số thẻ thô thay vì số video phù hợp.

Các số trên là video có link và metadata khớp, không phải đo độ chính xác nội dung bằng cách xem toàn bộ video.

## Thay đổi

- Nút **Tìm video** dùng `CombinedVideoSearch`: thẻ nền tảng trước khi không có API key, sau đó tìm bổ sung
  từ chỉ mục cho những nền tảng chưa đủ. API Brave đã cấu hình được ưu tiên; không đổi nền tảng khách đã chọn.
- Mặc định TikTok + YouTube; vẫn cho chọn riêng hoặc thêm Douyin/Rednote. Khi TikTok bị lỗi, YouTube đã chọn
  có thể trả kết quả; nếu chỉ chọn TikTok thì không tự đưa video YouTube vào thay.
- Tìm nguyên cụm trước, tiếp tục truy vấn không buộc nguyên cụm khi thiếu; chỉ mục giới hạn vào đường dẫn video.
  RSS lỗi vẫn thử HTML và browser. Google bị xác minh thì thử Bing trong cùng phiên riêng, không vượt CAPTCHA.
- Brave bổ sung trích đoạn và tối đa hai trang khi `more_results_available` cho phép. Giữ hạn mức và khóa API.
  Cách dùng `count`/`offset` theo [tài liệu Brave](https://api-dashboard.search.brave.com/documentation/services/web-search).
- Loại từ chung như `video`; thêm từ đồng nghĩa/hashtag thường gặp cho hài, phấn phủ và video AI,
  giữ các ca âm gần giống nhưng sai chủ đề: Mỹ Mỹ/phấn nền, Phan Phương/phấn phủ, “ai cũng xem”/video AI.
  Tiếng Trung cũng loại từ chung `视频`/`影片`/`短片`, phân biệt `AI视频` với `搞笑视频`;
  không để một bản dịch khớp riêng chữ “video” cứu kết quả sai chủ đề. AI viết cạnh chữ Hán vẫn nhận đúng.
- Xếp khớp tiêu đề trước khớp mô tả, chống trùng ID trước giới hạn cuối. Hướng dẫn/công cụ tạo AI được xếp sau
  nội dung AI với các truy vấn rộng `video ai`/`ai video`; không tự loại hướng dẫn cho các truy vấn khác.
- Cuộn thêm theo lượng kết quả phù hợp, đọc đúng thẻ Shorts; trả từng phần vào bảng, giữ metadata nguồn
  và các lần thử trong lịch sử. Phân tích AI giữ thông tin nguồn/lần thử.
- Hiển thị số video từng nền tảng và điểm khớp `/100`. Tooltip VI/EN ghi rõ đây là khớp metadata,
  **không phải xác suất liên quan, phân tích hình/tiếng hay độ hot**.
- Tác vụ kết hợp không đưa phần trăm lên 100 khi một nguồn con vừa xong. Chỉ báo hoàn tất sau đóng các browser
  riêng; hủy/offline/lỗi cleanup dừng toàn bộ. Không đóng browser cá nhân, không dùng tài khoản đang đăng nhập.
- Giữ lý do chặn/đăng nhập/lỗi dịch vụ của nguồn trực tiếp khi chỉ mục bổ sung cũng không có kết quả,
  thay vì ghi đè thành thông báo trống chung chung.

## Kiểm chứng

- `logs/discovery-recall-before-native.json`, `...before-index.json`: kết quả thật trước sửa.
- `logs/discovery-recall-after-native.json`, `...after-combined.json`: tìm thật bằng browser trên máy QA.
  Chỉ chọn YouTube, tìm kết hợp lấy 10/10 cho cả ba từ khóa trong khoảng 6–8 giây mỗi lượt đã đo.
- `logs/discovery-recall-ui-native.json`: giao diện Windows thật → Worker → nguồn → bảng,
  mặc định TikTok + YouTube, mỗi từ khóa có 10 kết quả YouTube trong khoảng 17–19 giây đã đo;
  TikTok báo lỗi dịch vụ. Có ảnh VI/EN; đổi ngôn ngữ giữ nguyên bảng.
- `logs/discovery-recall-chinese-native.json`: tìm YouTube thật với ba bản dịch `搞笑视频`, `散粉`, `AI视频`,
  mỗi truy vấn có 10 video. Bản dịch dùng cố định trong phép thử này, không phải đo chất lượng model dịch.
- `logs/discovery-recall-four-platforms.json`: chọn cả bốn cho `phấn phủ`, có 10 YouTube;
  TikTok lỗi dịch vụ, Douyin xác minh, Rednote hạn chế IP. Chi tiết nằm trong `attempts` của nguồn.
- `logs/discovery-public-sources.json`: kiểm tra browser công khai với Bing, DuckDuckGo và Brave web.
  DuckDuckGo/Brave web yêu cầu xác minh; không dùng chúng để tạo dữ liệu giả hoặc vượt xác minh.
- `logs/discovery-recall-focused-final.txt`: 111 ca trước bổ sung CJK; `...focused-final-cjk.txt`: 120 ca chốt đạt.
- `logs/discovery-recall-regression.txt` và `.json`: **606 Python đạt**, 142,13 giây pytest, exit 0;
  120 ca tập trung chốt lại sau xử lý AI viết cạnh chữ Hán.
  Lượt trước CJK **597 Python đạt**, process exit 0, lưu riêng ở `...regression-pre-cjk.txt`.
  Ruff check/format 139 file đạt. Không đổi dependency/lockfile.

Chưa có Brave key hợp lệ để kiểm chứng live API; các ca phân trang/API thành công dùng fixture có ghi rõ.
Không khẳng định lấy được nội dung live cả bốn nền tảng. Kết quả tùy mạng/phiên/chặn của nguồn và chỉ mục.
Không hứa tỷ lệ phù hợp cho mọi từ khóa hoặc một thời gian tìm cố định trên máy khách.
