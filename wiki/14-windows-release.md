# Bản Windows portable

## Bản sản phẩm 0.5.12 — 2026-12-14

Đã build và kiểm tra **Video.O.T 0.5.12**, build `release-0.5.12-20261214-210145`.
Gồm thư viện giọng có tên, VieNeu SDK 3.8.7/25 giọng Việt (có Adam bựa), Piper offline,
quản lý/tải/nghe/lọc vùng miền và các sửa lỗi Fanpage từ nguồn local trước.

- Gói gửi khách: `dist/Video.O.T-0.5.12-Windows-x64-20261214-210659.zip` — **322,711,360 byte**, 548 file.
- Bản local: `dist/VideoAIStudio/Video.O.T.exe`; alias `VideoAIStudio.exe` cùng nội dung.
- Candidate kiểm tra: `dist\release-20261214-210221-2ac660\VideoAIStudio`.
- ZIP SHA-256: `316c806d5ada2b1e9791fde4c0c1ec5678de7e6f3c981c8819f4c2f2bbdf70cf`.
- EXE SHA-256: `da7d06b32ca1af946aed2094f31faca73fb11d269a62bf5175c87112c1462423`.
- **1082 test đạt**, Ruff/format 225 file, pip check; 136 module trong EXE khớp source.
- Candidate, ZIP giải nén mới và portable local đều qua diagnostics có giọng Windows/Whisper base CPU,
  UI Việt/Anh, thư viện 25 giọng, artwork/decoder/FFmpeg, cổng offline và startup yêu cầu Key bằng hồ sơ sạch.
- Không kèm Key/Token/profile/config riêng hoặc trọng số VieNeu/Piper/Whisper/Ollama. Model OCR PP-OCR có sẵn.
  VieNeu tải chung ~617 MiB trong thư viện sau khi cài. Thông tin bản build: `dist/LATEST_PRODUCT.json`.
- Cấu hình/nháp/model/output hiện có giữ nguyên; 4857 file riêng không đổi khi build.
  Portable giữ 6 file dữ liệu ngoài phần chương trình; bản chương trình cũ ở `dist\rollback-before-0.5.12-20261214-210920`.

Giải nén **toàn bộ** ZIP rồi mở `Video.O.T.exe`, giữ `_internal` bên cạnh.
Mã provider VieNeu lấy từ PYZ + helper trong bundle đã tạo WAV Adam bựa offline dưới ngữ cảnh DLL Windows
giống frozen; đây là kiểm tra thành phần, không phải thao tác xuất VieNeu toàn luồng trong EXE đã kích hoạt.
25 giọng/model thật đã kiểm trên nguồn trước. Chưa kiểm trên máy khách sạch độc lập, chưa xác minh GPU VieNeu
hoặc đăng thật YouTube/TikTok trong lần đóng gói này. Không khẳng định mọi tài khoản/nền tảng luôn đăng được.

## Lịch sử 0.5.11 (2026-12-05)

Đã đóng gói bản thương mại **0.5.11**, build `rebuild-0.5.11-20261205-235951`.
Gồm Edit video/timeline, tạo video từ ảnh và mẫu bình luận đọc, nền phụ đề tự co giãn bằng OCR local,
tải album Douyin ghép với nhạc gốc, khung che/chữ chỉnh được và xuất bộ ảnh album theo revision.

**782 kiểm thử Python + 37 kiểm thử API đạt**; Ruff check/format 178 file và pip check đạt.
102 module trong EXE khớp mã nguồn. Candidate, bản portable hiện có, lần khởi động lặp
và ZIP giải nén mới đều đạt diagnostics và cổng bản quyền trên Windows bằng hồ sơ mới.
OCR ONNX CPU đi kèm, nền phụ đề, ghép ảnh/nhạc, pixel khung che/chữ, bố cục ảnh-video,
UI VI/EN và thao tác timeline đã được kiểm tra trong EXE; Whisper base CPU, Windows TTS,
decoder/FFmpeg/Deno, ảnh nền/logo/QR và các cổng offline vẫn đạt.
Codec WebP và Pillow binary trong gói đã giải mã được 6 ảnh album thật bằng wrapper cùng phiên bản;
đây là kiểm tra thành phần, không phải lượt tải album qua EXE. Log `logs/bundled-webp-0511.json`.

ZIP gửi khách: `dist/Video.O.T-0.5.11-Windows-x64-20261205-235951.zip` — 324,703,909 byte, 549 file.
Giải nén toàn bộ rồi mở `Video.O.T.exe`; giữ nguyên `_internal` bên cạnh.
Bản local `dist/VideoAIStudio` và alias đã cập nhật, giữ nguyên cấu hình/Key/output/draft/cache/ý tưởng.
ZIP không chứa Key, Token, cookie/profile hay cấu hình cá nhân. Có dữ liệu model OCR PP-OCR đi kèm;
không kèm trọng số Ollama/Whisper. Source build policy đã được khôi phục sau đóng gói.

- EXE SHA-256: `6ba4c5d52a28776ab34454d84a93086342f9730adac8cb8211e4e3f17974068a`.
- ZIP SHA-256: `d116bba2ee089982560c7b2cab1020ffb36f621af86ece1acdf9cd4f9b9e8b5f`.
- Manifest: `dist/LATEST_PRODUCT.json`; báo cáo EXE: `logs/rebuild-0.5.11-20261205-235951-*.json`.
- Kiểm thử nguồn: `logs/release-0511-regression.txt`, `.xml`, `logs/release-0511-api-tests.txt`;
  diagnostics nguồn: `logs/authoring-source-0511.json`.

Giới hạn: giải nén mới trên máy phát triển, chưa thử trên một máy khách sạch độc lập.
Album Douyin thật và model vision đã kiểm tra ở lượt nguồn trước; diagnostics EXE dùng tài nguyên tạo tại chỗ,
không tải bài mạng hay gửi Telegram thật. Chưa xác minh suy luận NVIDIA trên máy khách hoặc toàn bộ nguồn
Douyin/Rednote/TikTok. Tham chiếu: `47-video-editor.md` đến `52-editable-cover.md`.

## Lịch sử 0.5.10

Product **0.5.10**, build `rebuild-0.5.10-20261205-090726` (2026-12-05, giờ Việt Nam), đã hoàn thành.
Bot gửi thêm tiêu đề/hashtag trả lời video đã gửi, hai nút Sao chép và nút nhận/gửi lại chữ riêng.
Ưu tiên bài đăng lưu sẵn hoặc AI local từ đúng revision phụ đề; có cache, ngân sách chờ 90 giây
và fallback metadata. Luồng phần chữ không chặn nhận lệnh/upload, không gửi lại video khi retry chữ.
Tác vụ cũ dùng `/status` → Nhận / gửi lại tiêu đề & hashtag. Xem `46-telegram-post-text.md`.

665 Python + 37 API đạt; Ruff check/format 155 file, pip check và source diagnostics đạt.
81 module EXE khớp source; candidate, portable hiện có, lượt mở/đóng lặp và ZIP giải nén mới
đều qua diagnostics và native license gate. Kiểm tra mới gồm menu/nhãn phần chữ VI/EN,
chuỗi clipboard theo UTF-16 và không gọi Telegram trong diagnostics. Kiểm tra Whisper base CPU/checkpoint,
Windows TTS, FFmpeg/pixel phụ đề, Deno/decoder, theme/background/logo/QR và offline gates vẫn đạt.
Key/config/cache/output/draft/ý tưởng/phiên đăng nhập giữ nguyên; source build policy đã khôi phục.

ZIP gửi khách: `dist/Video.O.T-0.5.10-Windows-x64-20261205-090726.zip` — 252,619,080 byte, 519 file.
Giải nén toàn bộ rồi mở `Video.O.T.exe`, giữ `_internal` bên cạnh. Bản local `dist/VideoAIStudio`
và alias đã cập nhật. ZIP không chứa Key, Token, cookie/profile riêng, config khách hoặc trọng số model.

- EXE SHA-256: `7cb24ffa85d2eb7c1990f45479a019677b6088dbb50fb68ce38d4a7c2a02f4cb`.
- ZIP SHA-256: `3b536781da75f7e79ecd0a2321bbdcf3c264eb5cc682a19fa673057d6bdddd98`.
- Manifest: `dist/LATEST_PRODUCT.json`; báo cáo EXE: `logs/rebuild-0.5.10-20261205-090726-*.json`.
- Nguồn: `logs/release-0510-regression.txt`, `.json`, `logs/release-0510-api-tests.txt`,
  `logs/post-source-smoke.json`, `logs/telegram-post-local-ai.json`.

**Giới hạn:** payload Telegram/model được kiểm tra bằng fixture/MockTransport; Qt/FFmpeg/MP4 dùng thật.
Qwen 3.5 4B thật đã sinh đề xuất từ phụ đề mẫu, phép kiểm tra sau đó dùng cache thật và API giả lập.
Chưa xác minh tin nhắn/nút bằng bot thật, không dùng Token khách. Hashtag là gợi ý cần xem lại,
không phải trend đã xác minh. Các giới hạn nguồn Douyin/Rednote/TikTok và NVIDIA thật chưa đổi.


## Lịch sử 0.5.9

Product **0.5.9**, build `rebuild-0.5.9-20261205-000327` (2026-12-05, giờ Việt Nam), đã hoàn thành.
Tên tác vụ theo ngày giờ tạo/thời lượng/tiêu đề, lưu manifest và dùng trong Tác vụ/Lịch sử/Telegram;
giữ khi mở lại/tiếp tục/xuất sửa, tương thích tác vụ cũ. Chọn Douyin/Rednote trong Khám phá hiện
Kiểm tra đăng nhập/Mở trình duyệt đăng nhập. Phiên riêng lưu và dùng lại khi tìm, có khóa profile,
worker/hủy/offline và VI/EN. Chi tiết ở `45-task-names-and-platform-login.md`.

648 Python hồi quy và 37 API bản quyền đạt. Ruff check/format 153 file, pip check và source diagnostics đạt.
80 module EXE khớp source. Candidate, portable hiện tại, lượt mở/đóng lặp và ZIP giải nén mới đều đạt
diagnostics và native license gate. Sáu cờ mới xác minh nhãn tác vụ/round-trip manifest, điều khiển đăng nhập,
provider dùng phiên lưu, VI/EN tại chỗ và không gọi mạng đăng nhập trong diagnostics.
Các kiểm tra Whisper base CPU/checkpoint, Windows TTS, FFmpeg/pixel phụ đề, decoder/Deno,
theme/hình nền/logo/QR, Telegram UI và offline gates vẫn đạt.
Không kích hoạt Key khách; Key/config/cache/output/draft/ý tưởng/phiên riêng giữ nguyên.
Source build policy đã khôi phục sau đóng gói.

ZIP gửi khách: `dist/Video.O.T-0.5.9-Windows-x64-20261205-000327.zip` — 252,607,645 byte, 519 file.
Giải nén toàn bộ rồi mở `Video.O.T.exe`, giữ `_internal` bên cạnh. EXE và alias ở `dist/VideoAIStudio`
đã cập nhật. Gói khách không chứa Key, Bot Token, cookie/profile cá nhân, cấu hình riêng hay trọng số model.

- EXE SHA-256: `a31fafa57501842a42f9639f05e918be2cd49b5d57b3d359636834631cf14ed9`.
- ZIP SHA-256: `5513b130970af7dc958ac784973c0aecfd68f0425f3159943deca843dca6b067`.
- Manifest: `dist/LATEST_PRODUCT.json`; báo cáo EXE: `logs/rebuild-0.5.9-20261205-000327-*.json`.
- Nguồn: `logs/release-059-regression.txt`, `.json`, `logs/release-059-api-tests.txt`,
  `logs/login-source-smoke.json`, `logs/discovery-login-native.json`, `logs/task-names-native.json`.

**Giới hạn:** đăng nhập thành công/tìm live bằng tài khoản Douyin/Rednote thật chưa kiểm chứng.
Chromium thật với DOM fixture và cookie thử nghiệm qua restart đã kiểm tra; trang công khai mới
đo được Douyin cần xác minh và Rednote chưa đăng nhập. Đăng nhập không đảm bảo bỏ hạn chế nguồn.
Telegram gửi/nhận thật chưa có Token để kiểm chứng; các phép tích hợp dùng fixture/MP4/Qt thật.
Đã tái hiện Windows khóa tệp khi đọc, bổ sung retry có giới hạn cho thao tác rename nguyên tử;
không retry upload. Tệp khóa lâu vẫn báo lỗi và giữ JSON cũ. Hai kiểm thử file-sharing Windows thật
và hồi quy hiện tại đạt. Chưa quy toàn bộ timeout Telegram lịch sử cho nguyên nhân này;
gửi/nhận Telegram thật vẫn cần bot riêng. NVIDIA inference thật chưa được kiểm chứng.


## Lịch sử 0.5.8

Product **0.5.8**, build `rebuild-0.5.8-20261204-221937` (2026-12-04, giờ Việt Nam), đã hoàn thành.
Telegram riêng từng khách: Token mã hóa Windows DPAPI, ghép một tài khoản bằng mã có hạn,
nhận link/chọn cài đặt, chạy hàng đợi desktop và báo xong/gửi video. Có tạm dừng/tiếp tục,
gửi lại kết quả và khôi phục sau restart. Video lớn tạo bản nhẹ dưới 48.000.000 byte, giữ nguyên gốc.
Máy và Video.O.T cần đang chạy, có Internet và bản quyền hợp lệ; thu xuống khay giữ bot hoạt động.
Hướng dẫn nhập Token riêng trên máy và ghép bot: `44-telegram.md`.

633 Python hồi quy đạt; sau các sửa chốt đã chạy lại 54 ca liên quan và 27 ca Telegram cuối.
37 API bản quyền không đổi đã đạt trước đó. Ruff check/format 148 file và pip check đạt.
78 module trong EXE khớp source. Candidate, portable hiện tại, lượt mở/đóng lặp và ZIP giải nén mới
đều đạt diagnostics EXE và native license gate. Năm cờ Telegram kiểm tra giao diện, mặc định tắt,
ẩn Token, điều khiển ghép tài khoản và VI/EN đều đạt. Các kiểm tra Whisper base CPU/checkpoint,
Windows TTS, FFmpeg/pixel phụ đề, decoder/Deno, hình nền/logo/QR và offline gates vẫn đạt.
Không kích hoạt Key khách; Key/config/cache/output/draft/ý tưởng được giữ nguyên.
Source build policy đã khôi phục sau đóng gói.

ZIP gửi khách: `dist/Video.O.T-0.5.8-Windows-x64-20261204-221937.zip` — 252,594,198 byte, 519 file.
Giải nén toàn bộ rồi mở `Video.O.T.exe`, giữ `_internal` bên cạnh. EXE và alias tại `dist/VideoAIStudio`
đã cập nhật. Gói khách không chứa Key, Bot Token, cấu hình cá nhân hoặc trọng số model.

- EXE SHA-256: `da5cbdde34b48787df9eb61de3f6442d329204325ae49e1f30730066980eb257`.
- ZIP SHA-256: `278e083df694624b3079158ba20cdf7050a7d7b4edea0421adf8d578e7e401bd`.
- Manifest: `dist/LATEST_PRODUCT.json`; báo cáo EXE: `logs/rebuild-0.5.8-20261204-221937-*.json`.
- Hồi quy: `logs/telegram-regression-final.txt`, `logs/telegram-focused-release-final.txt`,
  `logs/telegram-final-check.txt`; UI thật: `logs/telegram-native-ui.json`;
  source diagnostics: `logs/telegram-source-smoke.json`.

**Giới hạn kiểm chứng:** chưa có Token/tài khoản bot thật, nên Telegram HTTP và model trong pipeline tích hợp
dùng fixture. FFmpeg, MP4, Qt/Windows UI, DPAPI, queue/restart và binary đóng gói đã kiểm tra thực tế;
chưa khẳng định gửi/nhận Telegram end-to-end bằng dịch vụ thật. Cần ghép bot riêng rồi thử video ngắn.
Giới hạn tải/tìm của TikTok/Douyin/Rednote không đổi: có thể yêu cầu xác minh hoặc bị nguồn hạn chế.
NVIDIA inference thực và Brave API với Key hợp lệ chưa được kiểm chứng trong đợt này.


## Lịch sử 0.5.7

Product **0.5.7**, build `rebuild-0.5.7-20261204-184436` (2026-12-04, giờ Việt Nam), đã hoàn thành.
Khám phá tìm kết hợp nền tảng/chỉ mục, tìm thêm khi thiếu, sửa từ chung/hashtag và xếp khớp tiêu đề.
Mặc định TikTok + YouTube; vẫn giữ đúng nguồn khi người dùng chọn riêng. Có số video từng nguồn,
điểm khớp metadata và lý do nguồn bị chặn. Chi tiết và giới hạn ở `43-discovery-quality.md`.

606 Python hồi quy và 120 ca liên quan sau chốt CJK đạt; 37 API không đổi đã đạt trước đó.
Ruff check/format 139 file và pip check đạt.
71 module đóng gói khớp source; candidate, portable hiện có, kiểm tra mở/đóng lặp và ZIP giải nén mới
đều đạt diagnostics EXE và native license gate. Diagnostics gồm Whisper base CPU/checkpoint, TTS Windows,
FFmpeg/pixel phụ đề, decoder/Deno, hình nền/logo/QR, offline gates; không kích hoạt Key khách.
Key/config/cache/output/draft/ý tưởng được giữ nguyên; source build policy đã khôi phục sau build.

ZIP gửi khách: `dist/Video.O.T-0.5.7-Windows-x64-20261204-184436.zip` — 252,535,630 byte, 519 file.
Giải nén toàn bộ rồi mở `Video.O.T.exe`, giữ `_internal` bên cạnh. EXE hiện tại và alias ở `dist/VideoAIStudio`
đã cập nhật. Gói khách không chứa Key, cấu hình cá nhân hoặc trọng số model.

- EXE SHA-256: `d4646fe39987d465ef85e61cdb8153156985e17c796f937d86cc2162ea4c0e46`.
- ZIP SHA-256: `06b21be6c22d34a5cb6aa275d90bf8fc33aa0975e65f5fb41527388718b3f3fb`.
- Manifest: `dist/LATEST_PRODUCT.json`; báo cáo frozen: `logs/rebuild-0.5.7-20261204-184436-*.json`.
- Source: `logs/discovery-recall-regression.txt`, `.json`, `logs/discovery-recall-ui-native.json`.

Kiểm tra live source/UI với `video hài`, `phấn phủ`, `video ai`: mỗi từ khóa có 10 YouTube.
TikTok lỗi dịch vụ, Douyin yêu cầu xác minh, Rednote hạn chế IP trên máy QA; chưa chứng minh live đủ cả bốn nguồn.
Điểm khớp không phải phần trăm chính xác nội dung hay độ hot. Brave valid-key API và NVIDIA inference thực
chưa kiểm chứng. Kiểm tra live tìm video là trên source/UI; không gắn nhãn nó là tìm live trong EXE chưa kích hoạt.


## Lịch sử 0.5.6

Bản product **0.5.6**, build `rebuild-0.5.6-20261204-180046` (2026-12-04, giờ Việt Nam), đã hoàn thành.
AI đề xuất nội dung từ phụ đề, TXT lời thoại theo revision; Khám phá tìm video theo từ khóa gốc/Việt/Anh/Trung,
lọc sai chủ đề, thư viện ý tưởng/CSV và chuyển link sang tác vụ mới. Tìm ngầm trên nền tảng dùng browser riêng,
đưa link vào bảng, tự đóng khi xong/hủy/lỗi/offline và kiểm tra cổng đóng trước khi báo 100%.
Sửa cleanup Worker tránh deadlock Qt khi kết thúc tác vụ. UI VI/EN, hình nền/QR/logo đã đóng gói.

571 Python hai ứng dụng + 37 Apps Script API đạt; ruff check/format 137 file và pip check đạt.
70 module trong PYZ khớp source; candidate, bản portable hiện có, lượt kiểm tra lặp và ZIP giải nén mới
đều đạt diagnostics EXE và màn hình nhập Key trên Windows. Diagnostics gồm Whisper base CPU/checkpoint,
TTS Windows, FFmpeg/pixel phụ đề, Deno/decoder, theme/artwork và bản quyền/offline gates.
Không mở quyền online hoặc kích hoạt Key khách trong kiểm tra. Giữ nguyên Key/config/output/cache/draft/ý tưởng của bản portable.

ZIP gửi khách: `dist/Video.O.T-0.5.6-Windows-x64-20261204-180046.zip` — 252,524,564 byte, 519 file.
Giải nén toàn bộ rồi mở `Video.O.T.exe`, giữ thư mục `_internal` bên cạnh. Gói sạch không chứa cấu hình,
Key cá nhân hay trọng số model. EXE hiện có ở `dist/VideoAIStudio/Video.O.T.exe`, alias đã cập nhật.

- EXE SHA-256: `5a1cb50fd628cfb646118a6f56a9d462ba5ee9b4d5dacd8cb2442d5df040b839`.
- ZIP SHA-256: `d41180f5156684cb88e5d929f25e5a27b5d672ba3c4e150ed1c02c8631720aad`.
- Manifest: `dist/LATEST_PRODUCT.json`; báo cáo từng lượt: `logs/rebuild-0.5.6-20261204-180046-*.json`.
- Regression source: `logs/platform-browser-regression-verified.txt`; API: `logs/rebuild-latest-api-tests.txt`.

Giới hạn: source/UI đã lấy link YouTube thật và đóng browser trước 100%; Douyin đang yêu cầu xác minh,
Rednote hạn chế IP, TikTok lỗi dịch vụ trên máy QA. Không khẳng định live thành công cả bốn nguồn hoặc hashtag hot.
Brave chưa có key hợp lệ để kiểm chứng live; NVIDIA inference/driver máy khách chưa kiểm chứng, AMD/Intel Whisper vẫn CPU.
Kiểm tra nội dung AI thật dùng Ollama Qwen 4B trên source; không gắn nhãn phép thử đó là inference trong EXE.
Chi tiết chức năng: `41-content-and-discovery.md`, `42-platform-background.md`.


## Lịch sử bản 0.5.5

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

- EXE SHA-256 `4268d2995696309926b332e8869af8d30a9a19abe919bdaadd2aba4d91499fbd`.
- ZIP SHA-256 `8e8aeead710ffc2b24b8094a4b23db768d6925175d52dedb882dccd8625b1f4e`.
- Candidate `dist\release-20261204-120513-7835c9\VideoAIStudio`; backup `build/before-rebuild-0.5.5-20261204-120455`.
- Regression `logs/release-tests-0.5.5.txt`, `logs/release-api-tests-0.5.5.txt`.
- Source diagnostics `logs/source-smoke-0.5.5.json`; frozen reports dùng prefix `rebuild-0.5.5-20261204-120455`.
- Giải nén toàn bộ ZIP rồi mở `Video.O.T.exe`; giữ `_internal` bên cạnh. Không chỉ gửi riêng EXE.

## Lịch sử 0.5.4

Bản **0.5.4**, build `rebuild-0.5.4-20261203-213308` (2026-12-03, giờ Việt Nam).
Đã cập nhật EXE chính/alias `dist/VideoAIStudio/Video.O.T.exe`, giữ cấu hình, Key và dữ liệu portable cũ.
Nhận NVIDIA/AMD/Intel và card thiếu driver qua PnP/PCI; mở trang driver đúng hãng.
NVIDIA có nút Cài phần còn thiếu: đồng ý điều khoản, tải gói chính thức, kiểm tra SHA-256,
cài riêng trong hồ sơ Windows, tiến độ/Dừng/tải tiếp; không đổi driver hoặc PATH hệ thống.
CUDA runtime/cuBLAS 12.8 và cuDNN 9.7 ghim từ manifest NVIDIA; kiểm tra version cho Blackwell.
Không đề xuất CUDA nếu chưa nạp được thư viện; kiểm tra trước tải video cần ASR, chặn trộn DLL
cũ/mới tới khi mở lại ứng dụng. AMD/Intel Whisper tạm CPU theo lựa chọn người dùng; không thêm backend GPU khác.
428 Python hai ứng dụng + 37 API đạt; ruff check/format code 120 file; 57 module đóng gói khớp source.
Candidate/canonical và kiểm tra lặp đạt smoke bộ cài/preflight/VI-EN/theme/background/QR,
decoder/FFmpeg/Deno/Whisper base cache/Windows TTS mẫu; native profile trống vẫn qua màn hình Key trước.
ZIP gửi khách `dist\Video.O.T-0.5.4-Windows-x64-20261203-213308.zip`: 252,409,342 byte, 519 file.
Không Key/config/cache/output/draft cá nhân, model hoặc các ZIP SDK NVIDIA trong gói gửi khách.
Đã tải/kiểm tra/giải nén/nạp DLL thật và đọc version trong thư mục QA trên máy Intel;
NVRTC biên dịch PTX đích 5.0/7.5/8.6/8.9/12.0 đạt, không chạy kernel hoặc inference NVIDIA.
**Chưa có NVIDIA để chạy Whisper GPU thật; AMD/Intel vẫn CPU cho Whisper.**
Manifest `dist/LATEST_PRODUCT.json`, log `logs/latest-product-rebuild.json`, chi tiết `36-gpu-components.md`.

- EXE SHA-256 `c9636e30c4dbc9944e433858f54d725a4e5e3bea86d2f8cb93a5dc9c61709f80`.
- ZIP SHA-256 `47ef3799ceda236483fafa63f052245f1cf73da81cc191a73c08908ef3d9c5b8`.
- Candidate `dist\release-20261203-213324-9cc7cb\VideoAIStudio`; backup `build/before-rebuild-0.5.4-20261203-213308`.
- Source `logs/gpu-runtime-final-tests.txt`: 428 passed in 102.78s; API `logs/release-api-tests-0.5.4.txt`: 37 đạt.
- Tệp thật/phiên bản: `logs/gpu-runtime-archives-native.json`; PTX: `logs/gpu-runtime-nvrtc-native.json`.
- UI Windows: `logs/gpu-components-ui-native.json`; GPU NVIDIA/AMD được mô phỏng rõ, Iris Xe thật.
- Build lockfile không đổi dependency Python; source policy được khôi phục sau build, product bật bản quyền.
- Một candidate 0.5.4 trước đó đã được supersede bởi bản cuối có restart guard; chỉ gửi ZIP trong manifest hiện tại.

## Lịch sử 0.5.3

Bản **0.5.3**, build `rebuild-0.5.3-20261203-125807` (2026-12-03, giờ Việt Nam).
Đã cập nhật EXE chính/alias `dist/VideoAIStudio/Video.O.T.exe`, giữ cấu hình, Key, cache/output/draft.
Tự tìm Edge/Chrome/Cốc Cốc, ưu tiên trình duyệt mặc định được hỗ trợ và thử bản khác khi khởi động lỗi;
phân biệt lỗi browser/Deno/TEMP. CUDA có lỗi riêng cho driver/thư viện/VRAM và hướng dẫn tải chính thức.
Cài đặt AI tự đọc CPU/RAM/GPU/VRAM trong worker, đề xuất thiết bị/compute và model Whisper/Ollama;
chỉ đổi khi Áp dụng/Chọn, chỉ ghi cấu hình khi Lưu, giữ readonly/offline và VI/EN.
394 kiểm thử Python hai ứng dụng + 37 API đạt; ruff check/format code 116 file. 54 module trong EXE khớp source.
Candidate/canonical và lượt kiểm tra lặp đạt smoke tự đọc cấu hình, áp dụng chưa lưu, VI/EN, hướng dẫn CUDA,
theme/background/QR, decoder/FFmpeg/Deno, Whisper base cache và Windows TTS mẫu thật.
Native khởi động bình thường với profile trống vẫn hiện Bản quyền, chưa mở MainWindow.
ZIP gửi khách `dist\Video.O.T-0.5.3-Windows-x64-20261203-125807.zip`: 252,375,652 byte, 519 file.
Không config/Key/cache/output/draft cá nhân hoặc model weights trong ZIP; giải nén toàn bộ rồi mở EXE.
Candidate `dist\release-20261203-125832-5ee61b\VideoAIStudio`. Manifest `dist/LATEST_PRODUCT.json`, `logs/latest-product-rebuild.json`.
Đề xuất là heuristic, chưa benchmark model; chưa có Cốc Cốc/NVIDIA để thử native các nhánh đó.
Không kích hoạt Google bằng Key khách hoặc tải MP4 Douyin trọn vẹn trong lượt build này.
Chi tiết `24-douyin-download.md`, `31-ai-device-runtime.md`, `35-hardware-recommendations.md`.

- EXE SHA-256 `ff54197c2be17b80453150be4e4160e3bc1cdc7af28a3de643fc2dcc03ddf612`.
- ZIP SHA-256 `c1ea9ca586b606bfaef0e329b6555c702e3bb7fcca4c49204e24ad1df5019c39`.
- Backup EXE/metadata cũ: `build/before-rebuild-0.5.3-20261203-125807`; ZIP 0.5.2 giữ nguyên.
- Build bằng `build.ps1`, lockfile Windows hiện có, workpath/dist mới, không nâng dependency.
- Regression source `logs/hardware-advice-verified-tests.txt` dùng lại khi đóng gói;
  chỉ thêm diagnostics và version, kiểm tra trực tiếp trong EXE. API `logs/release-api-tests-0.5.3.txt`.

## Lịch sử bản 0.5.2

Bản **0.5.2**, build `rebuild-0.5.2-20261202-150139` (2026-12-02, giờ Việt Nam).
Đã cập nhật EXE chính/alias `dist/VideoAIStudio/Video.O.T.exe`, giữ Key, cấu hình, cache/output/draft.
Bật giọng trước khi xử lý để dịch và tạo giọng song song; giữ checkpoint, giới hạn tài nguyên,
nhả model dịch khi chờ giọng; dùng chung ghi âm cho câu trùng và decode mặc định trực tiếp qua PyAV.
327 Python + 25 API đạt; lint/format 111 file; 52 module đóng gói đã đối chiếu với source.
Candidate/canonical đạt smoke/native license gate, theme/background/QR, decoder/FFmpeg/Deno,
Whisper base cache và Windows TTS thật. Smoke mới kiểm tra worker tạo cache sớm, 9 nhóm trùng
chỉ tổng hợp một lần và ghép WAV 18 giây không tạo thêm giọng; đây là mẫu cố định, không phải dịch AI thật.
Đã chạy kiểm tra đóng gói lặp trên bản chính; cache kiểm tra nằm trong thư mục tạm riêng mỗi lượt.
ZIP gửi khách `dist\Video.O.T-0.5.2-Windows-x64-20261202-150139.zip`, 252,352,410 byte/519 file.
Không config cá nhân/Key/output/cache/draft hoặc trọng số model trong ZIP; giải nén toàn bộ rồi mở EXE.
Candidate `dist\release-20261202-150207-1853ca\VideoAIStudio`. Báo cáo `dist/LATEST_PRODUCT.json`, `logs/latest-product-rebuild.json`.
Không tự đổi model/device của người dùng. Chưa đo tăng tốc toàn video hoặc inference NVIDIA thật,
không kích hoạt Google bằng Key khách. Xem `32-translation-speech.md`, `33-speech-speed.md`.

- EXE SHA-256 `da9ac47a67748ba8daf95ff93aa0a19088c2be873d1e8318146ca46560953f66`.
- ZIP SHA-256 `9c4d358f80ebfb3d4c2e0c24ef77ccf2aec581e657dcd1c39b95be9181f97204`.
- Backup chương trình cũ `build/before-rebuild-0.5.2-20261202-150139`; metadata 0.5.1 được chuyển có thể khôi phục,
  không xóa dữ liệu runtime hoặc ZIP cũ. Model/device/cấu hình khách không đổi.
- Kết quả 327 test là regression source `logs/speech-speed-full-tests.txt` (181,99 giây), dùng lại khi build;
  thay đổi thêm ở phiên bản/diagnostics được kiểm tra trong EXE. API 25 ca chạy lại trước build.

## Lịch sử bản 0.5.1

Bản **0.5.1**, build `rebuild-0.5.1-20261202-122242` (2026-12-02, giờ Việt Nam).
Đã cập nhật EXE chính/alias `dist/VideoAIStudio/Video.O.T.exe`, giữ cấu hình, Key, cache/output/draft.
Mở Cài đặt AI khi tác vụ chạy ở chế độ chỉ xem/kiểm tra; có kiểm tra CPU/GPU, log thiết bị Whisper
thực, thông tin VRAM Ollama và lỗi thiết bị rõ ràng. Chọn thiết bị áp dụng riêng cho Whisper.
312 test Python + 25 API đạt; lint/format 108 file; 50 module đóng gói khớp source.
Candidate và canonical đạt smoke, giao diện readonly, theme/background/QR, decoder/FFmpeg/Deno,
Whisper base cache/giọng Windows và native license gate bằng profile trống.
ZIP gửi khách `dist\Video.O.T-0.5.1-Windows-x64-20261202-122242.zip`, 252,342,460 byte/519 file;
không cấu hình/Key/cache/output/draft cá nhân hoặc trọng số model.
Candidate `dist\release-20261202-122408-c439ed\VideoAIStudio`. Báo cáo `logs/latest-product-rebuild.json`, `dist/LATEST_PRODUCT.json`.
Máy hiện tại Intel Iris Xe/0 CUDA; Auto Whisper base thật đã chạy CPU/int8_float32 ở lượt kiểm chứng source.
Chưa kiểm chứng inference NVIDIA thật hoặc kích hoạt Google bằng Key khách. Chi tiết `31-ai-device-runtime.md`.

- EXE SHA-256 `5b49c56f0439c66aa33211fe0dd6f74389dfa761542ccedb6a397cd0a54ff1a6`.
- ZIP SHA-256 `3a4e0f019778b6771c660853f3325b504250e83495df228e0f2736e041d957be`.
- Backup chương trình cũ `build/before-rebuild-0.5.1-20261202-122242`; ZIP cũ giữ nguyên.
- Giải nén toàn bộ ZIP rồi mở EXE; giữ `_internal` cùng cấp. Không gửi riêng EXE.

Lịch sử lần build 0.5.0:

**Build 0.5.0: `rebuild-0.5.0-20261202-093658`** (phiên bản vẫn 0.5.0).

- Chạy: `dist/VideoAIStudio/Video.O.T.exe`; alias đã cập nhật cùng hash.
- Gửi khách: **`dist/Video.O.T-0.5.0-Windows-x64-20261202-093658.zip`**.
  Giải nén toàn bộ thư mục rồi mở EXE. ZIP sạch 252.330.861 byte/519 file;
  không cấu hình cá nhân, Key, cache/output/draft hoặc trọng số model AI.
- Candidate: `dist/release-20261202-093737-591a54/VideoAIStudio`.
- EXE SHA-256 `d71995ab5a8d0c461ae6c995516c4fea96a01c3af1b044d82852b2a28cf92b17`.
- ZIP SHA-256 `af8ec2bee8e9e2d04bf7a60679d4a184331e47234a18828a7bc1e612d93c5f04`.
- 304 test Python + 25 API; ruff 106 file; 49 module và tài nguyên khớp source.
  Candidate/canonical đều đạt smoke/native gate; kiểm tra bản quyền vẫn bật.
  Cấu hình/output/cache/draft giữ nguyên; backup tại `build/before-rebuild-0.5.0-20261202-093658`.
- `dist/LATEST_PRODUCT.json` ghi artifact mới nhất; log `logs/latest-product-rebuild.json`.
  ZIP trước được giữ lại. Không kích hoạt lại Key khách hoặc thử trên máy Windows sạch khác.

Thông tin lần phát hành 0.5.0 đầu tiên bên dưới giữ làm lịch sử.

**0.5.0 — 2026-12-02:** đã build/kiểm tra/cập nhật EXE chính và alias; dùng Douyin phiên khách,
bỏ nút Cookie/Token, có batch/phân vai/cắt khung/Tác vụ mới/lưu % và tiếp tục tác vụ sau khi đóng.
Máy khách cần Edge hoặc Chrome cho Douyin; Deno/helper đã đóng gói, không cần Node.js/tài khoản.

- Candidate: `dist/release-20261202-004250-475088/VideoAIStudio`.
- EXE chính: `dist/VideoAIStudio/Video.O.T.exe`; alias `VideoAIStudio.exe` cùng hash/version.
- Gửi khách: **`dist/Video.O.T-0.5.0-Windows-x64.zip`**, giải nén toàn bộ rồi mở EXE.
  ZIP 252.332.499 byte, 519 file, chỉ có chương trình/notices/build info; không dữ liệu cá nhân hoặc model.
- ZIP SHA-256 `e2dacf95736830f57654173d5c21217df0c75b8e322c8b59bbee4454d77644a1`.
- EXE SHA-256 `13855e8bbc47baee5f2d5a757c2230bbbfe27ce9d8b50114b7aee40c976b33a5`.
- 304 Python + 25 API đạt; 49 module khớp source, helper JS và ảnh logo/bg/QR khớp byte.
  Candidate/canonical đều qua smoke decoder/FFmpeg/Deno/Whisper base cache/giọng Windows,
  theme/QR và native license gate bằng profile trống. Chưa kiểm tra kích hoạt Google với Key khách.
- Cấu hình/output/cache/draft giữ nguyên. Metadata chương trình 0.4.5 còn sót đã được chuyển nguyên
  thư mục vào `build/before-video-0.5.0/old-metadata-0.4.5`, tránh hiện nhầm phiên bản; có backup EXE cũ.

Các mốc bản cũ bên dưới được giữ làm lịch sử phát hành.

`dist/VideoAIStudio/Video.O.T.exe`. Giữ nguyên thư mục `_internal` cùng cấp.
Có `README.txt` hướng dẫn nhanh và `THIRD_PARTY_NOTICES.txt` trong bundle.
Dung lượng phụ thuộc dependency đi kèm; không chứa model AI.

Bản **0.4.5** trước đó đã kiểm tra smoke và mở bình thường bằng profile mới: cửa sổ bản quyền xuất hiện
trước màn hình xử lý. Có theo dõi mất mạng và khóa tính năng Internet, xem [21-offline-network.md](21-offline-network.md).
Cả EXE chính và alias `VideoAIStudio.exe` cùng phiên bản; config/output/cache/draft được giữ nguyên.
0.4.5: theme cố định toàn ứng dụng, ảnh nền màn hình chính/các dialog, phiên bản/Hỗ trợ
và Đăng ký sử dụng với QR gốc. 257 Python + 25 API test, 39 module khớp source;
smoke kiểm tra theme/bg/QR, decoder/FFmpeg/Deno, Whisper base cache và giọng Windows đạt.
MSVC runtime 14.51.36247.0; native startup gate ở candidate và canonical đều đạt.
Candidate: `dist/release-20261201-150034-e36710/VideoAIStudio`.
ZIP gửi khách: `dist/Video.O.T-0.4.5-Windows-x64.zip`, chỉ gồm EXE, `_internal`, README,
third-party notices và BUILD_INFO; không gồm cấu hình cá nhân, cache, output, video hay model.
Khách giải nén toàn bộ rồi mở `Video.O.T.exe`, không cần cài Python.
0.4.4: nhận nguyên link RedNote có đuôi chia sẻ, giữ query/token và chọn đúng luồng portrait khi có;
246 Python + 25 JavaScript đạt, 35 module khớp source, smoke/model/giọng offline/native startup gate đạt.
Link thật 4 phút 43 giây đã tải/đọc hình và tiếng ở hai biểu diễn; xem [26-rednote-share.md](26-rednote-share.md).
0.4.3: Tác vụ mặc định mới nhất trước, ngày giờ tạo, chọn riêng chế độ ưu tiên kéo thả.
228 Python + 25 JavaScript đạt; 35 module khớp source và smoke/native startup gate đạt.
Các lượt QA có tăng giới hạn chờ khi máy chậm được ghi tại [13-validation.md](13-validation.md).
0.4.2 có %/đồng hồ/ETA từng bước, giữ riêng cho từng video và dừng đếm khi chờ tài nguyên/pause.
225 Python + 25 JavaScript đạt; 35 module khớp source, smoke/model/giọng offline/native startup gate đạt.
0.4.1 có link Douyin Jingxuan/modal_id và chọn file cookie Netscape theo phiên app, hướng dẫn VI/EN.
215 Python + 25 JavaScript đạt, 32 module khớp source và smoke/native startup gate đạt.
Link Douyin thử thật bị yêu cầu cookie mới, chưa tải được MP4 thật; xem [24-douyin-download.md](24-douyin-download.md).
0.4.0 bổ sung nền/chữ phụ đề tùy chỉnh và nhạc nền local. 209 Python + 25 JavaScript đạt;
31 module khớp source, hai màn hình mới có trong bundle, smoke decoder/Whisper cache/Windows voice/FFmpeg/Deno đạt.
0.3.3 gồm sửa shutdown/resume hàng đợi, Key đã lưu, giọng song song, chấm mạng, ảnh nền và catalog tải model.
187 test Python + 25 test JavaScript đạt; 26 module đóng gói khớp source, nền ảnh khớp bản gốc,
MSVC runtime 14.51.36247.0. Smoke gồm giọng Windows/Whisper cache thật; không gửi phụ đề khách hoặc kích hoạt Key thật.

Chạy trong thư mục có quyền ghi: config, cache/draft và output đặt cạnh EXE.
Ollama/model là tài nguyên trên máy người dùng; app chỉ chạy dịch vụ local đã cài, không tự tải model LLM.
Whisper tải khi bắt đầu nhận dạng nếu chưa cache. FFmpeg và Deno nằm trong bundle.

## Build lại

Python 3.12 x64, từ gốc workspace:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Dependencies dùng constraint `code/requirements-windows.lock.txt`.
Spec tại `code/VideoAIStudio.spec`; launcher dùng `runtime.project_root()` để không phụ thuộc working directory.
Spec tự chạy `code/scripts/prepare_branding.py`: lấy `logo.png` ở gốc dự án, tạo ICO nhiều kích thước,
đóng gói logo PNG, bg.png, QR Zalo và thông tin sản phẩm Windows **Video.O.T**.
Giữ các ảnh trong `_internal/video_ai_studio/assets`; không gửi một EXE riêng lẻ.
EXE có tên `Video.O.T.exe`;
tên thư mục bundle/package nội bộ được giữ để dùng tiếp dữ liệu hiện có.
Nếu `dist/VideoAIStudio` đã tồn tại, build mới đi vào `dist/release-<timestamp>-<id>/VideoAIStudio`,
không xóa output/config/cache của bản cũ. Đường dẫn thực tế được in sau khi build.

Sau khi chủ động đổi dependency, kiểm tra lại decoder, pipeline, preview và smoke trước khi chốt lockfile mới.
Đặc biệt giữ ràng buộc PyAV tương thích với faster-whisper, không tự nâng toàn bộ lên latest.

## Kiểm tra bản build

```powershell
$app = Resolve-Path .\dist\VideoAIStudio\Video.O.T.exe
Start-Process -FilePath $app -ArgumentList '--smoke-test' -WindowStyle Hidden -Wait
```

Report mặc định ở `cache/smoke-report.json` cạnh EXE. Cờ `--smoke-model` kiểm tra thêm
Whisper base đã cache với `local_files_only=True`; không dùng cờ này trên máy chưa có model.
`--smoke-report <path>` chọn nơi ghi report.

Đây là bản build và kiểm tra cục bộ trên máy phát triển, chưa nghiệm thu máy sạch, ký số hay phát hành lên dịch vụ bên ngoài.
