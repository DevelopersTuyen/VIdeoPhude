# Đăng bài bằng OpenClaw

Nguồn local, cập nhật 2026-12-07. Thay luồng OAuth/API bằng OpenClaw theo yêu cầu chủ sản phẩm.
Chưa build product; gói 0.5.11 đã phát hành chưa chứa thay đổi này.
Đã thêm TikTok, nhiều Fanpage và lệnh Telegram; xem [tài liệu 55](55-multi-platform-telegram.md).
Luồng từng bước/thời gian và hàng đợi lần lượt theo nơi đăng: [tài liệu 56](56-publishing-workflow.md).

Nguồn cập nhật 2026-12-08: Fanpage dùng các bước native trong cùng browser riêng (chọn tệp, điền caption,
chuyển các màn Reel, kiểm tra Public/AI, Post một lần và tìm permalink), không gọi model cho prepare/publish/verify.
OpenClaw CLI/cấu hình vẫn dùng để quản lý tích hợp và vùng staging. YouTube/TikTok vẫn cần model.
Gợi ý thêm WhatsApp được bỏ qua bằng Lúc khác, không thay cài đặt tài khoản. Không tự đóng hộp thoại lạ.
Một bản soạn thử trên Phim ngắn hay đã hoàn tất, link thật và tác vụ gốc completed/100%; có hỗ trợ chuẩn bị trong QA.
Chưa chứng minh model tự đăng hay toàn pipeline mới từ đầu đạt; xem bản ghi 2026-12-08 tại `13-validation.md`.

## Cách dùng

1. Vào **Nền tảng → Đăng bằng OpenClaw → OpenClaw & nơi đăng**. Có hướng dẫn ngay trong cửa sổ,
   hai tab tiếng Việt/Anh, đọc được khi offline.
2. Bấm **Cài đặt OpenClaw / model** (cũng có trong **Cài đặt AI**). Bấm Kiểm tra để xem Node/OpenClaw.
   Thiếu Node thì bấm Tải Node.js, cài và mở lại app để nhận PATH; bản npm đã đối chiếu cần Node 24.16+ ở nhánh 24,
   hoặc 26.1+. Thiếu OpenClaw thì bấm **Tải và cài OpenClaw** và xác nhận. Bộ chạy npm 2026.11.1 được cài vào
   `runtimes/openclaw/<id>/`, không cài toàn cục hay tạo Gateway/service. Download chỉ bắt đầu khi bấm xác nhận.
3. Chọn **Ollama chạy trên máy**: khởi động dịch vụ, lấy danh sách/chọn model; có nút tải/nạp model nếu cần.
   Hoặc chọn **API tương thích OpenAI**, nhập Base URL, model và API key riêng. Bấm **Lưu cấu hình model**;
   CLI xác nhận cấu hình hợp lệ rồi mới giữ con trỏ mới. Bấm **Kiểm tra model / công cụ** để gửi một yêu cầu thử.
   Phép thử không chứa video/caption/tài khoản, không đăng bài; API online có thể tính phí.
   Không cần Facebook App ID/App Secret, Google OAuth client hoặc Apps Script.
   Người đã có OpenClaw tự cấu hình vẫn có thể dùng hai ô đường dẫn nâng cao; không bắt buộc thiết lập lại bằng UI.
4. Bấm **Mở Facebook/YouTube/TikTok để đăng nhập**. Đăng nhập trong trình duyệt riêng vừa mở từ Video.O.T;
   đăng nhập ở trình duyệt thường không đồng nghĩa phiên này đã đăng nhập. Chủ tài khoản tự xử lý 2FA/CAPTCHA.
5. Nhập đúng tên hiển thị và URL Fanpage/kênh/@TikTok, bấm **Thêm nơi đăng mới**. Không dùng URL nhóm, bài viết hoặc video.
   URL trùng báo rõ trang đang lưu, không đổi tên/ghi đè trang cũ; thêm xong xóa trống form và chọn dòng mới.
   Chọn nơi đã lưu và bấm **Kiểm tra nơi đăng (không đăng bài)**.
   Facebook chuyển sang đúng Page và mở composer trống để kiểm tra tên tư cách/editor đã tải đủ;
   không nhập nội dung/tải video/đăng bài, giữ bản soạn có sẵn. YouTube/TikTok vẫn kiểm tra qua model.
6. Qua **Soạn & lên lịch**: bấm **Chọn video…** để mở ngay danh sách tác vụ đã hoàn thành, tìm theo tên,
   chọn dòng/bấm đúp hoặc bấm **Dùng video này**. Danh sách đọc thư mục kết quả hiện cấu hình,
   mới nhất trước và dùng export hiện tại của từng tác vụ. Không cần mở thư mục hay mở lại Lịch sử.
   **Chọn tệp từ máy…** vẫn cho dùng tệp ngoài. File xuất bị xóa/di chuyển không tự đổi sang bản gốc.
   Chọn đích đăng, sửa tiêu đề/mô tả/hashtag, khai báo YouTube,
   hẹn giờ nếu cần, đồng ý giao OpenClaw và xác nhận. Có thể chọn nhiều đích, xử lý lần lượt.
7. Giữ máy và ứng dụng hoạt động, có mạng và bản quyền hợp lệ. Xem **Lịch & kết quả đăng**.
   Để đổi giờ đã lưu, chọn dòng → **Giờ đăng mới** → **Lưu giờ đăng**. Chọn giờ tương lai;
   chỉ sửa lịch chưa chạy/chưa có khả năng đã đăng. Giữ cùng ID/video/caption, không tạo thêm bài.

Lịch chạy trên máy khách, không chạy trên server khi máy tắt. Đóng hộp thoại không dừng lịch;
thoát hẳn thì dừng. Mở lại quá giờ cần bấm Tiếp tục. Không có đăng nhập tự động hoặc vượt xác thực.
TikTok dùng cùng hàng đợi OpenClaw, nhận URL hồ sơ @handle và quyền Công khai/Riêng tư.
Nhiều Fanpage được xử lý lần lượt; phải có quyền đăng với từng Page trong phiên đang dùng.
Luồng này đã kiểm tra local, chưa kiểm chứng đăng thật YouTube/TikTok/nhiều Page.

## Cấu trúc và dữ liệu

- `providers/openclaw.py`: gọi Node + OpenClaw argv, không chạy shell; quản lý Chromium riêng,
  kiểm tra CLI, lượt chuẩn bị/đăng/đối chiếu, staging video và đọc trang kết quả qua CDP loopback.
- `providers/social_browser.py`: mở composer Facebook hiển thị, bỏ control ẩn/clipped và chờ dialog thật;
  không chọn file/nhập caption/bấm Đăng.
- `providers/facebook_session.py`: xử lý tab cũ giữ phiên tư cách, hai bước chuyển đúng Page,
  kiểm tra URL/heading/Quản lý trang/editor/actor, bảo vệ draft; không chạy model generate ở prepare Facebook.
- `providers/browser_tabs.py`: kiểm tra và dọn tab nền tảng an toàn, chọn một tab làm việc,
  chờ close hoàn tất và giữ draft/tệp/upload/login. Không đóng tab ngoài nền tảng hoặc browser thường.
- `storage/openclaw.py`: đường dẫn CLI/config, thời gian chờ, kiểm tra URL nơi đăng.
- `providers/openclaw_setup.py`, `ui/openclaw_settings.py`: cài bản npm riêng, lưu/validate model,
  quản lý Ollama và thử tool calling qua native Ollama hoặc API tương thích; tiến trình/request chạy worker.
- `services/social.py`, `storage/social.py`: hàng đợi/lịch, bản video riêng và SHA-256,
  metadata/receipt bằng cơ chế DPAPI hiện có, trạng thái tránh đăng trùng.
- `ui/social_controller.py`: worker Qt chạy lịch và dọn trình duyệt khi thoát; UI không gọi model trên main thread.
- `ui/social_dialog.py`, `ui/social_guide.py`, `ui/i18n.py`: cài OpenClaw, nơi đăng, lịch/kết quả và hướng dẫn VI/EN.
- `services/telegram_publishing.py`: menu chủ chat dùng chung SocialEngine, ý định xác nhận/replay
  và trả link từng nơi; không chạy network trên Qt main thread.

`config/openclaw.json` chỉ lưu đường dẫn/thời gian chờ, không lưu API key model.
Thiết lập từ UI tạo từng phiên bản dưới `.private/openclaw-ai/<id>/`: `openclaw.json` không chứa key rõ,
`profile.json` chứa nguồn/endpoint/model/context và `credentials.bin` bảo vệ key bằng Windows DPAPI.
Key được truyền riêng qua environment cho đúng config của lượt CLI; đổi nguồn lúc đang kiểm tra không trộn key giữa dịch vụ.
Để trống ô key giữ key cho cùng nguồn/endpoint; đánh dấu Xóa key rồi Lưu để bỏ key trong cấu hình mới.
Config cũ vẫn giữ để khôi phục; xóa key hiện tại không phải xóa sạch mọi bản sao riêng trên đĩa.
Nếu dùng file ngoài, OpenClaw tiếp tục quản lý credential của file đó; app không tự nhập/sửa key của nó.
Video.O.T không sửa cấu hình gốc: tạo overlay công khai có tên riêng bên cạnh nó để `$include`
được OpenClaw chấp nhận, xóa overlay sau lượt chạy. Thư mục chứa config cần có quyền ghi.
Yêu cầu của mỗi lượt lưu dưới `.private/openclaw-runs/`. State OpenClaw dùng thư mục tạm riêng
`vot-oc-*` để tránh vấn đề SQLite Windows với đường dẫn state lồng sâu, đồng thời cung cấp
cùng cấu hình browser cho service nạp lại. Không sao chép secret gốc sang cấu hình điều khiển.
Sau khi CLI dừng, ứng dụng dọn state của chính lượt đó; nếu Windows còn khóa file có thể còn thư mục tạm.
Hồ sơ đăng nhập Chromium nằm trong `.private/openclaw-browser/`; đây là dữ liệu riêng, không đưa vào gói khách/Git.
Video staging nằm trong thư mục `uploads` an toàn do bản OpenClaw npm hiện có cung cấp.

Chỉ bật công cụ browser cho lượt chạy và ghim hồ sơ `video-ot`/host. Nội dung trang/caption là dữ liệu,
không phải lệnh hệ thống. Đây là giới hạn công cụ của lượt tích hợp, không phải sandbox bảo đảm cô lập toàn bộ máy.
Nếu model OpenClaw là dịch vụ online, nội dung và thông tin trang cần thiết có thể được gửi tới dịch vụ đó,
có thể phát sinh phí; UI yêu cầu đồng ý trước khi tạo lịch. Chỉ tạo cấu hình model khi bấm Lưu,
chỉ tải khi xác nhận; không tự dùng tài khoản khách.

## Kết quả và khôi phục

Ứng dụng chủ động mở trang trước khi gọi model: vào trang đăng nhập khi bấm mở Facebook/YouTube/TikTok,
vào URL nơi đăng đã lưu khi chuẩn bị/đăng, và mở permalink hợp lệ khi kiểm tra kết quả đã có link.
Lượt tự động kiểm tra các tab Facebook/YouTube/TikTok và tab trắng trong browser riêng,
đóng tab cũ an toàn, giữ một tab làm việc và dùng lại ID đó qua các Page. Chờ tab đóng thật rồi mới điều hướng.
Tab có draft/tệp/upload/login/hộp thoại không rõ không bị đóng hoặc điều hướng; dừng trước dispatch và báo lỗi.
Tab không thuộc nền tảng không bị dọn. Mở trang thủ công vẫn giữ luồng riêng cho đăng nhập/xác thực.
Đưa tab làm việc lên trước, chờ document tải rồi kiểm tra Page/actor trước khi giao AI.
Request ghi `browser_target_id`; prompt yêu cầu mọi snapshot/act/upload/navigate cùng targetId, không mở thêm tab,
và mở permalink trên tab đó. Kiểm tra lại số/ID tab nền tảng ngay trước dispatch; thay đổi bất ngờ thì dừng.
Đây là kiểm tra native trước lượt và hướng dẫn cho agent, không phải sandbox cưỡng chế mọi browser tool call của model.
Vì vậy không phụ thuộc model tự rời about:blank. Nếu điều hướng lỗi hoặc quá 15 giây ở bước CDP,
dừng lượt đó với thông báo và không gọi model tiếp. Trang yêu cầu đăng nhập/CAPTCHA vẫn do chủ tài khoản xử lý.

Trước khi gửi video có lượt chuẩn bị và đối chiếu URL/tên trang đích.
Prompt cung cấp mẫu JSON đầy đủ với version số và request/action/đích cố định; trạng thái mặc định blocked.
Prepare YouTube/TikTok chỉ đọc tabs + snapshot/text, không click/evaluate/upload/publish.
Facebook prepare dùng DOM trực tiếp: refresh tab cũ nếu không có draft/hộp thoại khác,
Switch/Chuyển đúng Page qua hai bước, mở composer trống, chờ editor/actor và Quản lý trang.
Chặn tên actor sai, bản soạn có chữ/tệp, trang cá nhân hoặc giao diện chưa tải đủ.
Không nhập nội dung/tải/đăng bài, tương tác nội dung hoặc đổi cài đặt. Đoạn văn "Account is ready"
không thay thế receipt JSON và không đủ để ứng dụng chuyển sang đăng video.
Đã kiểm tra luồng prepare trên phiên Facebook/Fanpage thật ngày 2026-12-07: sau sửa mẫu phản hồi,
model trả ready/none và DOM đích khớp, 2 tool calls/0 lỗi, tổng 265,11 giây.
Đây là bằng chứng kiểm tra nơi đăng; upload/publish thật chưa được kiểm chứng trong lượt QA này.
Lượt publish kiểm tra lại tư cách; ngay trước dispatch agent mới ghi attempted/`committing`.
Preflight lỗi trước dispatch không bị đánh dấu đã có khả năng đăng. Nếu mất phản hồi hoặc thoát giữa chừng,
giữ kết quả chưa rõ, không tự bấm đăng lại. **Kiểm tra** chỉ tìm bài đã có; không tải/đăng thêm video.

Nút **Chạy lại / tiếp tục** áp dụng cả tác vụ bị lỗi, tạm dừng và chưa rõ kết quả.
Nếu checkpoint cho biết chưa gửi lệnh đăng (hoặc case cũ dừng 5%/interrupted không có session), cho thử lại trực tiếp.
Nếu lệnh có thể đã gửi, mở đúng Fanpage/kênh bằng nút bên cạnh hoặc Kiểm tra kết quả trước.
Chỉ xác nhận **Đã kiểm tra: chưa có bài** khi đã kiểm tra thực tế; lúc đó Retry dùng lại cùng lịch/video/nội dung.
**Quay lại** giữ nguyên uncertainty. Nút **Chưa có bài · cho phép chạy lại** chỉ chuyển về tạm dừng để bật Retry,
không tự đăng ngay. Lịch đã có remote ID chỉ tiếp tục kiểm tra kết quả, không đăng lại.
Publisher ghi checkpoint prepare riêng; lỗi/hủy ở lượt đọc không làm mất khả năng thử lại an toàn.
Mở kênh/Fanpage dùng URL thật đã lưu trong browser đăng nhập riêng; thao tác này không gọi model.

Phần trăm là các mốc chuẩn bị/đã giao đăng/đối chiếu, không phải phần trăm byte của thao tác trình duyệt.
Ở mốc 5% UI ghi **Đang chuẩn bị / kiểm tra AI**. Dòng chi tiết cập nhật bước thực tế
(kiểm tra CLI, dịch vụ model, mở trang, chờ AI) và thời gian bước/tổng mỗi 2 giây.
Không tự tăng phần trăm hoặc suy ra thời gian còn lại khi chưa có dữ liệu tải lên thực tế.
Với profile Ollama do ứng dụng quản lý, kiểm tra `/api/tags` và `/api/show` trước agent,
chỉ đọc metadata, không tải/nạp/generate; lỗi nêu đúng endpoint để sửa ở Cài đặt OpenClaw/model.
Kiểm tra đúng cổng dịch vụ của từng máy, không đổi mọi máy sang cổng đo được ở máy phát triển.
Native Ollama dùng `params.num_ctx` theo context đã chọn, `num_predict=4096`, thinking off;
overlay bổ sung cả profile cũ, không sửa file gốc. Công cụ browser được gửi trực tiếp, tắt tool-search trung gian.
Model local vẫn có thể mất thời gian đáng kể: QA Qwen3.5:4b thực tế mất tổng 92,04 giây xử lý hai lượt
cho chẩn đoán browser status đơn giản trên máy hiện tại; không phải dự đoán thời gian đăng video.
Chỉ 100% khi nhận permalink hợp lệ và đọc được trang video có tên/nội dung phù hợp.
AI nói thành công nhưng không có bằng chứng trang vẫn cần kiểm tra. Đây là đối chiếu DOM,
không phải xác nhận bằng API nền tảng; giao diện đổi, video riêng tư hoặc nội dung ngắn có thể cần kiểm tra thủ công.

Các lịch API cũ chưa chạy được tạm dừng, giữ để kiểm tra lịch sử. Không tự chuyển lịch/API token cũ sang OpenClaw.
Mẫu `social-auth/` và tài liệu 53 chỉ giữ tham chiếu lịch sử; controller/spec hiện tại không dùng/đóng gói mẫu đó.
Bỏ nơi đăng chỉ xóa metadata ở ứng dụng, không đăng xuất cookie trình duyệt.

## Giới hạn kiểm chứng

Nguồn 2026-12-08 đã chuyển riêng việc chọn tệp Fanpage sang `providers/facebook_upload.py`:
chỉ input video trong đúng composer/tab/actor, xác nhận change đúng tệp và preview bằng DOM.
Đã thử chọn video thật trên Page Phim ngắn hay, khung video xuất hiện/nút Tiếp bật; chưa bấm Tiếp hoặc Đăng,
chưa đo upload mạng hoàn tất. Sau bước này model được yêu cầu giữ bản soạn và không upload lại.
Chọn tệp đạt không chứng minh model tự điền caption/gửi bài đạt; YouTube/TikTok chưa đổi adapter chọn tệp.

Facebook có thể gắn `role=dialog` cho cả composer và thanh tiêu đề bên trong. Guard bỏ qua riêng tiêu đề
`Tạo bài viết`/`Create post` khi composer bao ngoài đã có editor; skeleton độc lập/hộp thoại khác vẫn chặn.
Đã thử lại native prepare và publish preflight thật ngày 2026-12-08, dừng trước giao lệnh agent,
không coi đó là bằng chứng upload/đăng thành công. Không cần xóa Page hoặc đăng nhập lại để sửa lỗi nhận diện này.
Nếu model trả xác nhận sai JSON/version/request/action/status, ứng dụng giữ trạng thái chưa rõ,
báo mã chẩn đoán và lưu mã lý do giới hạn ở `.private/openclaw-runs/<ref>/diagnostic.json`;
không lưu phản hồi model thô trong diagnostic, không nới điều kiện thành công hoặc tự đăng lại.

Đã nhận diện bản npm OpenClaw **2026.11.1** trên máy phát triển; bản standalone EXE, WSL/remote browser chưa hỗ trợ.
Tích hợp có kiểm tra cờ CLI và cấu trúc runtime upload; bản OpenClaw khác có thể yêu cầu cập nhật adapter.
Đã thử CLI/config, Chromium thật, UI Windows VI/EN; kiểm thử hợp đồng dùng fixture local.
Ngày 2026-12-07 đã thêm Qwen3.5:4b local thật qua OpenClaw gọi browser status thành công trong profile QA,
không phải lượt đăng lên Facebook/YouTube. Kết quả và giới hạn kiểm tra chốt ở `13-validation.md`.

Máy phát triển đã có profile model OpenClaw local. Ngày 2026-12-07 chủ tài khoản cho phép đăng thử:
đã hoàn tất **một Reel Facebook thật có operator hỗ trợ trực tiếp**, đúng video/caption/Công khai,
đối chiếu permalink/DOM/video qua provider thật và lưu completed/100%, receipt operator_assisted.
Model tự đăng vẫn chưa đạt: bản prompt chung chỉ đọc rồi blocked; sau tách mode đã click nhưng lặp ref nút ẩn.
Sau chẩn đoán lịch lỗi 2026-12-07, native prepare đã kiểm tra **bốn Fanpage thật** trong browser đang mở,
chuyển đúng tư cách/mở composer đầy đủ/đóng bản soạn trống đạt. Giữ nguyên accounts/queue/sessions.
Không upload hoặc đăng video mới trong lượt này. Lịch Phim cũ 50% vẫn uncertain, không tự retry.
Các lỗi CLI mới có diagnostic ref và summary riêng không chứa stdout/stderr/error thô.
Chưa khẳng định đăng tự động hoàn toàn hoặc vận hành thương mại ổn định; chưa thử YouTube/TikTok bằng tài khoản thật.
Xem bằng chứng và giới hạn ở `13-validation.md`; không dùng bài có operator hỗ trợ làm chứng nhận AI tự đăng đạt.
