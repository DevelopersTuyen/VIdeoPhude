# Backlog triển khai

- [x] F89H (local 2026-12-16): tinh gọn Tạo video thành ba bước; một nút chính theo trạng thái,
  menu dự án, phần kỹ thuật/thủ công thu gọn, ảnh và hoạt hình tạo liền đến preview,
  cập nhật/duyệt rõ ràng và tiếp tục cảnh đã lưu. Sửa mở lại làm đổi âm thanh hồ sơ ngoài ý muốn.
  Native VI/EN/800×600 và preview 3D thật đã xem; hướng dẫn `70-creation-simple-ui.md`,
  kiểm chứng chốt `13-validation.md`. Không build product trong đợt này.
  Chốt mã kết hợp trước Git: 1241 test đạt; Ruff/format 265 file đạt.

- [x] F91A (local 2026-12-16, chưa build): nối chức năng theo loại nội dung, kéo thả, “Làm tiếp”, Shorts tự động,
  đăng nhiều video cách giờ, sửa 6 lỗi của bốn cách tạo. 18 test mới, hồi quy 1217 test; AI thật local đạt trên video thử.
  Hướng dẫn `69-linked-functions.md`.
- [ ] F91B: AI đạo diễn cho màn Ý tưởng (mẫu/giọng/nhạc/độ dài), ảnh + nhạc không lời, hàng loạt chọn cách xử lý
  theo từng video, kế hoạch AI để duyệt trước khi chạy, nhớ thói quen theo kênh, tự kiểm tra thành phẩm.

- [x] F89G (local 2026-12-16, chưa build): hồ sơ bộ phim/nhân vật dùng chung, preset Vịt Báo–Heo Lươn–Chó Khịa,
  tạo tập đánh số/lưu nháp và snapshot riêng, áp dụng rõ ràng vào tập cũ, AI nhận hồ sơ và số tập.
  Kịch bản có mốc nhận tên riêng, bỏ nhãn trước lời, ánh xạ đúng động tác; UI/nhãn 2D theo tên, VI/EN,
  tương thích dự án/hash duyệt cũ. 16 test mới và 1216 test hồi quy đạt; Ruff/format 260 file đạt.
  Native VI/EN/800×600, plan 60 giây offline và nhãn 2D binary thật đạt; kiểm chứng chốt ở `13-validation.md`.
  Hướng dẫn `68-series-and-character-profiles.md`; voice theo vai/diễn xuất/lip-sync và sinh nhân vật tự do còn mở.

- [x] F89F (local 2026-12-16, chưa build): thư viện chung 30 mẫu có 3 mẫu nhân vật 2D và 3 mẫu 3D,
  xem GIF dựng thật, chọn mẫu đổi đúng backend. Thêm bối cảnh 2D và Blender 4.5.3 cài riêng/SHA/smoke,
  renderer 3D dữ liệu JSON, động tác/đạo cụ/cảnh cache, worker/cancel/VI–EN. Video 3D offline có giọng/phụ đề
  đúng 10 giây/300 frame; sửa AAC priming ở ghép cảnh, giữ revision/cảnh đã dựng. Hướng dẫn `67-animated-template-library.md`;
  kiểm chứng chốt `13-validation.md`. Chưa tạo nhân vật/diễn xuất tùy ý hoặc khớp khẩu hình.
  Hồi quy 1194 test và nhóm chốt 85 test đạt; Ruff/format 256 file đạt.

- [x] F89E (local 2026-12-16, chưa build): mở rộng 5→24 mẫu/7 nhóm; tìm không dấu, lọc/đếm,
  mô tả và thumbnail dựng thật qua worker/cache. Bố cục mới hỗ trợ 3 tỉ lệ và 5 kiểu chuyển động;
  chừa vùng phụ đề, giữ revision/ID cũ và đổi VI/EN tại chỗ. Hồi quy 1172 test, nhóm chốt 73 test đạt;
  kiểm chứng ở `13-validation.md`;
  hướng dẫn `65-template-library.md`.

- [-] F89C (local 2026-12-15, chưa build): đã có model tạo ảnh local riêng, cài CPU/Vulkan,
  gallery bố cục (đã mở rộng 24 mẫu theo F89E), tự kịch bản→mô tả→ảnh, tạo lại một cảnh/cache/tiếp tục và thời lượng cảnh.
  Đã chạy model/giọng/video thật không ảnh đầu vào. Bài 6 cảnh xúc xích đúng 30 giây về kỹ thuật,
  **chưa đạt giữ nhân vật và chưa phải hoạt hình**. Không coi đây là hoàn thành yêu cầu 2D/3D.
  Xem `63-local-images-and-templates.md`.
- [-] F89D — ưu tiên theo chỉnh lại của người dùng: nhân vật thực sự cử động trong cảnh 2D/3D,
  giữ cast/ngoại hình, hành động theo kịch bản. Đã nối bộ hoạt hình 2D Vịt–Heo–Chó vào UI/pipeline:
  kịch bản có mốc đọc trực tiếp; ý tưởng dùng AI local chọn enum và đối chiếu hành động rõ ràng,
  sửa từng động tác/cảnh, preview tự dựng nhưng không tự duyệt, giữ checkpoint/VI–EN và luồng ảnh riêng.
  Bộ dựng có cài/kiểm tra và xử lý khóa tệp Windows. Xem `64-actor-animation-2d.md`.
  Mẫu 3D dựng sẵn được bổ sung theo F89F; tạo nhân vật/hành động tự do và phân vai giọng/khớp khẩu hình còn mở.

- [x] F88 (local 2026-12-15, chưa build): tinh gọn Khám phá theo mục 2.4 kế hoạch nâng cấp;
  một nút Tìm, bộ lọc thu gọn, Kết quả/Đã lưu/Lịch sử, Mở/Xử lý/Lưu và menu Thêm.
  Lưu lựa chọn; nhớ quyền theo thao tác rõ ràng, thu hồi/thêm nền tảng không mở rộng ngầm.
  Giữ dữ liệu/ngôn ngữ/offline/worker; UI Windows 1040×780 và 800×600 đã xem bằng fixture.
  Chi tiết và giới hạn `59-discovery-simple.md`; kiểm chứng `13-validation.md`.
- [x] F89 (local 2026-12-15, chưa build, lát cắt ảnh/thẻ tĩnh): Khám phá/ý tưởng/ảnh sản phẩm
  → AI local hoặc nhập tay → sửa cảnh → duyệt kịch bản → dựng có giọng/phụ đề/nhạc → duyệt thành phẩm.
  Hồ sơ kênh giữ giọng/ngôn ngữ/logo/màu; dự án gần đây/draft/snapshot, cache từng cảnh,
  giữ revision cũ, bộ video/SRT/TXT/ảnh bìa/bài soạn và mở trong editor/phần đăng hiện có.
  Qwen 3.5 4B + VieNeu Adam bựa thật tạo MP4 8,81 giây; native UI VI/EN và 800×600 đã xem.
  Hồi quy/chốt tại `13-validation.md`; hướng dẫn và giới hạn `60-creative-video.md`.
- [x] F89B (local 2026-12-15, chưa build): LumReels ghim commit, bộ tải/cài riêng có SHA,
  Node/npm/FFmpeg/FFprobe riêng và cảnh thử trước khi ghi sẵn sàng. Ba chuyển động trên thẻ ảnh/chữ,
  mẫu JS cố định, không chạy mã AI, giữ giọng/phụ đề/duyệt/cache và revision của F89.
  Đã kiểm bộ cài/binary/MP4 thực với VieNeu; chưa nhập toàn bộ kho template hoặc benchmark máy khách.
  Giấy phép/cô lập/giới hạn ở `61-lumreels-motion.md`.
- [x] F90 (local 2026-12-15, chưa build): video local/đã hoàn thành → dùng lại cue hoặc Whisper
  checkpoint → Ollama chọn ID cue có thật → duyệt mốc/chữ/caption/hashtag → xem thử → xuất nhiều Shorts.
  Dự án gần đây, checkpoint từng clip, giữ revision, History/editor/post bundle hiện có;
  thủ công không cần AI, khung hình thu gọn, VI/EN và đóng chờ worker. Xem `62-long-video-shorts.md`.
  Đã kiểm media/Whisper/Qwen thật trên mẫu ngắn; còn benchmark video dài và máy khách.
- [ ] F91: đợt 2 — tự dựng, B-roll, nhận diện kênh và nhiều đầu ra; tích hợp Telegram theo dự án.
- [ ] F92: đợt 3 — chủ đề có bằng chứng, kho tài liệu/claim, provider sinh media, ngân sách và CapCut tùy chọn.

- [x] F87 (2026-12-14): build product 0.5.12; 1082 test, diagnostics EXE/cổng Key, ZIP mới và portable đạt;
  VieNeu 25 giọng/metadata/helper được đóng gói, không kèm model tải riêng. Dữ liệu portable giữ nguyên.
  Bằng chứng và SHA tại `14-windows-release.md`, `13-validation.md`; mã nguồn phát hành trên nhánh main của repo dự án.

- [x] F86 (2026-12-14, đã đóng gói 0.5.12): VieNeu SDK 3.8.7, 25 preset Việt có Adam bựa;
  một bộ tải chung ~617 MiB, Windows x64/CPU/ONNX FP32, Python/dependency riêng, không sửa Whisper.
  Metadata vùng/giới tính/kiểu đọc, nghe/chọn/lưu giọng trong tác vụ và dự án ảnh; worker giữ model trong RAM,
  hủy/timeout/reset/đóng ứng dụng. SHA/pin/staging/probe trước commit, worker chặn socket mạng.
  Cả 25 giọng thật tạo PCM offline; MP4 Adam bựa, cancel/restart và native UI VI/EN/vùng miền đạt.
  28 test thư viện/VieNeu đạt; toàn dự án 1082 test/exit 0, Ruff/format 225 file và source smoke/cleanup đạt.
  Tài liệu `58-vieneu-voices.md`; chưa build EXE, chưa kiểm máy khách/GPU VieNeu.

- [x] F85 (2026-12-14, đã đóng gói 0.5.12): thư viện giọng có tên, lọc VI/EN/ZH/JA/KO/nam nữ/bộ đọc,
  nghe thử có đồng ý online, quét Windows, cập nhật catalogue Edge theo thao tác, tải Piper offline CPU.
  Tích hợp màn âm thanh, video từ ảnh và quản lý model trong Cài đặt AI; giữ lựa chọn theo tác vụ/nháp.
  Bốn model thật VAIS1000/LJ Speech/Joe/John đã đọc offline trên đường dẫn Unicode; Edge Sonia và MP4 offline đạt.
  SHA-256/version pin, hủy/repair, worker UI và nguồn giấy phép; hướng dẫn `57-voice-library.md`.
  1071 hồi quy/exit 0, 17 test thư viện sau chốt guard ngôn ngữ, Ruff/format 222 file và source smoke/cleanup đạt;
  không coi chất lượng giọng hay máy khách đã được kiểm chứng rộng.

- [x] F84 (2026-12-14, đã đóng gói 0.5.12): sửa lớp Python chọn tab khi Page tự chuyển `/post/create` trước inspect;
  chỉ nhận tab sở hữu, tiếp tục kiểm tra đúng actor/preview, không dùng nhầm tab khác hoặc host khác.
  Thêm hồi quy URL có dấu /, query và ưu tiên tab sở hữu; Chrome loopback redirect đúng/sai actor đạt.
  Bốn Page thật prepare/destination_ready/publish preflight đạt, dừng trước chọn tệp/Post;
  SHA queue/accounts/sessions không đổi, không chạy lại bài lỗi.
  1054 hồi quy toàn bộ/exit 0, Ruff/format 218 file và source smoke/cleanup đạt.
  Đồng bộ nhãn hướng dẫn VI/EN và tài liệu với quy tắc Fanpage 100% không bắt buộc có link từ 12/12.
  Bằng chứng tại `13-validation.md`; không tự retry các lịch đang lỗi hoặc Post mới để kiểm tra.

- [x] F83 (local 2026-12-08, chưa build): native Facebook composer/Edit reel/Reel settings, caption/AI/Public/video,
  chờ upload, Post một lần, bỏ riêng offer WhatsApp và đối chiếu permalink/author/caption/video.
  Feed không có article/lazy timestamp được hỗ trợ; chặn hashtag thành permalink, mở rộng caption bị thu gọn.
  Verify dùng URL receipt khi người dùng chuyển trang; không gọi model cho Facebook, giữ agent YT/TikTok.
  Đã hoàn tất bản soạn được ủy quyền của Phim ngắn hay, Reel 2653031291785979, task gốc completed/100%.
  Có hỗ trợ chuẩn bị/chuyển màn trước trong QA, không coi là pipeline mới từ đầu hoặc AI tự đăng đạt.
  Chrome loopback toàn luồng/Unicode/AI/WhatsApp/lazy permalink đạt; bằng chứng tại `13-validation.md`.
  1018 hồi quy/exit 0, Ruff/format 215 file và source smoke/cleanup đạt; chưa build.

- [x] F82 (local 2026-12-08, chưa build): chọn tệp Facebook bằng CDP vào duy nhất input video của composer
  đã kiểm tra Page/tab/actor; giữ feed/draft, đối chiếu change tên/kích thước và preview, lỗi rõ VI/EN.
  Runtime xác nhận bước chọn tệp trước giao model, prompt cấm chọn lại/reload, giữ checkpoint chống replay.
  Chrome loopback/Unicode/React reset đạt; chọn video thật trên Page Phim ngắn hay đạt, chưa bấm Đăng,
  SHA queue/accounts/sessions không đổi. Bằng chứng tại `13-validation.md`.
  1005 hồi quy/exit 0, Ruff/format 213 file và source smoke/cleanup đạt.
  Upload mạng hoàn tất/model tự đăng và nhiều nền tảng thật vẫn chưa được chứng minh trong lượt này.

- [x] F81 (local 2026-12-08, chưa build): sửa guard nhầm thanh tiêu đề `role=dialog` lồng của Facebook
  thành composer đang tải, gây lỗi tab 5% sau staging. Hai preflight thật Phim qua, dừng trước dispatch,
  giữ nguyên cấu hình/hàng đợi/phiên; không upload/post. Giữ chặn draft/media/upload/hộp thoại khác.
  Lỗi hiện đúng bước trình duyệt, không sửa nhật ký cũ; thêm diagnostic ref/mã lý do khi model trả sai xác nhận.
  183 ca liên quan + 992 hồi quy/exit 0, Ruff/format 211 file, source smoke, Chromium thật loopback và UI VI/EN đạt;
  ghi kiểm chứng tại `13-validation.md`.
  Lịch cũ 50% vẫn cần kiểm tra kết quả; độ tin cậy model tự đăng tiếp tục thuộc F74/F75 chưa đạt.
  Kiểm tra tiếp Page Phim ngắn hay: preflight thật 24,05 giây đạt; tiến trình local còn nạp mã từ trước bản sửa,
  cần mở lại. Không giao agent/chọn file/post, không đổi hàng đợi/phiên trong phép kiểm tra.

- [x] F81 (local 2026-12-12, chưa build): Fanpage bấm Đăng một lần là hoàn tất (link chỉ tìm tối đa 60 giây,
  không thấy vẫn 100% không link); nơi lỗi/dừng/chưa rõ không còn giữ các nơi sau cùng batch (thay quy tắc F80).
  `destination_ready` nhận khung soạn `/post/create` có dấu đúng Trang. Đăng thật 12/12 lượt "Phim cổ trang":
  Phim, Decor, Phim ngắn hay hoàn tất 100% (không link) qua `/post/create`, tự chuyển nơi kế tiếp; 1022 test đạt.

- [x] F80 (local 2026-12-08, chưa build): bảng tám bước từng nơi/nền tảng, thời gian/lỗi thật,
  lưu nhật ký, follow-active/chọn dòng cũ/VI-EN. Batch chạy lần lượt và chờ đối chiếu kết quả trước khi chuyển;
  lịch dừng/lỗi/chưa rõ giữ nơi sau, đổi giờ xếp lại hợp lý. Observer read-only đúng SQLite state của lượt hiện tại;
  không tự hoàn tất bước khi chưa có bằng chứng. Hướng dẫn tại `56-publishing-workflow.md`.
  985 hồi quy/exit 0 + 176 chốt, UI native, source smoke, MP4/DPAPI và tiến trình/SQLite fixture đạt;
  không coi đây là bằng chứng model tự đăng thật đạt.

- [x] F79 (local 2026-12-07, chưa build): tự dọn tab nền tảng cũ trước mỗi lượt, dùng lại một tab,
  ghim targetId và kiểm tra lại trước dispatch; kiểm tra tư cách Page tiếp tục dùng DOM F78.
  Giữ draft/tệp/upload/login/tab ngoài nền tảng; chờ close hoàn tất, chống tab thay đổi khi chuẩn bị.
  972 hồi quy + 142 ca liên quan, Chromium thật loopback và source smoke đạt; không can thiệp lượt thật đang chạy.
  Không khẳng định ràng buộc targetId trong prompt là sandbox hoặc model tự đăng đã đạt.

- [x] F78 (local 2026-12-07, chưa build): sửa prepare Facebook bằng DOM thật, tab cũ giữ tư cách
  và dialog skeleton; chuyển đúng Page/chờ editor/tên actor/Quản lý trang, giữ draft.
  Bốn Fanpage thật prepare + đóng composer trống đạt, không post; 961 hồi quy + 152 chốt đạt.
  Dời checkpoint dispatch, thêm diagnostic ref khi CLI lỗi; giữ lịch Phim 50% chưa rõ, chưa tự retry.
  Model tự upload/publish và vận hành nhiều nền tảng thật vẫn thuộc phần chưa đạt của F74/F75.

- [x] F77 (local 2026-12-07, chưa build): sửa giờ lịch đã tạo bằng calendar + Lưu giờ đăng,
  giữ video/ID/caption, lưu bền vững, không cho chạy sớm theo ứng viên scheduler cũ.
  Chỉ lịch chưa đăng/chưa có khả năng đã gửi; giữ bot replay bằng giờ ý định gốc.
  140 ca liên quan, UI Windows VI/EN/DPAPI và source smoke đạt; chưa sửa giờ từ Telegram, chưa build.

- [x] F76 (local 2026-12-07, chưa build): thêm Fanpage/đích mới không âm thầm đổi tên đích đã lưu
  khi URL trùng; báo rõ trang có sẵn, xóa form và chọn dòng mới khi thành công.
  Chặn ghi đè do tái dùng ID khác đích; giữ reconnect/credential update.
  Tái hiện trước sửa, 117 ca liên quan và UI Windows VI/EN/DPAPI readback đạt; giữ nguyên accounts/queue thật.

- [-] F75 (local 2026-12-07, chưa build): mã cho Fanpage/YouTube Shorts/TikTok, chọn nhiều Fanpage,
  lịch độc lập từng nơi và Telegram `/publish`/`/posts` đã chạy qua kiểm chứng local.
  Có owner/revision/ý định bền vững/replay, khôi phục tạm dừng, thông báo link riêng, dọn menu đã gửi đủ kết quả.
  921 hồi quy + 132 ca chốt exit 0, source smoke và UI VI/EN/Chromium fixture đạt;
  hướng dẫn tại `55-multi-platform-telegram.md`.
  Còn kiểm tra đăng tài khoản thật YouTube/TikTok, chuyển nhiều Page, bot Telegram và độ tin cậy model trước product.

- [-] F74 (local 2026-12-07, chưa build): chủ tài khoản đã ủy quyền đăng thử lên Fanpage.
  Lượt đầu prepare đạt nhưng publish chỉ đọc rồi blocked/uncertain; chưa có bài.
  Tách prompt theo thao tác, snapshot gọn và hướng dẫn act/upload; 98 ca liên quan exit 0.
  Sau sửa model đã click nhưng lặp ref nút ẩn; đã dừng riêng lượt QA, AI tự đăng chưa đạt.
  Đã đăng một Reel thật có operator hỗ trợ, đúng video/caption/Công khai, provider đối chiếu permalink + video,
  tác vụ gốc completed/100%. Helper chọn control hiển thị đã thêm ở F75 và đạt Chromium fixture;
  còn đo lại tốc độ và test AI tự đăng thật, không coi helper fixture là kết quả live đạt.

- [x] F73 (local 2026-12-07, chưa build): thử `prepare` trên Facebook đã đăng nhập theo yêu cầu chủ tài khoản;
  phát hiện model trả văn bản, thêm JSON template identity/version và hướng dẫn prepare chỉ đọc.
  Sau sửa: Qwen3.5:4b trả ready/none, đúng DOM Fanpage, 2 browser calls/0 lỗi, 265,11 giây.
  Giữ nguyên queue/accounts/sessions, chưa upload/publish thật; chưa kiểm chứng YouTube đã đăng nhập.

- [x] F72 (local 2026-12-07, chưa build): chẩn đoán chờ OpenClaw 5%; kiểm tra endpoint/model/tools
  trước agent, trạng thái chuẩn bị đúng nghĩa và thời gian bước/tổng có heartbeat VI/EN.
  Native Ollama nhận đúng context qua params (kể cả profile cũ), thinking off và browser tool trực tiếp.
  Đã sửa endpoint profile OpenClaw trên máy hiện tại theo dịch vụ thực đo; không hardcode cổng khách.
  884 hồi quy trước chốt + 96 ca chốt/native UI/source smoke đạt; Qwen3.5:4b + CLI + browser status thật đạt.
  Chưa đăng Facebook/YouTube thật; không coi component diagnostic là kiểm chứng đăng thương mại.

- [x] F71 (local 2026-12-07, chưa build): mở trang trước khi gọi OpenClaw, dùng lại tab trắng/đúng đích,
  bring-to-front, chờ document sẵn sàng, verify mở permalink; lỗi không gọi AI tiếp.
  878 hồi quy + 85 ca chốt và Chromium thật với web fixture loopback đạt. Chưa đăng tài khoản thật.

- [x] F70 (local 2026-12-06, chưa build): Retry lịch đăng ngay khi chỉ lỗi/dừng ở chuẩn bị;
  chưa rõ sau gửi lệnh thì xác nhận chưa có bài trước khi thử lại cùng video/nội dung.
  Checkpoint prepare, phục hồi case bản cũ 5%, không mất uncertainty khi verify lỗi;
  nút mở đích dùng URL thật trong private browser. 874 hồi quy + 66 ca chốt/native UI đạt.

- [x] F69 (local 2026-12-06, chưa build): chọn video hoàn thành trong màn hình đăng bằng thư viện nội bộ,
  tìm kiếm/tải lại/mới nhất trước, ưu tiên export mới nhất, tệp bị xóa có thông báo và giữ chọn tệp ngoài.
  58 ca liên quan + native UI Windows VI/EN/offline đạt; không tự đăng hoặc thay nội dung đang soạn.

- [-] F68 (local 2026-12-06, chưa build): thiết lập OpenClaw/model ngay trong Cài đặt AI và màn hình đăng.
  Cài npm riêng có xác nhận, Node link chính thức, Ollama/API, key DPAPI, validate/rollback,
  quản lý model local và kiểm tra gọi công cụ; VI/EN/worker/hủy/offline, giữ profile của lượt đang chạy.
  860 hồi quy + 90 ca chốt đạt, UI/CLI/DPAPI/HTTP và browser thật với model fixture đạt.
  Còn cài npm thật trên máy sạch, model AI thật và đăng thử bằng tài khoản được chủ tài khoản cho phép.

- [-] F67 (nguồn local 2026-12-06, chưa build): thay giao diện/luồng OAuth của F66 bằng OpenClaw.
  CLI npm, trình duyệt riêng có đăng nhập, URL/tên nơi đăng, lịch local và đối chiếu kết quả;
  không tự đăng lại sau kết quả chưa rõ. Có hướng dẫn VI/EN, giữ lịch sử API cũ.
  Đã kiểm tra UI Windows/CLI/config/Chromium thật và giao thức browser qua runner sản phẩm với model fixture local;
  840 hồi quy + 77 ca chốt tập trung đạt, Ruff/format/pip check đạt. Chưa thử đăng bằng AI/tài khoản thật.
  Còn model AI thực, phiên được chủ tài khoản cho phép và thử đăng thật. Xem `54-openclaw-publishing.md`.

F66 bên dưới là ghi nhận triển khai API trước đây, **đã ngừng dùng trong luồng hiện tại**.

- [-] F66 (nguồn local, chờ cấu hình developer, chưa build): đăng tự động Fanpage/YouTube,
  OAuth trình duyệt/PKCE/Apps Script riêng, DPAPI, chọn nhiều đích, bản video riêng, lịch theo máy,
  resumable/processing/link, dừng/tiếp tục và chống trùng khi mất xác nhận. 814 hồi quy + 51 ca chốt UI,
  43 Node, source diagnostics và UI Windows thật đạt; API từ xa dùng fixture.
  Còn cấu hình app và kiểm tra cấp quyền/đăng thật bằng tài khoản thử do chủ tài khoản cho phép.
  TikTok vẫn thủ công. Xem `53-social-publishing.md`.
  Bổ sung nút **Mở nền tảng** cạnh ô chọn, mở được cả khi chưa có video; offline bị khóa,
  đổi VI/EN tại chỗ. 18 ca publishing/network UI và giao diện Windows thật đã kiểm tra.
  Tab Kết nối có hai nút mở YouTube/Facebook không cần config; thiếu cấu hình báo tại chỗ,
  tự mở vùng cấu hình thay vì chờ OAuth. 51 ca liên quan và native UI đạt; chưa build.
  Hướng dẫn offline ngay trong UI có ba tab khách/Fanpage/YouTube, nút mở tài liệu chính thức
  và sao chép Code.gs mẫu; VI/EN/clipboard/native Windows và 51 ca liên quan đạt, chưa build.

Bản product **0.5.11**: 782 Python + 37 API đạt; EXE/ZIP giải nén mới đã kiểm tra.
Gói phát hành và giới hạn kiểm chứng ở `14-windows-release.md`.

- [x] F65 (0.5.11, đã build): khung che/chữ riêng, nền trắng và chữ sửa được, kéo vị trí hai chiều,
  kích thước/màu/đậm/cỡ; lưu vào job/draft/queue, xuất ngắn/chunk và PNG album theo revision, giữ nguồn.
  780 hồi quy và 20 ca chốt đạt; native video/6 PNG/UI VI/EN đã thử. Xem `52-editable-cover.md`.
- [x] F64 (0.5.11, đã build): album Douyin công khai, ảnh theo thứ tự + nhạc gốc liên tục,
  metadata mobile/guest, giữ tài nguyên gốc và cache/hủy/resume; ảnh hiển thị được ưu tiên trước biến thể có dấu.
  Đúng link khách: 6 ảnh, MP4 34,933 giây, audio/1.048 frame/Qt đã kiểm tra. Xem `51-douyin-albums.md`.

- [x] F63 (0.5.11, đã build): phân loại bài ảnh Douyin `/note/` và link chia sẻ chuyển hướng,
  báo rõ tác vụ tải video chưa hỗ trợ thay cho lỗi chung. 59 ca guest/browser/Douyin đạt, link khách
  đã kiểm tra bằng provider thật; tải ảnh/nhạc và ghép album đã bổ sung ở F64. Xem `24-douyin-download.md`.

- [x] F62 (0.5.11, đã build): nền đè tự co giãn theo vùng chữ gốc nhận bằng OCR local và câu dịch;
  vùng dò/vị trí/khoảng đệm, xem trước trong worker VI/EN, trim/crop/fit, xuất ngắn/chunk và tương thích
  checkpoint cũ. 16 ca riêng, 736 hồi quy và 53 ca chốt giao diện/editor đạt; OCR CPU/MP4 chữ Trung
  và cửa sổ VI/EN 800×600 đã kiểm tra. Xem `50-adaptive-subtitle-cover.md`.

- [x] F61 (0.5.11, đã build): mẫu bình luận theo Shorts tham chiếu, hero toàn khung,
  thẻ giữa màn hình/giữ tỉ lệ, vị trí riêng từng ảnh, intro và OCR lọc nội dung bằng chọn dòng.
  Tương thích project/checkpoint cũ; 18 ca mới, 720 hồi quy đạt; model/Windows TTS/MP4 và UI native đã thử.
  Xem `49-comment-video-layout.md`.

- [x] F60 (0.5.11, đã build): video từ ảnh, nền/ảnh gốc cố định, từng ảnh đổi theo giọng;
  OCR vision local, nguyên văn/dịch tùy chọn, review chữ, voice, bố cục kéo/%, project/draft,
  hủy/checkpoint/resume, Lịch sử/editor và cửa sổ riêng/cuộn. 20 ca riêng và 702 hồi quy đạt; Windows UI,
  Qwen OCR/dịch và Windows TTS/FFmpeg thật đã thử bằng hai ảnh tự viết. Xem `48-images-to-video.md`.

- [x] F59 (0.5.11, đã build): Edit video trên một nguồn, timeline tách/cắt/bỏ/đổi thứ tự/ghép,
  sửa câu/thời gian, kéo vị trí phụ đề, undo/redo và draft. Worker xuất có checkpoint, giữ nguồn/revision,
  phục hồi queue sau restart không chạy lại AI; hỗ trợ phụ đề thủ công cho tác vụ download.
  17 ca riêng, 682 hồi quy và Qt/FFmpeg Windows thật đạt, gồm phát cuối nguồn nối về đầu. Xem `47-video-editor.md`.

- [-] F58 (0.5.10, đã build): Telegram gửi riêng tiêu đề/hashtag và hai nút copy sau video,
  AI local dựa revision/bài lưu, timeout/fallback metadata, gửi lại chữ độc lập, outbox và migration/VI/EN.
  Pipeline/Qt/FFmpeg thật, API/model fixture và Qwen 4B/cache đã kiểm tra; 665 hồi quy + 88 ca chốt đạt.
  Còn thử nút/gửi tin bằng tài khoản thật. Xem `46-telegram-post-text.md`.

- [x] F57 (0.5.9, đã build): ghi JSON nguyên tử thử lại có giới hạn khi Windows khóa tệp đích;
  chỉ retry rename, không lặp pipeline/upload. Hai ca file-sharing Windows thật và 648 hồi quy đạt.
  Giữ JSON cũ và báo lỗi khi khóa kéo dài; không quy mọi timeout Telegram lịch sử cho một nguyên nhân.

- [x] F55 (0.5.9, đã build): tên tác vụ Video/ngày giờ/thời lượng/tiêu đề lưu trong manifest,
  Tác vụ/Lịch sử/Telegram, đọc tác vụ cũ và giữ tên khi tiếp tục/xuất sửa. Hồi quy và Windows UI đã kiểm tra.
- [-] F56 (0.5.9, đã build): chọn Douyin/Rednote hiện kiểm tra đăng nhập/mở browser;
  phiên riêng lưu và dùng lại khi tìm, khóa profile, trạng thái có bằng chứng, worker/hủy/offline/VI/EN.
  646 hồi quy đạt; Chromium thật với DOM fixture/cookie restart, trang công khai Douyin xác minh và Rednote chưa đăng nhập.
  Còn thử đăng nhập/tìm live bằng tài khoản thật; timeout gửi lại Telegram trong lượt tập trung còn cần đối chiếu.
  Xem `45-task-names-and-platform-login.md`.

- [-] F54 (0.5.8, đã build): Telegram riêng cho từng khách, DPAPI Token/mã ghép một tài khoản, nhận link/chọn
  cài đặt, hàng đợi desktop, báo xong/gửi video và bản nhẹ dưới 48 MB giữ gốc. Tạm dừng/tiếp tục/gửi lại,
  khôi phục commit sau restart, cửa sổ/khay và VI/EN. 633 Python hồi quy, 54 ca liên quan và 27 ca chốt đạt.
  Windows UI và FFmpeg thật; Telegram/model trong pipeline tích hợp dùng fixture. EXE/ZIP đã kiểm tra;
  còn kiểm chứng bot thật bằng Token/tài khoản do khách nhập. Xem `44-telegram.md`.

- [-] F53 (0.5.7, đã build): sửa Khám phá thiếu/sai video: nguồn kết hợp, tìm thêm khi thiếu, truy vấn không ép
  nguyên cụm, từ chung/hashtag và xếp khớp tiêu đề; số lượng từng nền tảng/điểm metadata, VI/EN.
  606 Python hồi quy và 120 ca liên quan đạt; UI Windows thật ba từ khóa khách có 10 YouTube mỗi từ, mặc định TikTok + YouTube.
  TikTok/Douyin/Rednote còn bị nguồn chặn/xác minh/lỗi dịch vụ; không coi đã xác minh live cả bốn nguồn.
  Đã kiểm tra EXE/ZIP bản sửa; xem `43-discovery-quality.md`.

- [-] F52 (0.5.6, đã build): Tìm ngầm trên nền tảng, đọc link/tiêu đề/hashtag trực tiếp vào bảng,
  một browser riêng cho lượt tìm; hủy/offline/lỗi luôn đóng, xác nhận cổng đóng trước 100%.
  UI Windows/YouTube thật đã chạy được, không tab ngoài; DOM bốn nguồn có fixture trong browser thật.
  85 ca liên quan và 571 Python hồi quy chốt đạt. Ba nguồn Douyin/Rednote/TikTok đang xác minh/hạn chế/lỗi dịch vụ khi thử live;
  chưa chứng minh lấy kết quả live cả bốn nền tảng. Xem `42-platform-background.md`.

- [x] F49 (0.5.6, đã build): TXT lời thoại theo revision/đoạn xuất; AI Ollama local đọc
  phụ đề mới nhất kể cả sửa chưa xuất, tổng hợp đủ video dài và ba phương án caption/hook/CTA/hashtag;
  áp dụng có chủ đích, lưu bài soạn/đề xuất, cache theo nội dung. Đã thử Qwen 4B thật, UI Windows VI/EN.
- [-] F50 (0.5.6, đã build): Khám phá cạnh Tác vụ; chọn nhiều nền tảng, tìm chỉ mục công khai
  hoặc Brave API, từ khóa Trung/Anh, dịch tiêu đề/giải thích, nguồn/thời điểm, thư viện ý tưởng/CSV,
  tiếp tục từ link và chuyển hashtag sang bài soạn. Offline/hủy/đóng thread và response success có test.
  Nguồn công khai thực bị giới hạn/xác minh, chưa có API key hợp lệ để xác minh kết quả live đa nền tảng;
  chưa thu thập bảng xếp hạng trend tự động. 526 regression + lượt tập trung 44 ca đạt. Xem `41-content-and-discovery.md`.
  Sửa từ khóa/ngôn ngữ: tự dịch Việt/Anh/Trung/cả ba theo lựa chọn, tách ngôn ngữ hiển thị,
  phrase đúng truy vấn, lọc chủ đề cả cache, không đổi đề tài khi chỉ trùng một từ. Qwen 4B thật,
  cache ca nhạc sai đã đối chiếu, lượt chốt 554 regression đạt sau sửa cleanup Worker; hồi quy chốt 571 đạt, đã build 0.5.6.
- [x] F51 (0.5.6, đã build): Worker kết thúc task trả affinity về UI trước phát finished/deleteLater;
  tránh deadlock GIL/mutex QObject khi GUI dựng QComboBox. Đã bắt stack treo thực, thêm hai ca lifecycle,
  82 ca liên quan và toàn bộ 554 Python đạt. Không đổi Qt/dependency lock.

`[x]`: đã nghiệm thu phạm vi ghi rõ; `[-]`: có phần còn cần kiểm chứng; `[ ]`: mở rộng chưa triển khai.
MVP hiện tại là nguồn video → phụ đề → editor/xuất lại. Không đồng nhất MVP với toàn bộ lộ trình TTS/live.

- [x] F48 (0.5.5, đã build): kéo phụ đề overlay lên/xuống, slider/ô vị trí %, Trên/Giữa/Dưới,
  chọn mode trong dialog, preview aspect/crop/fit, lưu options/draft và xuất chữ/nền đúng vị trí.
  486 Python hai app đạt, 20 ca vị trí chạy lại đạt; ruff 123 file. FFmpeg pixel, Windows native drag,
  VI/EN và frame xuất đã kiểm tra. Xem `40-caption-position.md`.

- [-] F47 (0.5.5, đã build): đọc driver NVIDIA bằng NVAPI, hiển thị phiên bản/ngưỡng tài liệu Ollama và link driver
  ở Cài đặt AI; GET phiên bản Ollama không bắt buộc, giữ UI VI/EN/read-only/offline và cuộn đủ nội dung.
  465 Python hai app + 66 ca UI/thiết bị chạy lại đạt; ruff 122 file. UI Windows đã xem, config giữ nguyên.
  Đã build 0.5.5; chưa có NVIDIA thật để xác minh API driver; cảnh báo tài liệu không phải chứng nhận tương thích.
  Xem `39-driver-versions.md`.

- [-] F46 (0.5.5, đã build): Chẩn đoán Ollama CUDA/PTX unsupported toolchain riêng với Whisper. Có hướng dẫn driver
  VI/EN ở dịch/Khởi động model, giữ lỗi gốc giới hạn 1200 ký tự, không retry lỗi tương thích.
  444 Python hai app đạt, 24 ca liên quan đạt riêng và UI Windows lỗi mô phỏng đã xem;
  đã build 0.5.5; chưa kiểm chứng driver trên máy khách.
  Xem `38-ollama-cuda-toolchain.md`.

- [-] F45 (0.5.5, đã build): có trạng thái chờ ASR mỗi 15 giây, số câu/mốc đã lưu, ETA chống burst/stale;
  cảnh báo large-v3/medium chạy CPU và giải phóng model cũ trước khi nạp model thay thế.
  Checkpoint v2 dùng tiếp khi đổi CPU/GPU/compute, đọc tương thích v1; giữ điều kiện nguồn/model/ngôn ngữ.
  438 Python đạt; Whisper base CPU thật dừng/tiếp tục và UI Windows VI/EN đạt.
  Đã build 0.5.5; chưa tái hiện/kiểm chứng NVIDIA thật. Không hứa heartbeat phát hiện treo hoặc ngắt native SDK.
  Xem `37-asr-waiting.md`.

## MVP đã hoàn thành

Bản product mới nhất **0.5.5**, build `rebuild-0.5.5-20261204-120455` (2026-12-04, giờ Việt Nam).
Đã cập nhật `dist/VideoAIStudio/Video.O.T.exe` và alias, giữ Key, cấu hình, output/draft/tác vụ portable.
Kéo phụ đề lên/xuống, vị trí %, Trên/Giữa/Dưới; chữ và nền cùng di chuyển, lưu tác vụ/draft,
preview crop/fit và xuất lại không chạy AI lại. Nhận dạng có trạng thái chờ/ETA thật,
Đoạn xuất cũ ở vị trí mặc định được giữ khi nâng cấp; checkpoint v2 dùng tiếp khi đổi CPU/GPU/compute cùng video/model/ngôn ngữ.
Cài đặt AI đọc driver NVIDIA/phiên bản Ollama, cảnh báo ngưỡng tài liệu và link driver;
Ollama CUDA/PTX có hướng dẫn riêng, không tự retry lỗi tương thích hoặc chuyển CPU.
486 Python hai app + 37 API đạt; ruff check/format 123 file, pip check và dependency ghim đạt.
Dọn cửa sổ kiểm tra sau khi worker dừng; không khởi động cache worker sau khi đóng app.
58 module đóng gói khớp source; candidate/canonical/lượt kiểm tra lặp đều đạt diagnostics và native license gate.
EXE kiểm tra kéo VI/EN, pixel FFmpeg thật tại 30%, Whisper base CPU checkpoint dừng/đổi compute/tiếp tục,
Windows TTS/dedup/căn nhịp, decoder/Deno, theme/background/QR, runtime setup và offline gates.
Dữ liệu/INI kiểm tra nằm riêng thư mục tạm, không đọc hàng đợi hay ghi UI preferences của bản đang dùng.
ZIP gửi khách `dist\Video.O.T-0.5.5-Windows-x64-20261204-120455.zip`: 252,434,061 byte, 519 file.
Không Key/config/output/cache/draft cá nhân, trọng số Whisper/Ollama hoặc ZIP SDK NVIDIA trong gói khách.
**Máy QA Intel/0 CUDA; chưa kiểm chứng inference NVIDIA/driver thực trên máy khách. AMD/Intel Whisper vẫn CPU.**
Manifest `dist/LATEST_PRODUCT.json`; log `logs/latest-product-rebuild.json`; tính năng `37`–`40` trong wiki.

- [-] F44 (0.5.4, đã build): bộ cài GPU NVIDIA, đa hãng/driver, preflight và restart guard. 428 Python + 37 API, gói thật đã xác minh; chưa có inference NVIDIA, AMD/Intel Whisper CPU. Xem `36-gpu-components.md`.
- [-] F43 (0.5.3, đã build): tự đọc CPU/RAM/GPU/VRAM khi mở Cài đặt AI, đề xuất
  thiết bị/compute và Whisper/Ollama ngay dưới ô chọn; áp dụng/lưu có chủ đích, readonly/offline,
  VI/EN và cảnh báo model nặng/custom. Native CPU/Windows đã kiểm tra; CUDA/VRAM dùng mô phỏng,
  chưa có NVIDIA thật và chưa benchmark. 394 Python đạt; ruff check/format 116 file đạt.
  Chi tiết `35-hardware-recommendations.md`.
- [-] F41 (0.5.3, đã build): tự tìm Edge/Chrome/Cốc Cốc, ưu tiên trình duyệt HTTPS mặc định,
  App Paths/vị trí cài riêng, failover, lỗi Deno/TEMP và handoff. 381 regression Python đạt;
  native Edge/Chrome và probe Douyin đúng ID đạt. Chưa có Cốc Cốc/máy khách để chạy thật.
  Chi tiết `24-douyin-download.md`.
- [-] F42 (0.5.3, đã build): phân biệt thiếu thư viện CUDA/driver/hết VRAM; hướng dẫn
  tải thành phần NVIDIA chính thức, giữ widget khi đổi VI/EN và khóa link offline, vẫn xem được khi job chạy.
  Test load/inference sớm/lazy bằng engine giả và UI Windows thật đạt; chưa có inference NVIDIA thật.
  Chi tiết `31-ai-device-runtime.md`.
- [-] F40: Key thử chung không giới hạn máy/cùng hạn C–D, giữ Key paid một máy; Code.gs API v4,
  owner app 1.2.0 đã build/cập nhật/kiểm tra. 351 Python + 37 API đạt, test 45 máy và token client cũ.
  Live Google còn API v3; chờ chủ sở hữu deploy Code.gs mới, chưa tạo Key thử thật. Xem `34-shared-trial-key.md`.
- [x] F39 (0.5.2, đã build): giảm tổng hợp lặp cùng key trong một lô, cache kiểm tra theo key;
  decode giọng không chỉnh rate/pitch qua PyAV, giữ pause và nhánh filter khi chỉnh.
  327 test đạt, đo Windows thật và decoder; đọc log ASR/dịch để xác định điểm chậm. Xem `33-speech-speed.md`.
- [x] F38 (0.5.2, đã build): tạo giọng từ nhóm dịch vừa lưu trong khi dịch nhóm kế tiếp;
  hàng đợi giới hạn, giữ slot tài nguyên, cache dùng chung với xuất video và tiếp tục tác vụ.
  320 regression đạt tại thời điểm F38, có ca overlap/cắt đoạn/hủy/lỗi dịch/giọng, VI/EN; xem `32-translation-speech.md`.
- [x] F36 (0.5.0): giữ %/đồng hồ và khôi phục cả run/edit sau khi đóng app; ASR từng câu,
  giữ pha clip/hình/narration, xuất video dài theo đoạn khoảng 60 giây và nối hình không encode lại.
  Kiểm tra đóng cưỡng bức tiến trình QA, FFmpeg và Whisper base thật offline; đã build EXE.
  Giới hạn điểm lưu và bằng chứng tại `30-resume-checkpoints.md`.
- [x] F37 (0.5.1, đã build): xem Cài đặt AI trong lúc chạy, khóa thay đổi/nạp model, cho kiểm tra
  phần cứng/cache/Ollama; log Whisper device/compute thực, VRAM Ollama riêng, lỗi device không tải lại model.
  312 regression + 25 API đạt; EXE/ZIP 0.5.1 đã kiểm tra; Auto Whisper base thật CPU/int8_float32 trên Iris Xe/0 CUDA.
  Chưa kiểm chứng inference NVIDIA thật; xem `31-ai-device-runtime.md`.
- [x] F35 (0.5.0): **Tác vụ mới** cạnh Tác vụ, VI/EN/Ctrl+N; dùng cùng luồng reset
  để quay về nhập video, giữ draft và job nền. Kiểm tra UI/workflow/queue đạt, đã build EXE.
- [x] F32 (0.5.0): nhập hàng loạt tối đa 200 nguồn, chọn nhiều tệp/thư mục/link, kiểm tra
  nền/hủy/dedupe, chung cấu hình, xác nhận queue nguồn hợp lệ và giữ nguồn lỗi để sửa.
- [x] F33 (0.5.0): hồ sơ giọng theo nhân vật, gán cue thủ công, lưu draft/manifest,
  TTS/cache/rate/pitch/pause theo hồ sơ. Chưa tự diarization/voice cloning/lip-sync.
- [x] F34 (0.5.0): cắt/đổi khung tại bước xuất, fit/crop/pan, giữ kích thước cả dải phụ đề,
  phụ đề/giọng đổi mốc, download-only/xuất lại/giữ nguồn và rollback; 277 test đạt.
  F32–34 đã có trong EXE/ZIP 0.5.0, xem `29-batch-voices-clips.md`; suite phát hành 304 test đạt.
- [x] F31 (0.4.5): cố định theme toàn app, palette/control active/inactive/disabled;
  giữ ảnh nền chính và đưa ảnh vào các dialog chức năng, xử lý tab/scroll/popup.
  257 test đạt, probe sáng/tối/đổi palette lúc chạy và byte assets đạt; product đã build,
  39 module khớp source, smoke/native gate đạt. Chưa kiểm chứng trên máy khách. Xem `28-fixed-theme.md`.
- [x] F30 (0.4.5): có phiên bản/Hỗ trợ góc dưới phải và Đăng ký sử dụng trước nhập Key,
  chung cửa sổ liên hệ VI/EN, dùng được offline, không thay đổi bản quyền.
  Đã có QR gốc, copy nguyên byte vào assets và xem được screenshot VI/EN;
  chưa quét Zalo thủ công. Product 0.4.5 đã build/kiểm tra/cập nhật chính và alias,
  giữ cấu hình/dữ liệu hiện có. Xem `27-support-registration.md`.
- [x] F29B: nhận nguyên link RedNote có xsec_token, chuẩn hóa domain chính xác và giữ query/URL gốc;
  chọn luồng dọc trước bản gốc lớn không rõ kích thước, không trộn partial cũ. Source 0.4.4 và download
  thật hai biểu diễn đã đạt; 246 Python + 25 JavaScript, EXE 0.4.4 đã build/kiểm tra/cập nhật chính/alias.
  Xem `26-rednote-share.md`.
- [x] F29A: Kiểm chứng tải một video RedNote/Xiaohongshu qua hostname `www.xiaohongshu.com`
  bằng bộ tải hiện có 0.4.3: MP4 1080×1920, 40,84 giây, hình/tiếng giải mã được, không cookie.
  Ở mốc 0.4.3 alias chưa tự chuyển; F29B bổ sung. Không suy ra hỗ trợ mọi bài.
- [x] F28: Tác vụ mặc định mới nhất trước theo ngày tạo, giữ ngày khi restore, có chế độ kéo thả
  ưu tiên xử lý riêng; không đổi FIFO/scheduler khi chỉ đổi chế độ xem. 228 Python + 25 JavaScript đạt;
  kiểm tra order/UTC/restore/language/selection, EXE 0.4.3 đã build/kiểm tra/cập nhật chính/alias.
- [x] F27: %/đồng hồ/ETA từng bước, giữ riêng cho mỗi tác vụ; chờ tài nguyên/pause không cộng giờ.
  FFmpeg báo tiến độ thực, pha narration/export/mix tăng liên tục, lưu thời gian và đọc lịch sử.
  225 Python + 25 JavaScript đạt; kiểm tra UI VI/EN, EXE 0.4.2 đã build/kiểm tra/cập nhật.
  Xem `25-step-progress.md`.
- [-] F26: Douyin Jingxuan/modal_id và chọn cookie Netscape local có hướng dẫn VI/EN;
  probe/download dùng cookie giới hạn Douyin, giữ file/URL gốc, worker/hủy/mạng/bản quyền.
  215 Python + 25 JavaScript đạt, EXE 0.4.1 đã build/kiểm tra/cập nhật;
  thử link thật bị yêu cầu cookie mới, chưa tải MP4 thật với phiên người dùng.
  Xem `24-douyin-download.md`.
- [x] F25: Tùy chỉnh nền/chữ phụ đề (rộng, cao tối thiểu, màu, độ đậm, cỡ/màu chữ), xem bố cục
  với frame local; lưu manifest/draft và xuất lại. Nhạc local có nghe thử/âm lượng/lặp, trộn gốc/giọng đọc,
  cắt/bù im lặng đúng thời lượng và giữ track mềm. Pixels/PCM thực và 209 Python + 25 JavaScript đạt;
  EXE 0.4.0 đã build/kiểm tra/cập nhật, giữ dữ liệu cũ.
  Xem `23-caption-and-music.md`.
- [x] F00: Package, setup/run, tài liệu và quy ước agent.
- [x] F00C: Đổi tên hiển thị sang Video.O.T, dùng logo.png cho UI/cửa sổ/thanh tác vụ/EXE;
  tài nguyên trong bundle và metadata Windows, giữ cấu hình/ngôn ngữ/dữ liệu đã có.
- [x] F00A: UI VI/EN cập nhật tại chỗ, nhớ ngôn ngữ, không thay nội dung video.
- [x] F00B: Sidebar tiến độ 7 bước, nhận diện tự động và chạy toàn pipeline sau một lần chọn.
- [x] F01: Cấu hình/preflight cho chức năng hiện tại; AI Settings trong app, tìm model local,
  khởi động dịch vụ Ollama đã cài khi cần; giữ config cá nhân. Trường tương lai chưa dùng vẫn được giữ.
  Có hướng dẫn cài model VI/EN; nút khởi động dịch vụ/nạp model, kiểm tra đã cài/đang chạy,
  tải model Ollama và kiểm tra/tải Whisper, tiến độ và hủy trong worker nền.
- [x] F02: File picker local, metadata/kiểm tra video bằng PyAV, copy giữ nguồn, nhận dạng trực tiếp media.
  Không cần extract WAV/FFprobe riêng cho luồng này.
- [x] F03: Whisper lazy/cached model, CPU/int8, VAD, timestamp, xử lý không có lời nói.
  Đã chạy base trên clip giọng đọc tổng hợp; đánh giá giọng người tự nhiên là bước tiếp theo.
- [x] F04: Ollama local, batch, timeout/cancel/retry/ID validation; Qwen3.5 4B đã dịch thật bốn câu mẫu.
  Bản 0.1.1: JSON schema, khắc phục token repetition bằng chia nhóm, lưu từng nhóm dịch;
  đã hoàn thành tác vụ thực 110 dòng từng bị HTTP 500.
- [x] F05: SRT/JSON/revision/manifest; pipeline backend và UI với model thật đã chạy đầu-cuối.
- [x] F06: MP4 H.264/AAC/mov_text; player/seek/caption editor, nhận frame thật, tái xuất sau sửa.
- [x] F07: yt-dlp/Deno, chất lượng tải, ghép luồng; HTTP/DASH thật và YouTube 480p đã kiểm tra.
  Chưa bao quát mọi nguồn giới hạn vùng/đăng nhập.
- [x] F08: Sửa/thêm/xóa dòng, validation, xuất SRT, bản nháp, revision an toàn và không chạy lại AI.
- [x] F09: History mở lại tác vụ/bản nháp; tiếp tục checkpoint video/transcript/translation sau lỗi.
- [x] F18A: Phụ đề gắn trực tiếp: dải riêng dưới hình hoặc đè lên hình với nền đen bán trong suốt;
  chọn kiểu ở tùy chọn/editor, xuất lại không chạy AI, giữ SRT và track mềm tùy chọn.
- [x] F11A: Giọng đọc Edge/Windows, nam/nữ, tốc độ/cao độ/nghỉ, nghe thử, mute/mix tiếng gốc,
  timeline/cache, xuất MP4/WAV và phát đúng bản mới. Đã kiểm tra với giọng thật và audio/spectrum.
  Source 0.3.3: phục hồi lỗi 1006 bằng retry có backoff và metadata dự phòng cùng giọng;
  giữ nhịp nghỉ, không nhận audio dở dang, thông báo nhóm bị lỗi và dùng lại cache.
  WAV Hoài My/Nam Minh thật đã đạt bằng câu mẫu; chưa chạy toàn bộ 110 cue khách, **chưa build theo yêu cầu**.
- [x] F12A: Edge-TTS online có opt-in rõ ràng; chỉ gửi văn bản khi nghe thử/xuất, không tự fallback online.

## Bản phân phối

- [x] F22: 0.3.2 phát hiện offline, thông báo VI/EN, khóa tính năng Internet ở UI và backend;
  hủy request online, giữ chức năng local theo lease còn hạn; nối lại phải xác thực Key trước khi mở nút.
  Test chính sách/provider/UI, kết nối HTTPS thật và Whisper cache offline đã đạt;
  chưa ngắt card mạng thật hoặc thử trên một máy Windows sạch khác.
- [-] F21: Ứng dụng quản lý riêng `ungdungquanlykey` cho chủ sở hữu: xem/sửa Sheet, tạo Key,
  gia hạn/trạng thái/reset thiết bị; API quản trị có xác thực riêng và kiểm tra revision.
  Đã kiểm thử local; đã có URL trong cấu hình máy, còn xác minh deployment và quyền truy cập Google thực.
  1.1.0: Gen Key chống trùng, cấp Key dòng trống với revision, lịch chọn ngày và tự tính thời gian;
  có test ép trùng, xung đột, lịch/ngày nhuận/vĩnh viễn. Cần deploy Code.gs mới trên Google.
  1.1.1: Gen cục bộ tức thì, đối chiếu qua list cũ, tên tự do/chỉ kiểm tra trùng, lỗi trạng thái cụ thể;
  đã tái hiện Gen legacy lỗi invalid và kiểm tra đối chiếu mới với Google thật. Lưu tên yêu cầu deploy API v3.
  1.1.2: nền bg.png đồng bộ Video.O.T, bảng bán trong suốt/hộp thoại nền đặc; 23 test liên quan và smoke EXE đạt.
  Bản quản lý chính đã cập nhật, giữ settings DPAPI/kết nối; không sửa dữ liệu Google trong lần cập nhật giao diện.
- [-] F20: Đã triển khai bản quyền Sheets/Apps Script, UI VI/EN, chữ ký RSA, DPAPI, một thiết bị,
  ngày/trạng thái do chủ sở hữu nhập, offline có hạn và build thương mại tách khỏi bản phát triển.
  0.3.1: mọi lần mở kiểm tra trước MainWindow, không vào bằng cache trước khi kiểm tra xong,
  báo hết hạn/khóa/thu hồi và tự vào khi online hợp lệ; offline còn hạn phải xác nhận.
  Source/build mặc định đều bắt buộc Key. Đã có URL trong cấu hình máy; còn kiểm thử Google thực.
  Source 0.3.3: nhập/lưu Key một lần, nạp lại và hiện/ẩn Key; Xóa → Lưu mới → Kiểm tra,
  không xóa ô sau xác thực, giữ proof khi nhập lại Key cũ. 123 test đạt; **chưa build theo yêu cầu**.
  Người dùng đã cung cấp ảnh kích hoạt thật thành công; QA tự động dùng Key giả, không sửa binding khách.
- [-] F17: Đã có lockfile, spec/build script, portable EXE, guide/notices và smoke kiểm tra trên máy phát triển.
  Cần máy Windows sạch khác, bộ codec/thiết bị rộng hơn và quy trình ký số trước phân phối rộng.

## Mở rộng sau MVP

- [x] F26B (0.5.0): tải Douyin bằng phiên khách trình duyệt riêng, không tài khoản/cookie cá nhân;
  tải thật đúng video modal 37:01,7, giải mã hình/tiếng đầu/giữa/cuối đạt. TikTok không tài khoản đạt.
  2026-12-02 tìm thêm 8 link: **8/8** MP4 hoàn tất, 8 profile khách riêng, audit video/audio đầu/giữa/cuối đạt.
  Đã tích hợp provider/worker, bỏ nút cookie, dùng Deno đóng gói thay Node; UI VI/EN/tải thật/hủy đạt.
  Build/kiểm tra EXE/ZIP + native gate đạt; chưa kiểm tra máy/IP khác. Xem `24-douyin-download.md`.
- [ ] F10: Piper CLI, voice tiếng Việt, giấy phép voice, nghe thử và đo duration.
- [ ] F10C: Đọc giọng Windows OneCore (WinRT `Windows.Media.SpeechSynthesis`) để dùng giọng Việt offline
  "Microsoft An" cài từ Cài đặt Windows; System.Speech hiện chỉ thấy giọng SAPI 5. Giảm phụ thuộc Edge online.
- [-] F11B: Đã có phân vai thủ công/giọng theo cue (F33); còn lip-sync, tự nhận diện người nói
  và công cụ biên tập timeline giọng. Chưa suy ra các phần còn lại đã hoạt động.
- [ ] F12B: Online translation/Azure có API key và opt-in; Edge không cần API key.
- [ ] F13: WASAPI loopback, chọn thiết bị, bounded queue và Stop cleanup.
- [ ] F14: Live ASR/dịch, overlap/dedup, p50/p95/drop benchmark.
- [ ] F15: TTS live có routing tránh vòng lặp.
- [-] F16: Đã có checkpoint resume, draft, revision và queue nhiều job (F24); chưa có timeline đồ họa, SQLite.
- [x] F24: Chạy nền nhiều video theo dây chuyền tài nguyên (tải 2, nhận dạng/dịch/giọng đọc/xuất 1), tối đa 3 video
  cùng lúc; hộp Tác vụ kéo thả ưu tiên, tạm dừng/chạy tiếp/xóa; xem tiến độ trực tiếp từ Tác vụ/Lịch sử; đóng cửa sổ
  hỏi thu nhỏ xuống khay hay đóng hẳn; khôi phục tác vụ dở ở lần mở sau. Đã test local; chưa đo với model thật nhiều
  video cùng lúc. Xem `22-background-queue.md`.
  2026-12-01: đã sửa Đóng hẳn không hủy edit/export và resume trước thread-finished làm queued→failed.
  Ba ca regression mới bằng worker thật đạt; 187 Python + 25 JavaScript đạt, EXE 0.3.3 đã build/kiểm tra và cập nhật.
- [ ] F18B: Export profiles, diarization/tách nhạc.
- [-] F19A: Nút i/Kiểm tra/Tải xuống cho Hy-MT3 1.8B, NLLB 600M, M2M100 418M trong Cài đặt AI;
  tải file ghim commit vào cache Hugging Face, đối chiếu kích thước, xác nhận trước khi tải.
  Đã test local và kiểm tra metadata/file nhỏ thật; chưa tải trọn model lớn trên máy thật.
- [ ] F19B: Tích hợp ba model vào pipeline dịch và cho phép chọn: Hy-MT3 qua llama.cpp/Ollama
  (GGUF, prompt riêng của Tencent), NLLB/M2M100 qua CTranslate2 (cần tokenizer sentencepiece).
  NLLB là CC-BY-NC-4.0: không bật trong bản thương mại nếu chưa có giấy phép khác.
- [x] F23A: Đăng bán tự động qua nút "Nền tảng" (header) và "Đăng lên nền tảng" (bước 07): TikTok,
  Facebook Fanpage (Meta Business Suite), Facebook trang cá nhân. App tách hashtag từ tiêu đề, cho sửa
  caption (giữ riêng từng nền tảng), lưu `publish/<nền tảng>.txt`, sao chép clipboard, mở thư mục MP4 và
  trang đăng trên trình duyệt mặc định; người dùng tự tải lên, dán và bấm Đăng/Lên lịch. Không đăng nhập,
  không gửi dữ liệu, không tự bấm; khóa khi đang xử lý, mất mạng chỉ khóa mở trang đăng.
  Đã test local và kiểm tra ba URL trả HTTP 200; chưa đăng thử bằng tài khoản thật.
- [x] F22B: Trạng thái mạng dạng chấm màu cạnh Video.O.T, bỏ nút Kiểm tra kết nối (cửa sổ chính, Bản quyền);
  đỏ kèm lời nhắc kiểm tra Internet khi mất mạng, bấm chấm để kiểm tra lại.
- [ ] F23B: API TikTok chính thức chưa triển khai. Fanpage/YouTube hiện chuyển sang OpenClaw (F67)
  theo yêu cầu chủ sản phẩm; không còn theo định hướng chỉ dùng API của ghi chú cũ.

Ưu tiên kiểm chứng tiếp: giọng nói tự nhiên/nhiều ngôn ngữ, video dài, codec và máy sạch.
Bằng chứng hiện có ở `13-validation.md`; không suy ra chất lượng AI tổng quát từ một clip mẫu.
