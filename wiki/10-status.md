# Trạng thái dự án

Cập nhật 2026-12-01, giờ Việt Nam. Phiên bản mã nguồn và EXE: **0.3.3**.
Đã sửa hai lỗi hàng đợi, build/kiểm tra và cập nhật EXE chính cùng alias, giữ cấu hình/dữ liệu cũ.
Đã hoàn thiện MVP cho workflow video → phụ đề → chỉnh sửa/xuất lại theo yêu cầu hiện tại.

## Đã có

- Quản lý Key 1.1.2: dùng cùng ảnh nền `bg.png`, phủ kín giữ tỉ lệ và lớp tối, bảng bán trong suốt;
  hộp thoại/lịch/popup nền tối đặc. EXE chính đã build/cập nhật, giữ nguyên file kết nối DPAPI và dữ liệu.
  Kiểm tra UI VI/EN, resize và editor bằng dữ liệu giả; không gọi Google hoặc sửa Key khách trong QA.
- 0.3.3: sửa Đóng hẳn hủy cả tác vụ xử lý và edit/export, giữ revision cũ khi hủy.
  Chạy tiếp trong lúc luồng cũ cleanup được giữ ở queued và chỉ chạy sau khi luồng cũ kết thúc,
  không bị chuyển nhầm sang failed. Thêm ba ca regression bằng worker Qt thật; 16 test hàng đợi đạt.
- 0.3.3: xử lý Edge-TTS ngắt kết nối 1006 với tối đa 30 lần thử, giãn request và chờ 1/2/5 giây;
  khi chưa có audio thử metadata WordBoundary với cùng giọng/nội dung, khôi phục nhịp nghỉ theo dấu câu.
  Thông báo VI/EN khi chờ thử lại, lỗi chỉ rõ nhóm và cache đã giữ. Không retry lỗi kết thúc bình thường mà không có audio;
  không cache audio dở dang hoặc tự chuyển sang giọng khác. Đã tạo WAV thật Hoài My/Nam Minh bằng câu mẫu tự soạn.
  Chưa chạy lại toàn bộ 110 nhóm phụ đề khách; đã có trong EXE. Xem [17-narration.md](17-narration.md).
- Source 0.3.3: cửa sổ Bản quyền nạp lại Key đã lưu, mặc định ẩn và có Hiện Key;
  xác thực xong vẫn giữ Key trong ô. Luồng Xóa Key → nhập mới → Lưu Key → Kiểm tra / cập nhật hạn.
  Lưu/xóa chạy nền, hoạt động offline và lưu DPAPI; lưu không tự cấp quyền.
  Kiểm tra lần đầu kích hoạt Key đã lưu, các lần sau validate; mở app tiếp tục tự kiểm tra như trước.
  Xóa gỡ Key/token khỏi ứng dụng và khóa xử lý; giữ proof thiết bị mã hóa để nhập lại Key cũ không bị lỗi gắn máy.
  Xóa không giải phóng binding Google hoặc bỏ qua lease/chữ ký. Đã có trong EXE 0.3.3.
- **Chạy nền nhiều video (F24):** hàng đợi theo dây chuyền tài nguyên (tải 2; nhận dạng, dịch, giọng đọc, xuất 1),
  tối đa 3 video cùng lúc; nút Tác vụ (n) + hộp kéo thả ưu tiên, tạm dừng/chạy tiếp/xóa; Thêm video khác khi đang
  chạy; Lịch sử mở tác vụ đang chạy thấy tiến độ trực tiếp. Đóng cửa sổ hỏi Thu nhỏ xuống khay / Đóng hẳn / Hủy;
  tác vụ dở lưu `cache/queue.json`, lần mở sau hiện tạm dừng để chạy tiếp từ checkpoint. 166 test đạt, smoke app đạt.
  Chưa đo nhiều video thật cùng lúc; EXE 0.3.3 đã build/kiểm tra. Xem [22-background-queue.md](22-background-queue.md).
- Tối ưu giọng đọc Edge: thử lại nhanh (30 lần, ≤ 79 giây chờ/nhóm), tạo trước 2 nhóm song song rồi ghép đúng thứ tự,
  log gọn (không ghi từng lần thử lại). Đo thật 30 nhóm câu mẫu: 30/30 trong 259 giây dù ~74% request bị Microsoft
  ngắt (1006). 154 test đạt. Lỗi gốc ở dịch vụ giọng Việt của Microsoft; không loại bỏ được hoàn toàn.
- Giọng đọc Edge: video "chỉ có phụ đề" do xuất giọng dừng ở nhóm 26/110 (lỗi 1006 phía Microsoft với giọng Việt,
  ~40–70% mỗi lần gửi) nên giữ revision cũ. Tăng lên 16 lần thử/nhóm có backoff (≤ ~4,5 phút, hủy được); câu mẫu thật
  12/12 (trước 8/12). Xuất từ cache xác nhận MP4 có giọng đúng thời điểm. Trang kết quả cảnh báo khi video đang xem
  chưa có giọng. 149 test đạt. Chưa chạy lại 110 nhóm của khách. Xem [17-narration.md](17-narration.md).
- Ảnh nền cửa sổ chính từ `bg.png` (phủ kín, giữ tỉ lệ, lớp tối mỏng); khung bán trong suốt,
  hộp thoại/popup nền đặc. Đã kiểm tra ảnh trong EXE 0.3.3. Xem [18-branding.md](18-branding.md).
- Trạng thái mạng dạng chấm cạnh Video.O.T: xanh không chữ khi online; đỏ kèm "Không có kết nối
  Internet. Vui lòng kiểm tra lại…" khi mất mạng; vàng khi đang kiểm tra/chưa xác thực bản quyền online.
  Bỏ nút Kiểm tra kết nối ở cửa sổ chính và hộp Bản quyền (tự kiểm tra 15 giây/khi Windows đổi mạng,
  bấm chấm để kiểm tra ngay). Cài đặt AI chỉ hiện chấm khi không online. Xem [21-offline-network.md](21-offline-network.md).
- 0.3.2: theo dõi Internet bằng Windows/Qt và HTTPS bất đồng bộ; thông báo VI/EN và khóa
  link video, tải model, giọng Edge khi offline hoặc chưa kiểm tra bản quyền online xong.
  Chặn lại tại provider/backend, hủy tác vụ Internet khi mất kết nối; không chỉ ẩn nút.
  Video local, cache Whisper đầy đủ, Ollama loopback và giọng Windows vẫn hoạt động theo giấy phép offline.
  Có mạng lại phải xác thực Key trước khi mở tính năng online. Xem [21-offline-network.md](21-offline-network.md).
- Ứng dụng chủ sở hữu riêng ở `ungdungquanlykey`: bảng 9 cột, tìm kiếm/lọc/phân trang,
  tạo Key, sửa khách hàng/ngày/gói/ghi chú, khóa/mở/thu hồi và đặt lại thiết bị theo lease cũ.
  VI/EN, tác vụ mạng nền, settings DPAPI; không cần license hoặc model AI để chạy ứng dụng quản lý.
  Code.gs bổ sung API quản trị HMAC-SHA256 với ADMIN_SECRET riêng, nonce/thời gian và revision chống ghi đè dữ liệu cũ.
  Đã đọc được 2 dòng trên Google thật và kiểm tra Key bằng API danh sách legacy.
  Cần deploy API v3 để Lưu/chống trùng tên; chưa ghi/sửa dữ liệu khách thật trong kiểm thử.
  Xem [20-key-manager.md](20-key-manager.md).
- Quản lý 1.1.0: Gen Key kiểm tra trùng toàn bảng và kiểm tra lại trong lock lúc Lưu;
  cấp được Key cho dòng khách đang trống Key, không đổi Key đã cấp. Lịch chọn ngày C/D,
  thời gian E tự tính số ngày gồm cả hai ngày; tùy chọn vĩnh viễn, kiểm tra ngày sai/năm ngoài 1970–2200.
  Cần cập nhật Code.gs và deploy phiên bản mới để có hai thao tác API bổ sung.
- Quản lý 1.1.1: sửa Gen bị `invalid` trên deployment cũ: sinh Key cục bộ ngay, kiểm tra trùng bằng
  API list qua tất cả trang và giữ Key khi mạng lỗi. Tên tự do, chỉ kiểm tra trùng tên trong ScriptLock;
  trạng thái trống báo riêng. Lưu yêu cầu API quản trị v3, có hướng dẫn cập nhật thay vì đổ lỗi tên.
  Đã đọc Google thật được 2 dòng và đối chiếu Key trên deployment legacy; chưa ghi/sửa dữ liệu khách thật.
  Đã đồng bộ URL hoạt động từ profile source sang EXE, giữ mã quản trị/ngôn ngữ.
- Bản quyền serverless: Google Sheets + Apps Script ký RS256, UI VI/EN kích hoạt/kiểm tra/hủy kích hoạt,
  một thiết bị, DPAPI lưu credentials và giấy phép offline mặc định 72 giờ, không vượt ngày kết thúc.
  Giữ nguyên 9 cột; C/D/E/H do chủ sở hữu nhập, API chỉ gắn thiết bị vào G.
  Gia hạn/khóa/thu hồi bằng Sheet không cần cập nhật app. Chuyển thiết bị chờ lease cũ hết hạn.
  Source/build từ 0.3.1 bắt buộc Key; cấu hình công khai đã có URL từ ứng dụng quản lý trên máy.
  Mỗi lần mở đều qua kiểm tra: online hợp lệ tự vào; lỗi/hết hạn/khóa/thu hồi báo trước khi dựng màn hình xử lý.
  Mất mạng chỉ cho xác nhận tiếp tục bằng giấy phép offline còn hạn; không vượt ngày kết thúc bản quyền.
  **Người dùng đã cung cấp ảnh kích hoạt Key thật thành công** (bản quyền hợp lệ, đã xác thực online).
  Kiểm thử tự động không tự kích hoạt/thay đổi Key khách thật; đã đọc được API quản trị Google.
  Xem [19-licensing.md](19-licensing.md) và hướng dẫn trong `license-server/README.md`.
- Thương hiệu **Video.O.T**, logo từ `logo.png`: header, icon cửa sổ/thanh tác vụ, icon và thông tin sản phẩm EXE.
  Giữ namespace QSettings cũ để không mất lựa chọn ngôn ngữ; giữ cấu trúc dữ liệu và tên package nội bộ.
- Nguồn URL hoặc file local; tự nhận diện sau debounce, metadata nền, token bỏ kết quả link cũ.
- Ba chế độ; ngôn ngữ đích VI/EN/JA/KO/ZH; chọn Whisper/model dịch và chất lượng tải.
- FFmpeg merge video/audio riêng; Deno đi kèm dependency/bundle cho extractor YouTube.
- Sidebar 7 bước, tiến độ thật, skipped/failed/cancelled; hủy FFmpeg và request dịch đang chờ.
- Whisper base CPU/int8, model cache; Ollama local, tắt thinking cho tác vụ dịch, timeout/retry/validate ID.
- Tự mở dịch vụ Ollama local đã cài khi cần; tìm các model dịch có sẵn, không tự tải LLM.
- AI Settings: hướng dẫn VI/EN, khởi động Ollama, kiểm tra model đã cài/đang nạp,
  tải và nạp model dịch; kiểm tra/tải Whisper. Thao tác chạy nền, có dừng, lưu model mặc định.
  Validate/lưu config atomically, giữ trường cấu hình chưa dùng.
- Cài đặt AI có nhóm model dự kiến: Hy-MT3 1.8B, NLLB 600M, M2M100 418M. Mỗi dòng có nút **i**
  (mô tả, định dạng, giấy phép, nguồn, commit ghim, dung lượng, nơi lưu), **Kiểm tra** (chỉ đọc cache,
  không dùng mạng) và **Tải xuống** (hỏi xác nhận kèm dung lượng/giấy phép, cần Internet, kiểm tra ổ trống,
  tiến độ %, Dừng). Tải vào cache Hugging Face chung, ghim commit và đối chiếu kích thước từng file.
  Nguồn: Hy-MT3 GGUF Q4_K_M chính thức của Tencent (Apache-2.0); NLLB và M2M100 là bản CTranslate2 int8
  do cộng đồng chuyển đổi (CC-BY-NC-4.0 cấm thương mại / MIT). Vẫn **chưa dùng để dịch, chưa cho chọn**
  (F19B). Mã ở `providers/translation_catalog.py`, `ui/catalog_models.py`.
  Nội dung cài đặt có thanh cuộn để dùng trên màn hình thấp.
- Dịch dùng JSON schema, chia nhóm nhỏ khi model lặp token hoặc trả sai định dạng;
  checkpoint từng nhóm đã hoàn thành, lỗi giữ thông báo gốc của Ollama.
- Player Qt có phát/tạm dừng/seek, caption từ bảng sửa; nhả source khi đóng.
- Editor sửa/thêm/xóa dòng, validate thời gian/nội dung, xuất SRT, tái xuất MP4 không chạy lại AI.
- Draft tự lưu và mở lại từ history; checkpoint tiếp tục sau lỗi, dùng lại các stage đã có dữ liệu hợp lệ.
- SRT/JSON/MP4 theo revision, manifest chuyển sang revision mới sau khi file đã có; giữ bản cũ khi lỗi.
- Cách gắn phụ đề: chữ trực tiếp ở dải dưới hình (mặc định job mới), chữ đè lên video với nền đen
  bán trong suốt theo thời gian cue, hoặc track bật/tắt. Có thể đổi cách xuất ở editor và xuất lại không gọi AI.
  Manifest cũ thiếu `subtitle_style` giữ chế độ `soft`; không đổi ngầm file cũ.
- Manifest có created_at/stage/timings; History mở job cũ kể cả chưa hoàn thành.
- VI/EN giữ widget, dữ liệu, tiến độ và lựa chọn; language preference qua QSettings.
- Âm thanh & giọng đọc: tắt/giảm tiếng gốc, đọc phụ đề bằng giọng nam/nữ; chọn Edge online có opt-in
  hoặc giọng Windows offline đã cài; nghe thử, tốc độ/cao độ/khoảng nghỉ, ghép theo timeline và cache từng câu.
  Xuất lại không chạy ASR/dịch; lưu narration WAV và audio options trong revision/manifest.
  Player trong app dùng bản xuất có âm thanh mới, không phát nhầm audio gốc.
- Lockfile Windows/Python 3.12, script setup/build, bản portable có hướng dẫn và notices.
- Nút **Nền tảng** (header, cạnh Bản quyền): đăng bán tự động lên TikTok, Facebook Fanpage
  (Meta Business Suite) hoặc trang cá nhân. Chuẩn bị caption/hashtag VI/EN, lưu `publish/<nền tảng>.txt`
  trong thư mục tác vụ, sao chép clipboard, mở thư mục MP4 và trang đăng trên trình duyệt mặc định.
  Người dùng tự tải video lên và bấm Đăng/Lên lịch; app không đăng nhập hay gửi dữ liệu. Mã ở
  `services/publishing.py`, `ui/publish_dialog.py`. Chưa có API đăng/lên lịch tự động (F23B).
  Đã nối đủ: nút **Đăng lên nền tảng** ở bước 07 (bật khi có MP4), nút header và bước 07 khóa khi đang
  xử lý; dialog giữ bản sửa riêng từng nền tảng, mất mạng thì khóa "Mở trang đăng" nhưng vẫn sao chép/mở thư mục.

## Kiểm chứng

- Quản lý Key 1.1.2: **23 test đạt** (17 quản lý + 6 nền ảnh dùng chung), lint/format đạt.
  Smoke EXE VI/EN/nền ảnh/bảng 9 cột đạt, 0 request; 6 module PYZ khớp source, asset PNG khớp bg.png gốc,
  Code.gs đóng gói giữ nguyên. Cập nhật `UngdungQuanLyKey/dist/QuanLyKey/QuanLyKey.exe`, metadata 1.1.2,
  settings mã hóa đối chiếu byte trước/sau không thay đổi. Báo cáo `logs/key-manager-packaged-smoke-1.1.2.json`.
- Sau sửa hàng đợi ngày 2026-12-01: **187 test Python đạt**, 106,48 giây;
  lint/format đạt (80 file), Apps Script 25 test đạt ở lượt rà soát cùng mã server.
  Ba ca mới kiểm tra hủy edit queued/running không đổi manifest đã lưu và resume ngay trong failure signal,
  chạy tiếp đúng checkpoint, chỉ tải một lần. Đã build 0.3.3 trong thư mục release riêng, không xóa dữ liệu cũ.
  EXE chính và alias đã cập nhật; 26 module PYZ khớp mã nguồn, asset nền khớp bg.png, runtime MSVC giữ 14.51.36247.0.
  Smoke EXE đạt nền ảnh/hàng đợi/catalog, bản quyền bắt buộc, decoder/Whisper cache/Windows voice/FFmpeg/Deno;
  mở bình thường bằng profile mới hiện cửa sổ Bản quyền trước MainWindow. Không tự kích hoạt Key khách thật.
  Báo cáo `logs/packaged-smoke-0.3.3.json`, `logs/native-license-startup-0.3.3.json`, `dist/VideoAIStudio/BUILD_INFO.json`.
  Lint/format và pip check đạt. Chưa nghiệm thu máy Windows sạch khác hoặc nhiều video với toàn bộ model thật.
- Rà soát nâng cấp ngày 2026-12-01: `pytest code/tests UngdungQuanLyKey/tests -q` **184 passed**, 96,64 giây;
  Apps Script **25 passed**; ruff check/format đạt (80 file). Phạm vi gồm hàng đợi/chạy nền, giọng song song,
  trạng thái mạng mới, nền ảnh, catalog tải model và chuẩn bị đăng nền tảng. Chưa build, không gửi dữ liệu khách.
  Tái hiện thêm hai lỗi hàng đợi ngoài suite: (1) `JobManager.shutdown` chỉ hủy `kind=run`, bỏ qua export `kind=edit`,
  làm Đóng hẳn chờ đến khi export tự xong; (2) resume sau failure nhưng trước thread-finished đặt lại queued rồi bị
  callback thread-finished đổi thành failed. Script `build/review_queue_edges.py`, báo cáo `logs/upgrade-review-queue.json`.
  Chưa sửa mã sản phẩm trong đợt rà soát này; hai điểm còn mở ở F24, cần xử lý trước build.
- Edge 1006, source 0.3.3: thử thật ban đầu cả hai giọng Việt lỗi với câu mẫu trong khi giọng Anh hoạt động;
  thử đối chiếu metadata cho kết quả thất thường. Provider mới tạo WAV 24 kHz mono PCM16 cho Hoài My 4,839 giây,
  Nam Minh 4,911 giây, biên độ không trống, cả hai phục hồi ở lần thứ hai. Chỉ gửi câu mẫu tự tạo, không gửi phụ đề khách.
  Báo cáo: `logs/edge-service-033.json`, `logs/edge-ab-033.json`, `logs/edge-recovery-live-033.json`.
  Các ca kiểm thử kiểm soát bao gồm retry/cancel, audio dở dang, giới hạn nhịp request, metadata câu/từ,
  bảo toàn cache và hiển thị tiến độ thử lại trong hộp thoại nghe thử. Không khẳng định dịch vụ đã ổn định mọi request.
- F19A kiểm tra/tải model dịch dự kiến: **9 test** trong `code/tests/test_translation_catalog.py` đạt
  (commit 40 ký tự, giấy phép, đủ khóa VI/EN, cache thiếu/cắt cụt/khác commit, bỏ qua file đã có,
  tiến độ tăng dần, offline, thiếu dung lượng, hủy giữa file, lỗi hub; UI i/Kiểm tra/Tải xuống có xác nhận,
  offline khóa tải nhưng giữ Kiểm tra/i). Toàn bộ `code/tests` lúc chạy: 134 test đạt; ruff check/format đạt.
  Kiểm tra thật với Hugging Face: kích thước mọi file (gồm file lớn) tại commit ghim khớp danh mục;
  tải thật file nhỏ (LICENSE/config) của cả ba repo qua hàm của app vào cache tạm, Kiểm tra nhận đủ.
  **Chưa tải trọn** model lớn (0,5–1,35 GB) và chưa nạp/chạy dịch thử bằng các model này.
- F23A đăng bán tự động: **10 test** trong `code/tests/test_publishing.py` đạt (tách/chuẩn hóa hashtag,
  lưu/đọc caption atomically, chọn MP4 xuất hoặc video gốc, đủ khóa VI/EN, dialog sao chép/lưu/mở URL
  qua hàm giả, không có video thì khóa nút, nút ở cửa sổ chính đổi chữ VI/EN và mở dialog).
  Toàn bộ `code/tests` lúc chạy: 116 test đạt; ruff check/format đạt. Ảnh offscreen xác nhận vị trí nút
  và bố cục dialog. Chưa mở thật trang TikTok/Meta Business Suite/Facebook trong trình duyệt.
- Chấm mạng + hoàn thiện Nền tảng: **8 test** trong `code/tests/test_network_status.py` đạt (4 trạng thái
  màu/chữ, bấm chấm kiểm tra lại, ẩn khi online ở Cài đặt AI, không còn nút/khóa `network.retry`, đổi VI/EN tại chỗ,
  nút bước 07 theo kết quả/đang xử lý, dialog offline, giữ bản sửa theo nền tảng, hộp Bản quyền offline không gửi request).
  Toàn bộ `code/tests`: **142 test đạt**; ruff check/format đạt. Ảnh offscreen xác nhận chấm xanh cạnh Video.O.T,
  dòng đỏ một hàng khi offline, nút bước 07 và hộp Bản quyền. Ba URL trang đăng trả HTTP 200
  (Meta Business Suite chuyển qua đăng nhập rồi về trang soạn bài); chưa đăng thử bằng tài khoản thật.
- Source 0.3.3: **123 test Python đạt**, lint/format đạt. Thêm 9 ca kiểm thử lưu Key, khôi phục qua lần mở lại,
  giữ proof, lỗi ghi đĩa, thay Key offline, trạng thái bị khóa/thu hồi/hết hạn và UI VI/EN hiện/ẩn Key.
  Ảnh UI và báo cáo `logs/saved-key-ui-0.3.3.json` xác minh DPAPI không lưu Key dạng rõ,
  ô Key còn nguyên sau xác thực, nút Xóa/Lưu đúng trạng thái. Chỉ dùng Key giả trong thư mục tạm.
  Chưa build/publish EXE 0.3.3 theo yêu cầu; không đổi cache bản quyền, cấu hình hay dữ liệu thật.
- 0.3.2: **114 test Python + 25 test JavaScript đạt**, gồm 13 test mới cho chính sách mạng, UI offline, cache Whisper,
  chặn provider và tái xác thực khi nối lại. Monitor Windows + HTTPS thật xác định online;
  Whisper base CPU đọc file im lặng/VAD thật trong chế độ offline, không gọi fallback tokenizer online.
  Đã kiểm tra trạng thái UI VI/EN, nút URL/giọng Edge/tải model bị khóa và nút local còn dùng được.
  Mất mạng được mô phỏng trong tiến trình kiểm thử, chưa ngắt card mạng của máy người dùng.
  EXE 0.3.2 chính và alias đã cập nhật; config/output/cache/model/draft được giữ nguyên.
  Kiểm tra 16 module đóng gói khớp source, bản quyền bắt buộc, cửa sổ kích hoạt khi mở thật,
  smoke decoder/Whisper cache/giọng Windows/FFmpeg/Deno đều đạt; lint/format/pip check đạt.
- Quản lý 1.1.1: **101 test Python + 25 test JavaScript đạt**, gồm 17 test quản lý và 16 test API quản trị.
  Đã tái hiện trên Google: list trả 2 dòng nhưng generate_key legacy trả invalid. Luồng Gen mới sinh Key ngay,
  đọc tất cả trang list, giữ Key khi lỗi mạng và không cần tên/ngày/trạng thái. Thử nút Gen với Google thật thành công,
  không Lưu hay sửa khách. Ô trạng thái trống báo riêng và chỉ chặn Lưu. Tên tự do, chống trùng dưới lock.
  EXE 1.1.1 chính đã cập nhật, kiểm tra PYZ/Code.gs/metadata và smoke VI/EN đạt, giữ settings đã đồng bộ URL hoạt động.
  Server hiện vẫn legacy; cần dán Code.gs mới và deploy phiên bản mới trước khi Lưu bằng ứng dụng 1.1.1.
- Video.O.T 0.3.1: **96 test Python + 22 test JavaScript đạt**, gồm 23 test bản quyền.
  Có kiểm tra startup bắt buộc policy kể cả chạy source, từ chối bản frozen không bật policy,
  chặn cache trước lượt xác thực, báo hết hạn/khóa/thu hồi/chưa tới ngày/sai máy, tự vào khi hợp lệ,
  offline xác nhận và đóng trước request không gửi ngầm. UI VI/EN đã chụp/kiểm tra.
  EXE chính và alias đã cập nhật, policy trong PYZ bật thật; mở EXE bình thường với profile trống
  chỉ hiện Bản quyền, không mở MainWindow, đóng thoát sạch. Smoke decoder/FFmpeg/Deno, Whisper cache
  và giọng Windows offline đạt; giữ MSVC 14.51.36247.0, config/output/draft. Chưa xác minh kích hoạt Google thực.
- Quản lý 1.1.0: **86 test Python và 22 test JavaScript đạt**, gồm 12 test quản lý và 13 test API quản trị.
  Có ép trùng Key, tranh chấp khi lưu, cấp Key dòng trống, từ chối đổi Key đã cấp hoặc ghi đè dòng đã di chuyển,
  tự tính ngày nhuận/vĩnh viễn, năm sai và lịch mở tháng hiện tại. Lint/format đạt.
  EXE chính đã cập nhật 1.1.0, giữ settings; smoke từ thư mục tạm đạt, archive có editor/lịch mới và Code.gs khớp nguồn.
  Chưa triển khai/test hai thao tác mới trên Google; chủ sở hữu cần sao chép Code.gs mới và deploy phiên bản mới.
- Ứng dụng quản lý 1.0.0: **83 test Python đạt** khi chạy chung 74 test Video.O.T và 9 test quản lý,
  **17 test JavaScript đạt** gồm 9 test license và 8 test API quản trị; lint/format đạt cho cả hai thư mục.
  Kiểm tra UI giữ dữ liệu sau lỗi mạng, thao tác mạng chạy ngoài main thread, VI/EN, trường gói tùy chỉnh,
  chữ ký JS/Python, xung đột revision, replay, reset theo lease và DPAPI Windows.
  EXE: `ungdungquanlykey/dist/QuanLyKey/QuanLyKey.exe`. Smoke từ thư mục tạm đạt UI 9 cột,
  VI/EN, icon, đọc cấu hình DPAPI và mở không cần license; xác minh mã API đi kèm khớp Code.gs hiện tại.
  Không đóng gói khóa RSA ký khách hàng; giữ cấu hình riêng khi cập nhật bản EXE.
  Chưa kiểm chứng đọc/ghi bảng Google thật vì còn cấu hình Web App.
- Bản 0.3.0: **74 test Python + 9 test JavaScript đạt**, lint/format và `pip check` đạt.
  Token được ký bởi Code.gs trong Node và xác minh bằng Python; kiểm tra DPAPI Windows thật,
  hạn offline, thu hồi, Key trùng, ngày nhập tay, chờ chuyển máy, backend và UI chạy nền.
  Đây là kiểm thử local; chưa có deployment Google thực hoặc kết nối Sheet thật.
  Đã build bản xem trước chủ sở hữu tại `dist/release-20261130-182003-8171e4/VideoAIStudio/Video.O.T.exe`;
  smoke từ thư mục tạm đạt decoder/FFmpeg/Deno, Whisper đã cache và giọng Windows offline thật.
  Bản xem trước hiển thị chế độ phát triển, chưa bật khóa thương mại. Giữ bản portable cũ cùng dữ liệu.
- Bản 0.2.1: **10 test workflow/UI đạt**, lint/format đạt; kiểm tra ảnh VI/EN, logo PNG giữ nguyên,
  icon ICO đủ 16/24/32/48/64/128/256 px và tên cửa sổ/header đúng **Video.O.T**.
  Đã kiểm tra icon/metadata nhúng trong EXE, cập nhật bản chính và alias tên cũ; smoke từ thư mục tạm
  đạt tên/icon và decoder/FFmpeg/Deno. Config/dữ liệu và DLL hiện có được giữ nguyên.
- Bản 0.2.0: **61 test đạt**, gồm PCM/spectrum thật xác nhận mute/volume/mix/replace, timing,
  cache/resume/rollback, chặn online chưa consent, hủy request đang chờ, UI/VI-EN và preview audio mới.
  Đã tạo mẫu Hoài My/Nam Minh online, Zira/David offline; video mẫu 14 giây với giọng đọc thật cho cả nam/nữ.
  Giọng offline trên máy phát triển hiện chỉ có tiếng Anh; chưa có giọng Việt offline phù hợp.
  EXE 0.2.0 đã cập nhật, giữ config/output/draft; smoke từ thư mục tạm đạt decoder/FFmpeg/Deno,
  import Edge và tạo giọng Windows offline thật. 19 test model/UI audio chạy lại đạt sau chỉnh bố cục cuối.
- Bản 0.1.3: **51 test đạt**, lint/format đạt. Test video thật xác nhận pixel chữ Việt, dải nền dưới hình,
  overlay bán trong suốt chỉ khi cue hoạt động, xuất lại sau sửa và giữ source/revision khi lỗi.
  UI đổi kiểu xuất VI/EN không dựng lại widget và không gọi lại AI; kiểm tra tương thích manifest cũ.
  Đã xuất hai bản thực 110 dòng, kiểm tra ảnh chữ Việt và giữ source/manifest gốc;
  EXE 0.1.3 đã build/cập nhật và smoke UI/decoder/FFmpeg/Deno đạt. Chi tiết ở `16-visible-subtitles.md`.
- Bản 0.1.2: **12 test model/UI đạt**, lint/format đạt; xác minh widget và ảnh VI/EN cho ba model
  dự kiến, ghi chú chưa hỗ trợ, không có nút chọn/tải/nạp. Các kiểm chứng đầy đủ 0.1.1 được giữ bên dưới.
  EXE 0.1.2 đã cập nhật và smoke UI/decoder/FFmpeg/Deno từ thư mục tạm đạt; giữ cấu hình/dữ liệu cá nhân.
- **46 test đạt**: parser/domain/SRT, schema/ID, mode/preflight, UI, draft/history, resume,
  decoder thật, HTTP/DASH/merge/MP4, revision rollback và hủy request HTTP dịch.
- Lint, format và biên dịch Python đã kiểm tra; dependency `pip check` không lỗi.
- Đã chạy backend từ file local và từ URL HTTP với Whisper/Ollama thật.
- Đã chạy UI đầy đủ qua nhận diện → AI thật → MP4 → player → sửa → xuất lại → history.
  Clip tự tạo bằng Windows SAPI, dài 18,56 giây. Không phải ghi âm giọng tự nhiên.
- Đã đọc/tải YouTube công khai Big Buck Bunny 480p, ghép hình/tiếng, kiểm tra bằng PyAV.
- Bản EXE đã chạy từ working directory khác, smoke decoder/FFmpeg/Deno và load Whisper cache đạt.
- Đã sửa lỗi PyAV 19 không tương thích faster-whisper 1.2.1 bằng dependency pin, có regression test.
- Đã tái hiện HTTP 500 `prediction aborted, token repeat limit reached`; khôi phục tác vụ thực
  110 dòng bằng video/transcript cũ. MP4 H.264/AAC/mov_text dài 141,572 giây, đủ 110 cue.
- Đã thử các nút kiểm tra/khởi động/tải Ollama với Qwen3.5 4B đã cài, kiểm tra/tải Whisper base đã cache.
  Tải mới hoàn toàn model lớn và các phần cứng khác vẫn cần kiểm chứng thêm.

Số đo và bằng chứng: [13-validation.md](13-validation.md), [15-ai-models-and-recovery.md](15-ai-models-and-recovery.md).
Hướng dẫn binary: [14-windows-release.md](14-windows-release.md).

## Tài nguyên trên máy

Python 3.12.4 x64; PySide6 6.12.0; faster-whisper 1.2.1; PyAV 18.1.1;
yt-dlp 2026.11.23; Deno 2.9.8; Whisper base đã cache; Qwen3.5 4B đã có trong Ollama.
Config local chọn Qwen3.5 4B. Ollama đã khởi động trên endpoint loopback, không cài startup tự động cho Windows.
Edge-TTS 7.4.1; cryptography 50.0.2; lockfile hiện chốt 68 distribution, giữ các pin nền.

Bundle: `dist/VideoAIStudio/Video.O.T.exe`. Dữ liệu bản source ở gốc workspace,
bản portable dùng thư mục cạnh EXE. Không đóng gói cache/video kiểm tra hoặc model vào bundle.

## Giới hạn còn lại

Chưa có Piper, voice cloning/lip-sync, live translation, timeline đồ họa, queue nhiều job, online translation fallback,
cookie/login UI hoặc playlist. Chưa đánh giá WER/độ chính xác trên tập giọng tự nhiên,
chưa kiểm tra máy Windows sạch khác hay mọi website/codec. Chất lượng tải phụ thuộc định dạng nguồn cung cấp.
Resume theo stage và nhóm dịch đã hoàn thành; nhóm đang xử lý chưa hoàn thành có thể cần dịch lại.
Hủy tải Whisper là cooperative, có thể phải chờ kết nối hoặc khối dữ liệu hiện tại kết thúc.

Đây là các phần mở rộng/kiểm chứng tiếp theo, không phải chức năng đang giả lập trong UI.
