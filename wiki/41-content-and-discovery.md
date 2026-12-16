# Nội dung đăng từ phụ đề và khám phá video

Giao diện nguồn local đã tinh gọn ngày 15/12/2026: một nút Tìm, bộ lọc thu gọn,
Kết quả / Đã lưu / Lịch sử và menu Thêm. Cách sử dụng mới tại [59-discovery-simple.md](59-discovery-simple.md).
Các mô tả bố trí nút cũ bên dưới là lịch sử; provider và quy tắc dữ liệu vẫn được giữ.

Bản sửa tìm kiếm đã đóng gói trong **0.5.7**; xem `43-discovery-quality.md`.

Đã đóng gói product **0.5.6**, build `rebuild-0.5.6-20261204-180046` ngày 2026-12-04; EXE và ZIP giải nén đã kiểm tra.
Không đổi ứng dụng quản lý Key, Apps Script hoặc dependency.

## Nội dung đăng từ video hoàn thành

Mỗi lần tạo/xuất lại phụ đề có `revisions/<revision>/transcript.txt`: lời thoại theo thứ tự,
không timestamp, chỉ gồm phần nằm trong đoạn video xuất. Revision cũ giữ nguyên.

Trong **Nền tảng / Đăng lên nền tảng**, chọn ngôn ngữ và đối tượng/yêu cầu thêm, bấm
**AI đề xuất nội dung**. Model Ollama đã chọn trong Cài đặt AI đọc phụ đề mới nhất,
kể cả sửa trong bảng chưa xuất lại, tạo tóm tắt/chủ đề và ba phương án tiêu đề, caption,
câu mở đầu, CTA, hashtag liên quan. Video dài chia đủ các phần và tổng hợp nhiều tầng.
Model có thể hiểu sai; người dùng cần đọc lại. Không nhận dạng/dịch/xuất video thêm lần nữa.

AI trả kết quả không ghi đè bài đang soạn. Chọn phương án rồi **Áp dụng phương án**.
**Lưu bài soạn** lưu `publish/<platform>.txt`, không cần mở trang đăng.
**Lưu lời thoại TXT** không cần AI, hỗ trợ cả tác vụ cũ, ghi `publish/subtitles-transcript.txt`.

Đề xuất lưu trong `publish/ai/<fingerprint>.json`, `<fingerprint>-transcript.txt`,
`<fingerprint>-posts.txt`. Fingerprint gồm lời thoại sau cắt, tiêu đề, nền tảng, ngôn ngữ,
đối tượng. Đổi phụ đề thì không dùng nhầm đề xuất cũ; JSON ghi model và thời điểm tạo.
Chặn dữ liệu thiếu/sai số phương án, hashtag rỗng và URL AI tự chèn vào phương án;
thử sửa tối đa một lần. Không lấy URL AI tạo để tải video.

Hashtag ghi rõ **phù hợp nội dung, chưa xác nhận thịnh hành**. **Tìm video liên quan**
đưa chủ đề sang Khám phá. Chọn kết quả → **Dùng / sao chép hashtag** để thêm hashtag
quan sát được vào bài đang soạn, có loại trùng. Nút **Kiểm tra xu hướng TikTok** mở
Creative Center chính thức. Chưa có bộ thu thập bảng xếp hạng trend tự động.

## Khám phá nội dung

Nút **Khám phá** cạnh **Tác vụ**, độc lập với video đang mở:

1. Nhập chủ đề/hashtag; chọn một hoặc nhiều TikTok, Douyin, YouTube, Rednote.
2. Chọn thị trường, **Ngôn ngữ từ khóa tìm** (Giữ nguyên, Việt, Anh, Trung, hoặc cả ba),
   **Ngôn ngữ hiển thị / AI** riêng, thời gian chỉ mục 7/30 ngày hoặc không giới hạn;
   tối đa 1–20 kết quả mỗi nền tảng.
3. **AI dịch từ khóa** dịch đúng nội dung gốc sang ngôn ngữ đã chọn bằng Ollama local,
   không đề xuất chủ đề rộng hơn. Có ô bản dịch riêng cho Việt/Anh/Trung để xem và sửa.
   Đổi từ khóa hoặc ngôn ngữ tìm sẽ bỏ bản dịch cũ. Giữ nguyên không cần gọi model.
4. Tích cho phép gửi từ khóa/bộ lọc rồi **Tìm video**. Nếu chưa dịch, app tự dịch rồi tìm,
   không cần bấm nút dịch riêng. Dùng bộ lọc ngôn ngữ theo từng truy vấn đã dịch, không theo
   ngôn ngữ hiển thị. Không gửi toàn bộ phụ đề ra tìm kiếm.
5. Kết quả gồm tiêu đề, link, hashtag trong tiêu đề/trích đoạn, nguồn và thời điểm UTC.
   Không tạo số lượt xem/ngày đăng khi nguồn không cung cấp.
6. **AI phân tích kết quả** dịch tiêu đề, giải thích liên quan theo từng nhóm nhỏ.
   Chỉ dùng tiêu đề/trích đoạn; giữ nguyên ID và link, không khẳng định đã xem video.
7. Mở video, sao chép link/hashtag hoặc **Tạo tác vụ từ link** để về quy trình nhận diện
   và tùy chọn xử lý. Không tự tải tất cả kết quả.

Nút mở tab tìm kiếm trước đây đã đổi thành **Tìm ngầm trên nền tảng**: đọc link về bảng,
tự đóng phiên riêng và kiểm tra đã đóng trước khi báo 100%. Xem `42-platform-background.md`.

## Sửa kết quả lệch từ khóa — 2026-12-04

Lỗi thực: tìm `Mỹ phẩm phấn nền` lại nhận video ca nhạc `MỸ MỸ – MỸ MIỀU`.
Bản trước chỉ kiểm tra dạng URL và dùng một ô ngôn ngữ cho cả tìm/phân tích.
Hiện truy vấn chỉ mục đặt cụm từ trong dấu nháy, giữ nguyên từ khóa hoặc dùng bản dịch
đúng lựa chọn; không dùng các biến thể rộng của phiên tìm cũ.

Thêm kiểm tra từ khóa theo tiêu đề/trích đoạn: chuẩn hóa dấu/case, độ phủ nhiều từ/cụm từ,
chữ Hán và ký tự liền kề; một chữ `Mỹ` trùng không đủ. Đây là lọc chữ, không chứng nhận
đã hiểu nội dung video; có thể bỏ sót kết quả dùng từ đồng nghĩa. Không tự lấp bằng video lệch chủ đề.
Lịch sử cũ cũng lọc khi đọc; giữ nguyên file cache và ý tưởng người dùng đã chủ động lưu.

Tìm cả ba ngôn ngữ gọi đủ ba truy vấn cho từng nền tảng, luân phiên kết quả trước khi giới hạn số lượng,
không để ngôn ngữ đầu tiên chiếm hết. Mở tìm trên nền tảng dùng cùng các từ khóa đã dịch.
Hiển thị từ khóa gốc và truy vấn thực dùng trên bảng. Bản dịch gửi về UI trước lượt tìm;
lỗi mạng không bắt dịch lại. Dịch dùng lượt model chung và giải phóng lượt trước request web.

Qwen 3.5 4B thật (21,69 giây trong lượt QA cuối, không phải benchmark chung) dịch trường hợp này thành:
`Mỹ phẩm phấn nền` / `Makeup foundation` / `化妆品粉底`.
Đã kiểm tra cache thực của lần tìm trong ảnh: 1 video ca nhạc bị loại, không sửa/xóa file cache.
UI Windows VI/EN đã kiểm tra với response API mô phỏng ghi rõ TEST DATA;
chưa có API key hợp lệ để khẳng định kết quả tìm live đa nền tảng.

Kiểm chứng bổ sung: lượt ban đầu `logs/search-keywords-regression.txt` 551 Python đạt (115,86 giây);
sau bổ sung giữ bản dịch khi request lỗi, `logs/search-keywords-focused.txt` 66 ca liên quan đạt.
`logs/search-keywords-native.json` ghi bản dịch model thật, truy vấn thực và cache không bị sửa;
ảnh trong thư mục `qa_folder` của report. Ruff check/format 135 file đạt ở lượt source đó. Sau đó đã build EXE 0.5.6.

### Chốt lifecycle worker và hồi quy cuối

Lượt `search-keywords-regression-final.txt` từng treo ở `QWidget.show()` của ca reconnect Key revoked;
không tính lượt đó đạt. Stack native `logs/search-keywords-qt-deadlock.txt` cho thấy GUI giữ GIL
chờ mutex QObject khi polish QComboBox, còn worker destructor giữ mutex và chờ GIL.
Sau task, Worker trả affinity về UI trước finished/deleteLater; không chuyển model/request về UI.
Hai ca lifecycle kiểm tra cả thành công/lỗi và dựng ô chọn đồng thời. Không đổi Qt hoặc lock.

`logs/search-keywords-lifecycle-tests.txt`: 82 ca liên quan đạt. Lượt toàn bộ chốt
`logs/search-keywords-regression-release.txt`: **554 Python đạt, 147,19 giây**.
`logs/search-keywords-worker-repeats.json` ghi các lượt kiểm tra lại reconnect/lifecycle riêng.
Tool lấy stack chỉ nằm trong build/diagnostic-tools, không cài vào runtime hay gói sản phẩm.

Báo lỗi riêng từng nền tảng, giữ kết quả lấy được của các nguồn khác. Khi thiếu kết quả,
có **Tìm ngầm trên nền tảng** (không mở tab ngoài). Không vượt CAPTCHA hay dùng tài khoản trình duyệt cá nhân.
Rednote item có thể là bài ảnh; khả năng tải video vẫn phải qua bước nhận diện.

## Nguồn và giới hạn dữ liệu

Mặc định thử chỉ mục Bing RSS/HTML, lọc chính xác host và định dạng video/item. Khi thiếu
kết quả, thử Google trong phiên headless riêng của Edge/Chrome/Cốc Cốc đã cài. Dùng cơ chế
browser session hiện có; dừng khi gặp xác minh, chỉ dọn PID/profile app tạo.

**Nguồn tìm kiếm / API tùy chọn** nhận Brave Search API key của người dùng.
**Lưu / xóa API key** mã hóa Windows DPAPI vào `.private/content-search.bin`;
để trống rồi Lưu để xóa. Không ghi key vào config.json, query URL hoặc log.
Khi có key, dùng API chính thức với bộ lọc quốc gia/ngôn ngữ/thời gian;
hạn mức/chi phí theo tài khoản dịch vụ. Key không được đóng gói gửi khách.

Thử live ngày 2026-12-04 trên máy QA: Bing không trả link đúng dạng, Google yêu cầu
xác minh ở cả bốn nền tảng. UI phản ánh trạng thái thật, không chèn video mẫu.
Chưa có Brave key hợp lệ để chứng minh tìm live có kết quả. API thật với token kiểm tra
cố ý sai trả HTTP 422 `SUBSCRIPTION_TOKEN_INVALID`; đã có xử lý riêng.
Response success, kết quả một phần và UI được kiểm tra bằng dữ liệu kiểm soát;
không coi đó là chứng minh thu thập live cả bốn nền tảng.

Số hashtag trong ngoặc là số kết quả hiển thị có hashtag, không phải lượt xem, tốc độ tăng
hay chứng nhận đang hot. Bộ lọc thời gian là chỉ mục web, có thể khác ngày đăng.

## Lưu trữ và vận hành

**Lưu ý tưởng** có ghi chú và Chưa làm/Đang làm/Đã làm; chống trùng theo ID video/item
giữa các link chia sẻ. Lưu `ideas.json` ở root, đã loại khỏi Git.
Lịch sử ở `cache/content-research/`, tối đa 100 lần; mở lại ghi rõ chưa làm mới.
Thư viện tách riêng lịch sử, không bị dọn theo giới hạn 100 lần tìm.
Xuất CSV UTF-8 BOM cho Excel, chặn ô bắt đầu bằng dấu công thức.
Xóa ý tưởng không xóa video/tác vụ.

Request/model chạy Worker/QThread, có Dừng và tiến độ từng nền tảng/phần phụ đề.
Đóng cửa sổ đợi thread dừng. AI dùng cùng ResourceGate translate với hàng đợi video.
Offline khóa Tìm/mở link/tạo tác vụ online cả UI lẫn provider; vẫn xem thư viện,
kết quả lưu, sao chép, CSV và model local đã có. UI đổi VI/EN trên widget hiện có.

## Kiểm chứng

- `logs/content-features-regression-final.txt`: 526 Python hai app đạt (117,22 giây).
- Sau bổ sung nhánh HTTP 422 và ba ca tương ứng: `logs/content-tests-focused-final.txt`,
  44 ca đạt sau cả sửa/kiểm tra ngôn ngữ từ khóa. Không cộng các lượt thành số ca độc lập.
- Ruff check/format 132 file và pip check đạt; lock không đổi.
- `logs/content-features-native.json`: Qwen 3.5 4B thật tạo ba phương án từ lời thoại tổng hợp,
  101,15 giây khi đang chạy regression; không phải benchmark chung.
- `logs/content-ui-final.json`: Qt Windows VI/EN, đã xem nền ảnh, nút Khám phá cạnh Tác vụ,
  đề xuất AI, bảng kết quả. Ảnh bảng có dữ liệu mô phỏng ghi rõ DỮ LIỆU KIỂM THỬ.
- `logs/content-ai-research-native.json`: model thật mở rộng từ khóa/dịch tiêu đề. Đã sửa prompt dùng
  tên ngôn ngữ đầy đủ; từ khóa Trung phải có chữ Hán, sai sẽ thử sửa một lần rồi báo lỗi.
- Đã build EXE/ZIP 0.5.6 chứa hai tính năng; xem `14-windows-release.md`.

Nguồn: [Brave Web Search](https://api-dashboard.search.brave.com/api-reference/web/search/get),
[Ollama structured output](https://ollama.com/blog/structured-outputs),
[TikTok Trends](https://ads.tiktok.com/resources/help/article/how-to-use-trends).
