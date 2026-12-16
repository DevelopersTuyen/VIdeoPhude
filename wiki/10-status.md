# Trạng thái dự án

## Tạo video ba bước — source local 2026-12-16

Đã tách Mẫu và nhân vật → Nội dung → Xem và chỉnh. Mỗi bước có một nút chính,
menu Dự án giữ mở/lưu/tập mới, cài công cụ và thao tác thủ công thu gọn; ô nhập nội dung có diện tích riêng.
Tạo video đi liền đến preview cho cả ảnh và hoạt hình; cập nhật khi sửa, duyệt bằng thao tác rõ ràng,
giữ cảnh đã lưu để tiếp tục khi lỗi. Mở dự án giữ nguyên cấu hình giọng để khôi phục preview cũ đúng.
Đã xem native VI/EN/980×760/800×600 với video 3D đã dựng thật, sửa lời làm nút đổi đúng trạng thái.
Hướng dẫn `70-creation-simple-ui.md`; số kiểm chứng chốt ở `13-validation.md`.
Chốt trước Git: **1241 test đạt**, Ruff/format 265 file và staged diff check đạt.
Không build product trong đợt này; mã nguồn được chuẩn bị đẩy Git theo yêu cầu.

## Nối chức năng và Shorts tự động — source local 2026-12-16

Các chức năng khai báo loại nội dung nhận được (`domain/flow.py`); ô nhập, kéo thả, trang kết quả, Shorts và Tác vụ
tự đưa ra việc làm tiếp. Shorts có một nút chạy từ tệp/link đến các clip đã xuất; AI tự quyết số đoạn/độ dài,
giữ đoạn người dùng, bỏ riêng phần AI lỗi. Đăng/lên lịch nhiều video, mỗi video một bài, vẫn cần tích đồng ý.
Sửa kèm: ảnh sản phẩm không cần model tạo ảnh; không ghi đè lời đã sửa; mở lại dự án ảnh cũ;
hàng loạt kiểm tra 4 link cùng lúc, đổi tùy chọn không kiểm tra lại, giữ danh sách dở.
Hồi quy 1217 test đạt; Ruff/format 265 file đạt. Chạy thật `qwen3.5:4b` + FFmpeg trên video dựng thử 2 phút 22 giây
(lời thoại nhập sẵn, không qua Whisper): 3/3 lượt cuối ra đủ 3 chủ đề, 100–185 giây mỗi lượt.
Chưa thử trên video thật dài của khách và chưa đăng thật nhiều video. Hướng dẫn và phần còn lại:
`69-linked-functions.md`. Chưa build/commit/push.

## Hồ sơ bộ phim và tập — source local 2026-12-16

Đã có thư viện hồ sơ nhân vật/bộ phim local, mẫu Vịt Báo–Heo Lươn–Chó Khịa đúng dữ liệu người dùng,
mặc định 3D/dọc 9:16/60 giây. UI có hồ sơ nhiều tab, chọn bộ phim, tạo tập đánh số/tên và lưu nháp riêng,
áp dụng vào tập đang chỉnh. Mỗi tập giữ snapshot, sửa thư viện không đổi tập cũ; không mất lời khi tạo tập tiếp.
AI nhận hồ sơ/số tập và ánh xạ tên–vai; kịch bản có mốc bỏ nhãn người nói nhưng giữ lời/cười,
động tác và nhãn tên 2D dùng đúng tên trong hồ sơ. Dự án cũ/hash duyệt giữ tương thích; VI/EN tại chỗ.
16 test mới, nhóm nền 71 test và hồi quy **1216 test** đạt; Ruff/format 260 file đạt.
Đã xem native UI VI/EN/800×600; parse plan 60 giây offline và clip nhãn tên 2D 1 giây thật đạt.
Số kiểm chứng/artifact chốt tại `13-validation.md`.
Hướng dẫn `68-series-and-character-profiles.md`. Hồ sơ cách nói hiện hướng dẫn viết thoại;
chưa tạo model ngoại hình hoặc giọng diễn xuất/phân vai/lip-sync. Chưa build/push.

## Thư viện nhân vật 2D/3D — source local 2026-12-16

Đã sửa đúng phạm vi người dùng: thư viện chung **30 mẫu**, gồm 24 bố cục ảnh và 3 mẫu nhân vật 2D,
3 mẫu nhân vật 3D. Có PNG/GIF chuyển động thật, xem mẫu không cần model, chọn mẫu tự chuyển đúng chế độ.
2D: sân vườn/lớp học/không gian; 3D: sân vườn/sân khấu/mặt trăng, cùng bộ Vịt–Heo–Chó dựng sẵn.
Blender 4.5.3 cài riêng có SHA/staging/smoke/kiểm tra, không đổi Python/Whisper. Dựng 3D EEVEE thật,
nhận JSON giới hạn, giữ worker/cancel/WAV/cảnh/revision/duyệt. VI/EN tại chỗ; native gallery/mode đã xem.
Đã xuất 2 cảnh 3D với giọng VieNeu offline và phụ đề: **10,00 giây/300 frame/480×854** trên Intel Iris Xe.
Đã sửa lệch một frame khi ghép AAC; giữ cảnh đã dựng, đổi timeline version để làm mới bước ghép.
Kiểm chứng/test chốt ở `13-validation.md`, hướng dẫn `67-animated-template-library.md`.
Hồi quy 1194 test đạt; sau chốt prompt bối cảnh/6 test mới, nhóm 85 test đạt; Ruff/format 256 file đạt.
Phạm vi là thư viện bối cảnh/nhân vật/động tác có sẵn; chưa sinh nhân vật/chuyển động tùy ý,
chưa phân giọng theo vai hoặc lip-sync, chưa nghiệm thu máy khách. Chưa build/push.

## Thư viện mẫu mở rộng — source local 2026-12-16

Đã tăng từ 5 lên **24 mẫu bố cục**, chia 7 nhóm theo nhu cầu bán hàng/kể chuyện/kiến thức/review/
phong cách sống/minh họa/bản tin. Có tìm không dấu, lọc nhóm, đếm kết quả, mô tả và ảnh xem trước thật.
19 mẫu mới có bố cục dựng ảnh riêng, 5 kiểu chuyển động ảnh; giữ ID cũ và áp dụng vào pipeline xuất hiện có.
Thumbnail chạy worker/có cache, đóng chờ an toàn, Việt–Anh đổi tại chỗ. Đã xem UI 1000×760 và 800×600.
Đã kiểm đủ 24 bố cục trên 3 tỉ lệ, giọng/phụ đề/ảnh bìa/revision và vùng chữ phía trên phụ đề.
Hồi quy 1172 test đạt; nhóm chốt sau chỉnh vùng phụ đề 73 test đạt; Ruff/format 252 file đạt.
Hướng dẫn `65-template-library.md`; kết quả chốt `13-validation.md`. Chưa build/push.

## Đã nối hoạt hình 2D theo mẫu vào ứng dụng (2026-12-15, source local)

Tạo video có thêm chế độ **Hoạt hình 2D mẫu · Vịt–Heo–Chó** riêng với video từ ảnh.
Nhân vật SVG có rig và diễn xuất theo từng cảnh; UI cho chỉnh động tác, lời thoại và thời lượng.
Kịch bản có thời gian/hành động/lời thoại đọc trực tiếp để giữ lời, ý tưởng tự do dùng AI local;
động tác rõ ràng được đối chiếu với thư viện Việt/Anh, không chạy mã AI sinh ra.
Tự dựng bản xem trước, người dùng duyệt sau; giữ WAV/cảnh đã dựng và không dựng lại chỉ vì bấm duyệt.
Bộ cài LumReels đã tải/cài và dựng thử trên máy; có thử lại khi Windows tạm khóa tệp.
Đã dựng bài xúc xích thật: 30 giây/900 frame, 6 lời giữ nguyên; đã xem hình và kiểm cử động/thức ăn/lửa.
Hồi quy 1159 test đạt, nhóm chốt sau tối ưu 59 test đạt; Ruff/format 250 file đạt.
Chưa build product/push đợt này. Phạm vi là bộ ba nhân vật/cảnh mẫu, chưa có 3D hoặc sinh video tự do.
Hướng dẫn `64-actor-animation-2d.md`; số kiểm tra và artifact chốt trong `13-validation.md`.

## Hiệu chỉnh phạm vi — cần hoạt hình nhân vật 2D/3D (2026-12-15)

Người dùng xác nhận muốn nhân vật đi lại/ăn/ngã/chạy/phun lửa trong cảnh 2D/3D.
Video từ ảnh có zoom/pan **không đáp ứng** yêu cầu này. Chưa gọi luồng đó là đã hoàn thiện.

Đã thêm lựa chọn tạo ảnh local: DreamShaper 8 LCM + stable-diffusion.cpp riêng CPU/Vulkan,
5 mẫu bố cục xem trước, tự chia cảnh/tạo ảnh, tạo lại ảnh lẻ, lưu và tiếp tục, thời lượng từng cảnh.
Đã chạy ý tưởng→ảnh→giọng→MP4 11,81 giây với 0 ảnh đầu vào; không dùng cloud.
Bài người dùng Vụ trộm xúc xích: 6 cảnh × 5 giây, giữ lời, MP4 30,04 giây;
hình ảnh **không đạt** giữ đúng Vịt Đỏ Đen/Heo Đen/Chó Vàng và chưa phải diễn hoạt nhân vật.
Đã lưu video/bảng ảnh/đánh giá để xem. Bản thử 2D có rig sau đó đã được nối vào ứng dụng theo mục trên,
với AI local và thư viện động tác. Chưa có 3D/sinh video tự do đã nghiệm thu.
Chi tiết `63-local-images-and-templates.md`; chưa build product hoặc đẩy Git.

## Nguồn local — LumReels chuyển động và video dài → Shorts (2026-12-15, chưa build)

Đã nối ba chuyển động LumReels vào hồ sơ kênh của màn Tạo video từ ý tưởng/sản phẩm.
Bộ tải ghim phiên bản/SHA, cài runtime riêng và dựng thử; không đổi dependency Python,
không chạy HTML/JS do AI sinh. Ảnh tĩnh vẫn là mặc định, không cần cài thêm.
Đã chạy bộ cài thật và CreationService với VieNeu Adam bựa + LumReels + phụ đề thành MP4.

Đã có Video dài → Shorts ở trang bắt đầu và phần công cụ hình ảnh của kết quả.
Dùng lại cue đã hoàn thành hoặc nhận dạng có checkpoint; AI local chọn đúng ID câu,
cho sửa mốc/tiêu đề/caption/hashtag, xem thử riêng rồi xuất các đoạn được chọn.
Giữ từng clip hoàn thành khi hủy, lưu dự án gần đây, không đè revision và bộ nội dung đăng đã sửa.
Khung hình/model thu gọn, VI/EN đổi tại chỗ, chạy worker và đóng chờ an toàn.

Đã thử Whisper base + Qwen 3.5 4B thật chọn và xuất clip từ mẫu VieNeu/LumReels;
không coi mẫu ngắn là benchmark video dài. Bằng chứng/số kiểm tra chốt ở `13-validation.md`.
Lượt toàn bộ **1131 test đạt**, nhóm chốt dùng chung Whisper **68 test đạt**,
nhóm renderer/cảnh ảnh cuối **32 test đạt**; Ruff/format 239 file đạt.
Một lượt Qt player bị kẹt khi đóng editor đã được ghi rõ; chạy riêng và lượt toàn bộ tuần tự sau đó đạt,
chưa coi là đã sửa tận gốc hiện tượng native không ổn định này.
Hướng dẫn: `61-lumreels-motion.md`, `62-long-video-shorts.md`. Chưa build/push đợt nâng cấp này.

## Nguồn local — Từ ý tưởng đến video có bộ nội dung đăng (2026-12-15, chưa build)

Đã có màn Tạo video từ ý tưởng / sản phẩm ở trang bắt đầu; Khám phá chuyển nguồn/tiêu đề
qua Thêm → Tạo nội dung từ ý tưởng này. AI dùng Ollama local hoặc nhập cảnh thủ công.
Sửa lời/ảnh/thứ tự cảnh, hồ sơ kênh (giọng/ngôn ngữ/logo/màu), chọn nhạc/giọng hiện có.
Duyệt kịch bản rồi dựng preview, duyệt thành phẩm mới vào Lịch sử; giữ bộ caption/hashtag,
TXT/SRT/ảnh bìa và nguồn, mở tiếp trong editor/phần đăng. Không tự đăng hay gọi cloud.
Lưu dự án/gần đây/snapshot, cache WAV/cảnh/hình/phụ đề, giữ revision đã duyệt khi sửa.
Đã tạo MP4 thật hai cảnh bằng Qwen 3.5 4B + VieNeu Adam bựa; UI Windows VI/EN và 800×600 đã xem.
1111 kiểm tra toàn ứng dụng + admin đạt; nhóm chốt 93 ca đạt, Ruff/format 232 file đạt.
Chi tiết `60-creative-video.md`, `13-validation.md`. Bản này là ảnh/thẻ tĩnh;
LumReels chuyển động và video dài → Shorts đã được bổ sung ở đợt local bên trên. Chưa build product.

## Nguồn local — Khám phá ít thao tác (2026-12-15, chưa build)

Đã triển khai bước đầu của kế hoạch nâng cấp: một nút Tìm, bộ lọc/nâng cao thu gọn,
tab Kết quả / Đã lưu / Lịch sử, ba nút chính Mở / Xử lý / Lưu ý tưởng và menu Thêm.
Nhớ bộ lọc trên máy; quyền gửi từ khóa chỉ nhớ khi khách chủ động chọn, thu hồi được,
thêm nền tảng cần cho phép lại. Không tự tìm khi mở cửa sổ hoặc xem lịch sử.
Giữ dữ liệu khi chuyển tab/đổi Việt–Anh; nút đăng nhập xuất hiện khi nguồn yêu cầu,
vẫn có kiểm tra chủ động trong Bộ lọc. Dùng lại search/worker, giữ kết quả khi một nguồn lỗi.
1071 kiểm tra toàn `code/tests` đạt, 23 ca admin đạt riêng; các ca chốt discovery/session/menu đạt.
Ruff/format 226 file đạt; UI Windows Việt/Anh và 800×600 đã xem với fixture, không gọi mạng.
Chi tiết `59-discovery-simple.md` và `13-validation.md`.
Chưa build product; luồng sáng tạo được triển khai tiếp ở F89, LumReels và các đợt sau còn ở backlog.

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

## Nguồn local — VieNeu v3 Turbo, 25 giọng Việt gồm Adam bựa (2026-12-14, chưa build)

Thư viện đã có VieNeu với lọc Bắc/Trung/Nam, nam/nữ, nghe thử và chọn giọng có tên. SDK 3.8.7 có
25 preset (14 nam/11 nữ), khác bảng 23 giọng SDK 3.7.1 trên model card. Adam bựa được tích hợp đúng preset.
Tải một bộ chung khoảng 617 MiB mở cả 25 giọng, không tải riêng từng tên; yêu cầu 2,5 GiB trống cho cache/cài.
CPU ONNX FP32, bộ chạy CPython/dependency tải riêng; không yêu cầu Python/CUDA/torch trên máy khách,
không thay requirements/PyAV/Whisper. Worker offline chặn socket, dùng lại model đã nạp giữa các câu/giọng.
Mọi artifact có URL/SHA/size cố định; probe đúng roster trước commit. Giữ license và attribution trong bản tải.

25 preset thật đã tạo WAV hợp lệ, gồm Adam bựa; MP4 offline 8 giây có giọng, cancel/restart và đóng worker đạt.
UI native Việt/Anh, bộ lọc vùng miền đã xem. 28 test thư viện/VieNeu + nhóm hồi quy âm thanh/ảnh đạt;
toàn dự án **1082 test đạt/exit 0** (193,58 giây), Ruff/format 225 file và source smoke/cleanup đạt.
Không build EXE hoặc đẩy Git trong lượt này.
Hướng dẫn và giới hạn: `58-vieneu-voices.md`, `13-validation.md`; chưa đo chất lượng rộng hoặc máy khách.

## Nguồn local — Thư viện giọng đọc có tên và tải offline (2026-12-14, chưa build)

Đã khảo sát nguồn model, ghim phiên bản phù hợp runtime standalone Windows x64 và tích hợp thư viện:
Cài đặt AI (quản lý/download), Âm thanh & giọng đọc (chọn dùng cho video), Tạo video từ ảnh.
Lọc tên/ngôn ngữ/nam nữ/bộ đọc/đã có trên máy; nghe thử, xem nguồn/giấy phép, quét giọng Windows,
cập nhật danh sách Edge online theo thao tác. Tại thời điểm QA: 66 giọng Edge (VI 2/EN 47/ZH 12/JA 2/KO 3).
Giọng online không tải model được; preview/export cần đồng ý gửi văn bản. Mất mạng khóa thao tác dùng mạng.

Piper có bốn mục tải thực: Việt VAIS1000, Anh LJ Speech (nữ), Joe và John (nam). Chạy CPU, không cần CUDA,
đọc offline sau tải; UI ghi rõ dataset license và link model card, không gán giới tính khi nguồn không có.
Model/config/archive kiểm SHA-256, cài staging/repair/hủy; không tự tải khi mở ứng dụng.
`AudioOptions.voice_id` lưu tên giọng cùng nháp/tác vụ/dự án ảnh; không phá dữ liệu cũ theo nam/nữ.

Đã tạo WAV thật cả bốn model offline dưới thư mục QA riêng có dấu/khoảng trắng; Edge Sonia đọc được,
MP4 tám giây có âm thanh từ hai dòng phụ đề offline, UI native VI/EN đã xem. 17 test riêng và 66 hồi quy
phần âm thanh/nhân vật/ảnh đạt; toàn dự án 1071 test/exit 0 (168,24 giây), source smoke/cleanup đạt.
Ruff/format 222 file đạt; chốt guard chọn giọng cùng ngôn ngữ tác vụ được kiểm lại 17 test thư viện.
Giữ nguyên dependency lock, config/output cá nhân.
Không build EXE hoặc đẩy Git trong lượt này. Hướng dẫn: `57-voice-library.md`; giới hạn: `13-validation.md`.

## Nguồn local — Kiểm tra đăng Fanpage, sửa nhận diện tab chuyển hướng (2026-12-14, chưa build)

Bốn tác vụ mới nhất ngày 13/12 lúc 21:01 dừng 5%/`openclaw.wrong_target`, account step lỗi,
session `attempted=false/phase=prepare`; diagnostic prepare ghi blocked/destination.
`facebook_session.SCRIPT` đã hỗ trợ `/post/create`, nhưng lớp Python `inspect_page_session` chỉ tìm tab có URL Page
trước khi chạy script. Nếu Facebook chuyển hướng ngay khi mở Trang thì lớp Python trả destination quá sớm.

Sửa chọn đúng `_work_tab_id` khi có: chấp nhận URL Page hoặc `/post/create` cùng origin trong tab đó,
sau đó vẫn kiểm tra actor/preview bằng script. Không lấy một tab khác có URL đúng để thay cho tab làm việc sai;
không tin composer cùng host khi không có tab sở hữu. Giữ đầy đủ bảo vệ draft và danh tính Page.
Các ca mới đã tái hiện lỗi trước sửa; Chrome thật trên loopback có redirect sang composer đã qua,
Page đúng được nhận, Page khác bị từ chối. Hướng dẫn tiến độ VI/EN cũng đã đồng bộ với quy tắc 12/12:
Fanpage có thể hoàn tất 100% không link sau gửi Đăng; không đổi sang bắt buộc chờ permalink.

Thử lại tài khoản thật bằng prepare + publish preflight: Làm Tool, Phim, Decor Trang Trí Sự Kiện,
Phim ngắn hay đều ready/destination_ready và qua preflight (24,50–29,61 giây mỗi Page).
Dừng callback trước file selection/dispatch thực tế, không chọn video/nhập caption/Post; không gọi model.
SHA queue/accounts/sessions trước/sau không đổi. Lịch lỗi cũ giữ nguyên để người dùng chủ động chạy lại.
1054 hồi quy toàn bộ đạt/exit 0; Ruff/format 218 file và source smoke/cleanup đạt.

Kiểm chứng và giới hạn xem `13-validation.md`; không tự chạy lại tác vụ lỗi hoặc đăng bài mới trong lượt kiểm tra.

## Nguồn local — Fanpage: bấm Đăng là hoàn tất; batch không bị bài lỗi chặn (2026-12-12, chưa build)

Theo yêu cầu người dùng: tới mốc 95% (đã bấm Đăng một lần và Facebook nhận) là đạt, không bắt chờ link.
Lượt "Phim cổ trang" (4 Fanpage) dừng ở nơi đầu (Làm Tool) với `verify_needed` sau 602 giây tìm link và
giữ 3 nơi sau ở "Đang chờ". Sửa:
- `FacebookSteps.verify_wait` 600 → 60 giây và hết giờ trả `[]` thay vì lỗi; runtime trả `published` với
  `verified_by="facebook_submit"`, `post_url=""` khi chưa có link đối chiếu được. `OpenClawPublisher` nhận
  biên nhận này (`submitted_only`/`receipt_id`): `status` hoàn tất 100% không link, `reconcile` không mở lại.
  Có link hợp lệ trong lúc đó thì vẫn đối chiếu và lưu như trước. Bảo vệ chống đăng lặp không đổi.
- `SocialEngine.queue_blocker`: nơi trước cùng batch chỉ giữ lượt khi còn `queued/uploading/committing/
  processing`; xong (kể cả lỗi/dừng/chưa rõ) thì nơi sau tự chạy, bài lỗi vẫn ở dòng riêng chờ người dùng.
Test: cập nhật batch/verify, thêm test Fanpage hoàn tất không link; 1021 test đạt, ruff sạch.
- Chạy thật 00:49 ngày 12/12: "Phim ngắn hay" dừng ở bước 03 với `wrong_target` dù khung soạn `/post/create` đã có
  dấu `__videoOtComposer` đúng Trang. Nguyên nhân: `OpenClawRuntime.destination_ready()` chỉ tìm tab có URL đúng
  Trang. Sửa: với Fanpage, nếu không có tab đó thì chỉ nhận tab làm việc đang ở `/post/create`, và chỉ khi dấu
  nhận diện khớp cả URL lẫn tên Trang. Kiểm chỉ đọc trên tab thật: Phim ngắn hay → đúng; Phim/Làm Tool → sai.
  Lần chạy thử trước gọi thẳng các bước nên không đi qua kiểm tra này.
- Lưu ý vận hành: tắt ứng dụng cưỡng bức để Chrome riêng còn giữ profile thì lần mở sau báo
  `douyin.browser_start_failed` (`exit=0, no_debugging_port`); phải đóng Chrome đó. Mở lại sau giờ hẹn thì bài
  `queued` quá hạn thành `paused/social.overdue` (thiết kế cũ, giữ nguyên).
- Kết quả đăng thật sau sửa (00:52–01:20 ngày 12/12, trang soạn `/post/create`): Phim (chờ tải/kiểm tra 364 s),
  Decor (566 s), Phim ngắn hay (387 s) đều bấm Đăng một lần → hoàn tất 100% không link sau ~60 s, batch tự chuyển
  nơi kế tiếp. Làm Tool (lượt trước sửa) vẫn `uncertain`. Toàn bộ 1022 test đạt, ruff sạch. Bản EXE chưa build lại.

## Nguồn local — Hỗ trợ trang soạn bài toàn trang `/post/create` của Facebook (2026-12-09, chưa build)

Trang "Phim" giờ mở trình soạn ở `facebook.com/post/create` (dialog toàn trang) thay cho hộp thoại trên Trang;
lượt "Phim hay 2026" dừng ở bước Kiểm tra Fanpage với `openclaw.wrong_target` vì địa chỉ khác Trang. Sửa:
`facebook_session.SCRIPT` và `facebook_publish.STATE` chấp nhận `/post/create` cùng host khi tên ở khung
"Bản xem trước/Preview" khớp đúng tên Trang (thiếu khung → `loading`/không danh tính; tên khác → `actor`);
`composer_page()` cho phép chọn tệp trên trang này (hộp soạn chỉ có 1 input nhận video); video đính kèm nhận thêm
nút "Gỡ file đính kèm". Màn này không có "Tiếp": điền nội dung → kiểm tra Công khai/nhãn AI → Đăng. Sau Đăng,
`find_result` chỉ nhận URL có dạng link bài (`post_link`), lỗi đọc màn hình chỉ là "tiếp tục tìm" (không đăng lại),
và khi tab an toàn thì mở lại Trang (`Page.navigate`) thay vì tải lại trang khác. Đối chiếu chỉ đọc trên trang thật:
session `ready` (actor "Phim"), STATE `composer` + danh tính đúng, tìm được đúng 1 input. Test Node mới cho DOM
toàn trang và URL helper; 1015 test đạt. Chưa có lượt đăng thật qua trang này; bản EXE 09/12 chưa có sửa đổi này.

Cập nhật 2026-12-11 (chạy thử thật bằng code của app, dừng trước nút Đăng, video 1,4 GB của "Phim hay 2026"):
- Lượt 00:21 ngày 10/12 lỗi `facebook_dialog`: Facebook đổi URL sang `/post/create` trong trang và hiện dialog
  "Tạo bài viết" rỗng khi đang tải → nay nhận composer theo cả `aria-label`, rỗng thì `loading`.
- Khi đính kèm video, trang thành "Tạo thước phim", mất khung "Bản xem trước", ô "Mô tả thước phim…"; nút
  Đăng bấm được ngay cả khi "Đang tải lên NN%" rồi "Đang kiểm tra nội dung có bản quyền" (~3,5 phút); xong thì
  phần tử `video` biến mất, còn nhãn "Gỡ video". Sửa: bước kiểm tra Trang đánh dấu `window.__videoOtComposer`
  {target,name} trên đúng document đó (mất khi tải lại) để giữ danh tính; busy gồm "Đang tải...", "Đang tải lên
  NN%", kiểm tra bản quyền; video nhận thêm "Gỡ video"; không bấm "Tiếp" trên trang này; chỉ Đăng sau 3 giây liên
  tục không bận (`quiet`), cửa sổ `settle` tính từ lúc hết bận.
- Kết quả chạy thử: bước 03 `ready` (actor "Phim"), video gắn, chờ tải + kiểm tra bản quyền 248 giây rồi mọi
  điều kiện đạt (nội dung khớp, Công khai, nhãn AI tắt, có video, nút Đăng) → dừng trước Đăng như dự định.
  Bấm Đăng và tìm link trên giao diện này chưa chạy thật.

## Bản build Windows 0.5.11 (2026-12-09)

Portable: `dist/release-20261209-142753-e9000b/VideoAIStudio`; zip khách hàng
`dist/Video.O.T-0.5.11-Windows-x64-20261209-143152.zip` (546 file, SHA-256 `522aba48…97f2`, EXE `949efc60…dbd3`,
manifest `logs/customer-archive-0.5.11-20261209-143152.json`). Gồm mọi sửa đổi từ 06/12 (giao diện, hàng đợi
nền, giọng đọc, đăng Facebook). Phiên bản vẫn ghi 0.5.11.

Sửa khi build: (1) `VideoAIStudio.spec` loại `qopensslbackend.dll`, `libcrypto/libssl-3-x64.dll`. PySide6
không kèm OpenSSL nên PyInstaller lấy bản đầu tiên trên PATH (các bản trước lấy của XAMPP; build từ Git Bash lấy của
Git ucrt64 → crash 0xC0000005 trong libcrypto). Qt nay dùng Schannel; `ssl` của Python vẫn dùng `libcrypto-3.dll`
của nó. (2) Smoke trong `app.py` chọn thẻ Cài đặt AI theo tên (`show_tab`) và so tab "OpenClaw & nơi đăng"
theo chữ hiển thị; báo cáo smoke có thêm `where`/`detail`.

Kiểm chứng: smoke EXE `--smoke-model --smoke-speech` ok (95 mục; chỉ `nvidia_*`, `online_features_unlocked`
false như mọi lần do máy không có NVIDIA và chưa kích hoạt); giải nén zip ra thư mục sạch, smoke ok.
1010/1011 test đạt; `test_private_telegram_settings_enqueue_real_pipeline_and_send_actual_video_on_workers`
hỏng 1 lần khi chạy cả bộ, chạy riêng 3/3 đạt (nhạy thời gian). Lưu ý: smoke giọng Windows lỗi nếu thư mục
làm việc khiến đường dẫn tệp tạm > 260 ký tự (MAX_PATH). EXE được build trước khi thêm trường `detail` vào báo cáo
smoke (chỉ khác ở phần báo lỗi smoke). Chưa thử trên máy Windows khác.

## Nguồn local — Sửa đăng Fanpage dừng ở "Điền nội dung" (2026-12-08, chưa build)

Facebook thêm nhãn tải lên "100%" ở đầu hộp "Tạo bài viết"; `facebook_publish.STATE` lấy dòng chữ đầu làm
tiêu đề nên ra `unknown` và báo `openclaw.facebook_steps_failed` ngay 0 giây (lượt Làm Tool, 21:19).
Nay tiêu đề lấy theo `aria-label` → heading → 8 dòng đầu, chọn dòng khớp mẫu màn. Đối chiếu chỉ đọc trên hộp
soạn thật đang mở: `composer`, đúng Trang, ô nội dung trống, có video, nút Tiếp sẵn sàng. Thêm
`test_facebook_state_script.py` chạy script thật bằng Node trên DOM giả (bỏ qua nếu thiếu Node); bản cũ ra
`unknown`, bản mới ra `composer`. 1006 test đạt, Ruff/format 218 file.

Lượt chạy lại 22:07 qua được composer nhưng dừng content/40 giây ở "Chỉnh sửa thước phim": Facebook giữ một
dialog `aria-label="Tạo bài viết"` và đẩy màn cũ ra ngoài dạng `aria-hidden`/opacity 0, nên nhãn dialog sai màn.
Thứ tự nhận tiêu đề nay là heading đang hiển thị (`shown`) → `aria-label` → 8 dòng đầu. Đối chiếu chỉ đọc trên màn
thật ra `reel_edit`, nút Tiếp hiển thị; thêm test màn ẩn + màn hiện.

Lượt chạy lại tiếp theo (theo dõi chỉ đọc mỗi giây) qua composer → reel_edit → reel_settings trong ~5 giây rồi báo
`facebook_settings_failed` sau 1 giây: màn Cài đặt hiện nút Đăng trước khi có mô tả/Công khai/nhãn AI. Thêm
`FacebookSteps.settle = 15` giây: mỗi màn mới được chờ tải đủ trước khi kết luận lệch nội dung/thiếu cài đặt; không
gõ lại nội dung, không bấm Đăng khi điều kiện chưa đủ. Kiểm tra chỉ đọc màn thật: `reel_settings`, mô tả khớp, Công
khai, nhãn AI đúng, nút Đăng sẵn sàng. 1009 test đạt, Ruff/format 218 file.

Sau đó 2 lượt thật (Làm Tool 23:06, Phim 23:10) qua hết đến "Gửi lệnh đăng" nhưng bước kiểm tra link báo
`verify_needed` sau 60–84 giây: Reel chỉ hiện trên Trang sau khi Facebook xử lý xong (file 268 MB). `find_result`
nay chờ tối đa `verify_wait = 600` giây, tải lại Trang mỗi `reload_every = 45` giây khi tab an toàn và báo
`openclaw.facebook_verify_waiting` (số phút đã chờ). Giới hạn kết nối của lượt đăng cộng thêm thời gian này; kiểm
tra đọc (`find_facebook_posts`) giữ nguyên. Không bao giờ gửi đăng lại. 1011 test đạt. Chưa chạy thật bản chờ 10 phút.

## Nguồn local — Sắp xếp lại hộp thoại Nền tảng và Cài đặt AI (2026-12-08, chưa build)

Nền tảng: 3 thẻ Soạn và đăng thủ công / AI gợi ý nội dung / Đăng tự động, mỗi thẻ một nút chính.
Cài đặt AI: 4 thẻ Dịch (Ollama) / Nhận dạng giọng nói (Whisper) / Phần cứng và GPU / Chung; bỏ phần cứng và
cài GPU bị lặp ở 2 thẻ, đưa cấu hình Whisper và địa chỉ Ollama về đúng thẻ; Lưu là nút chính. Sửa "&" hiện thành "_"
ở hai hộp này và hộp Đăng tự động. Giữ tên/chức năng widget; 2 test chọn thẻ theo số thứ tự đổi sang `show_tab`.
1003 test đạt, Ruff/format 217 file; ảnh offscreen từng thẻ, không nút nào bị cắt chữ ở chiều rộng tối thiểu VI/EN.
Chi tiết: [05-interface.md](05-interface.md). Chưa build EXE.

## Nguồn local — Sắp xếp lại giao diện chính (2026-12-08, chưa build)

Header chia 4 nhóm có nhãn: Tạo mới (Tác vụ mới, Khám phá) · Theo dõi (Tác vụ, Lịch sử) ·
Đăng bài (Nền tảng, Telegram) · Hệ thống (Cài đặt AI, Bản quyền); ngôn ngữ xuống chân trang.
Trang bắt đầu có thẻ "Cách tạo khác" (Video từ ảnh, Hàng loạt). Tùy chọn thành lưới 4 mục, nút Bắt đầu ghim dưới.
Kết quả: 3 thẻ Phụ đề/Âm thanh/Hình ảnh, thanh hành động với Lưu/xuất là nút chính; bảng phụ đề được ưu tiên
chiều cao; bỏ hiển thị "Video mới" trùng Tác vụ mới. Sửa nhãn có "&" hiện thành gạch dưới. Giữ sidebar 7 bước,
tên/chức năng mọi nút. 1001 test đạt (6 test bố cục mới), Ruff/format 216 file; ảnh offscreen VI/EN ở
1240/960 px không nút nào bị cắt chữ. Chi tiết: [05-interface.md](05-interface.md). Chưa build EXE.

Kèm theo từ phiên trước: dịch lại câu còn sót chữ Hán (đích vi/en) và giọng đọc bỏ qua phần không đọc được
thay vì dừng cả video — phát hiện khi chạy thật 3 video (qwen3.5:4b để sót "狂", "Đọc là犬."). 7 test mới đạt.

## Nguồn local — Hoàn tất các màn đăng Facebook/Reel (2026-12-08, chưa build)

Lượt `685657c3bd5a4c1ea054eba4f9c02d0b` đã chọn video nhưng dừng content/226,51 giây vì model
trả `final_json`. Bản soạn thực tế có nội dung đúng, còn phải qua Chỉnh sửa thước phim → Cài đặt thước phim.
Thêm `providers/facebook_publish.py`: đi từng màn, giữ nội dung đã khớp/không đè nội dung khác,
đối chiếu Public/nhãn AI/video và upload readiness, bấm Next theo màn và Post một lần.
Chỉ bỏ qua đúng gợi ý WhatsApp bằng Lúc khác; hộp thoại khác được giữ. Fanpage prepare/publish/verify
không gọi model; YouTube/TikTok tiếp tục agent, kiểm tra JSON nghiêm ngặt không bị nới.

Lấy permalink từ DOM, bỏ link hashtag/quảng cáo, hỗ trợ feed không có role article và timestamp chỉ sinh href khi hover.
Sau submit chỉ đọc/hover/cuộn; reload một lần khi không có draft. Không có bằng chứng thì cần kiểm tra, không Post lại.
Mở Xem thêm đúng caption trước đối chiếu; kiểm tra lại link đã lưu nếu người dùng đổi trang trình duyệt.

Đã hoàn tất đúng bản soạn thử được ủy quyền trên **Phim ngắn hay**, một lần Post, bỏ qua gợi ý WhatsApp,
đối chiếu tác giả/caption/video: https://www.facebook.com/reel/2653031291785979 .
Tác vụ gốc đã được verify qua SocialEngine và lưu completed/100%, receipt đánh dấu operator_assisted/native_remaining_steps;
không tạo tác vụ/video thứ hai, các tác vụ khác không đổi. Chuẩn bị/chuyển màn đầu có hỗ trợ trong phiên QA,
không coi đây là bằng chứng toàn pipeline mới từ đầu hoặc model tự đăng đã đạt.
Chrome loopback đã kiểm chứng toàn bộ composer/Edit reel/settings, Unicode, AI switch, WhatsApp và lazy permalink.
1018 hồi quy toàn bộ đạt/exit 0, Ruff/format 215 file và source smoke/cleanup đạt.
Kiểm chứng chi tiết tại `13-validation.md`. Chưa build; mở lại local để nạp mã và trạng thái đã lưu.

## Nguồn local — Chọn tệp video Facebook trực tiếp (2026-12-08, chưa build)

Người dùng xác nhận vẫn không chọn được tệp sau preflight; lượt mới thực sự committing/50%, chờ upload.
Đọc state OpenClaw thấy snapshot/act/upload và hai lỗi công cụ, DOM Facebook chưa có tệp/video.
Đã dừng riêng hai tiến trình agent của đúng lượt treo, giữ lịch và video; không tự đăng lại bài.

Thêm `providers/facebook_upload.py`: kiểm tra lại đúng tab/URL/tư cách Page và composer trống,
chọn duy nhất input chấp nhận video nằm trong composer, dùng CDP chọn đúng tệp staging đã xác thực.
Xác nhận tên/kích thước ở sự kiện change và khung video xem trước; không bấm Tiếp/Đăng.
Input ở feed/ảnh đại diện không được dùng. Không thấy duy nhất input, Page sai/bản nháp/tệp chưa nhận thì dừng có lỗi VI/EN.
Runtime gắn tệp trước lượt model, đánh dấu bước chọn tệp xong, chuyển chờ nội dung;
prompt yêu cầu giữ composer và không upload lại. Checkpoint ghi trước chọn tệp; lỗi/dừng sau đó vẫn giữ trạng thái thận trọng.

Đã thử Chrome thật loopback với tên tệp tiếng Việt/input React bị reset, giữ feed và nút Post nguyên vẹn.
Đã chọn đúng video thật của tác vụ trên Page **Phim ngắn hay**, thấy khung video và nút Tiếp bật;
`logs/facebook-file-real.json` ok=true, SHA queue/accounts/sessions không đổi.
Chưa bấm Đăng, chưa xác minh upload mạng hoàn tất hoặc model tự soạn/đăng; không coi preflight trước đó là kiểm chứng chọn tệp.
Trình duyệt QA mới mở đã đóng sau chụp bằng chứng; tác vụ thật vẫn giữ để người dùng kiểm tra/chạy tiếp.
1005 hồi quy toàn bộ đạt/exit 0, Ruff/format 213 file và source smoke/cleanup đạt.
Kiểm chứng và giới hạn tại `13-validation.md`. Chưa build; cần mở lại local để nạp mã mới.

## Nguồn local — Sửa lỗi kiểm tra tab Fanpage (2026-12-08, chưa build)

Lịch Phim mới dừng 5% với `openclaw.tabs_check_failed`, trước khi giao lệnh cho agent (`attempted=false`).
Tái hiện trên tab Facebook thật: cửa sổ soạn đã có editor, nhưng thanh tiêu đề bên trong cũng mang `role=dialog`.
Guard cũ coi thanh tiêu đề không có editor là composer còn tải. Đã nhận diện đúng tiêu đề lồng trong composer;
vẫn chặn skeleton thật, hộp thoại khác, bản nháp, tệp và upload. Không bỏ lần kiểm tra tab thứ hai.

Kiểm tra chuẩn bị/publish preflight thật của Phim đã qua trong 22,86 giây, dừng **trước dispatch**, không upload/post;
SHA của cấu hình, hàng đợi và phiên tài khoản không đổi. Chromium loopback và UI Windows VI/EN đạt.
Lỗi tab được hiển thị đúng bước, kể cả lịch cũ đã ghi bốn mốc hoàn tất; không sửa nhật ký lưu của lịch đó.
Phản hồi model không hợp lệ có diagnostic ref và mã lý do giới hạn, không ghi nội dung model thô.
183 ca liên quan và 992 hồi quy toàn bộ đạt/exit 0; Ruff/format 211 file và source smoke/cleanup đạt.
Bằng chứng và giới hạn tại `13-validation.md`.
Lịch Phim ngắn hay cũ 50% vẫn chưa rõ kết quả; chưa khôi phục được phản hồi cũ và không tự đăng lại.
Chưa chứng minh model tự đăng hoàn toàn. Cần thoát hẳn/mở lại local để nạp mã; chưa build product trong lượt này.

Kiểm tra tiếp khi người dùng báo dừng ở chọn tệp: lịch Phim ngắn hay mới nhất thực tế failed/5%,
chỉ có bốn mốc tới chuẩn bị tệp và lỗi tabs_check_failed; chưa có mốc chọn file/agent mới.
Tiến trình local vẫn khởi động 09:49:20, trước sửa browser_tabs.py lúc 09:58:53 (giờ Việt Nam 2026-12-08),
trong khi lịch mới lưu 10:16:32. Native prepare + publish preflight bằng mã mới trên đúng Page đó qua 24,05 giây,
dừng trước dispatch, SHA hàng đợi/tài khoản/phiên không đổi. Cần khởi động lại ứng dụng để dùng sửa đổi.

## Nguồn local — Luồng từng yêu cầu/nền tảng (2026-12-08, chưa build)

Trong Lịch đăng có cột Bước hiện tại và bảng tám bước cho từng nơi: chuẩn bị → tab → tài khoản → tệp
→ chọn tệp trên trang → điền nội dung → gửi đăng → đối chiếu kết quả. Có nhãn riêng Fanpage/YouTube/TikTok,
thời gian thực, lỗi thao tác, tự theo dõi dòng đang chạy hoặc xem dòng khác. Đổi VI/EN tại chỗ.
Mỗi lần tạo nhiều nơi có batch/thứ tự; chờ nơi trước chạy xong rồi mới chuyển (cập nhật 12/12: lỗi/dừng/
chưa rõ không còn giữ các nơi sau). Khi nơi trước còn đang chạy thì có chỉ rõ tên nơi đang giữ lượt;
đổi giờ vẫn xếp lại theo lịch mới. Không suy đoán batch của lịch cũ hoặc tự retry bài chưa rõ.

Ghi `flow_steps`/`flow_updated` trên đĩa, đóng/mở giữ nhật ký và không đếm thời gian offline.
Observer đọc metadata browser-tool của đúng state OpenClaw 2026.11.1 bằng SQLite read-only trong worker;
không lưu transcript/snapshot/credential, không thêm dependency/dịch vụ. Không có event thì chờ, không tăng % giả.
Mốc chọn tệp không đồng nghĩa upload mạng hoàn tất; chỉ xác nhận thành công chung sau provider đối chiếu link.
Hướng dẫn và giới hạn tại `56-publishing-workflow.md`, kiểm chứng tại `13-validation.md`.
985 hồi quy/exit 0 và 176 ca chốt đạt; Ruff/format 211 file đạt, source smoke ok/cleanup hoàn tất.
Native Windows VI/EN/MP4/DPAPI và tiến trình+SQLite fixture đã kiểm tra; chưa đăng thật trong lượt này, chưa build.

## Nguồn local — Tự dọn tab và chỉ định một tab đăng (2026-12-07, chưa build)

Trước mỗi lượt tự động prepare/publish/verify, kiểm tra các tab nền tảng trong browser riêng,
dọn tab cũ an toàn và dùng lại một tab làm việc khi chuyển Page. Chờ Chrome xác nhận tab đã đóng;
tab ngoài các nền tảng được giữ nguyên. Không chạm browser thường, không đổi cookies/credential.
Bản soạn/tệp/tiến trình upload/login/hộp thoại chưa rõ được giữ, dừng trước dispatch với lỗi cụ thể.
Không coi spinner tải feed là upload. Không điều hướng đè nội dung vừa phát sinh khi đang dọn.

Thêm `providers/browser_tabs.py`, điều hướng ghim ID; request và prompt cung cấp `browser_target_id`,
chỉ dùng targetId đó cho snapshot/act/upload/navigate và mở permalink trên cùng tab.
Ngay trước dispatch kiểm tra lại vẫn đúng một tab nền tảng; tab biến mất hoặc xuất hiện tab mới thì dừng.
Kiểm tra/chuyển tư cách Page bằng DOM của F78 vẫn chạy trước khi giao nội dung cho agent.

972 hồi quy toàn bộ và 142 ca liên quan đạt/exit 0; Chromium thật trên loopback đạt 3 tab → 1, đổi Page giữ ID,
giữ draft/login/upload; source smoke đạt và Ruff/format 207 file đạt. Hồi quy ở `13-validation.md`.
Không thao tác tab/tác vụ thật đang chạy và không đăng video trong QA này. Chưa build;
thoát hẳn/mở lại local sau lượt đang chạy để nạp quy tắc cho các lượt tiếp theo.

## Nguồn local — Sửa nhận diện/chuyển tư cách Fanpage thật (2026-12-07, chưa build)

Đọc bốn lịch thật: Làm Tool mới lỗi `wrong_target` ở 5%; Phim ngắn hay dừng `login_required` ở 5%;
Phim dừng `run_failed` ở 50% với attempted=true; Reel Làm Tool cũ vẫn completed/100%.
Đọc trình duyệt riêng thật thấy vẫn đăng nhập: nhiều tab chung profile giữ tư cách/hộp thoại Switch cũ;
composer hiện skeleton trước khi có editor/tên người đăng. Mã trước chấp nhận title dialog quá sớm,
prepare còn phụ thuộc model đoán quyền, còn đánh dấu attempted trước cả preflight lượt publish.

Thêm `providers/facebook_session.py`: làm mới tab cũ sau kiểm tra không có draft/hộp thoại khác,
chuyển đúng Page qua banner và xác nhận của Facebook, chờ editor tải đủ và tên tư cách trùng Page.
Đối chiếu URL/heading/Quản lý trang; bỏ control bị che/ẩn. Không nhập chữ/chọn file/đăng ở helper.
Prepare Facebook trả bằng chứng DOM, không gọi model generate; YouTube/TikTok giữ luồng riêng.
Publish kiểm tra tư cách lại trước agent; attempted/committing chỉ ghi ngay trước giao lệnh thực tế.
Không tự chuyển lịch Phim chưa rõ thành chạy lại. CLI lỗi mới lưu summary không chứa phản hồi thô/credential
vào `.private/openclaw-runs/<ref>/diagnostic.json`, báo ref và phân biệt timeout khi envelope cung cấp.

Kiểm tra **bốn Fanpage thật đã lưu** (Làm Tool/Phim/Decor/Phim ngắn hay) chuyển tư cách, mở composer
đúng tên rồi đóng bản soạn trống đạt; không upload/post, SHA accounts/queue/sessions thật giữ nguyên.
961 hồi quy + 152 ca chốt đạt, UI VI/EN/Chromium fixture và source smoke đạt; Ruff/format 205 file đạt.
Chi tiết/lượt QA lỗi và giới hạn ở `13-validation.md`. Chưa build, chưa chứng minh model tự đăng hoàn toàn.
Mở lại local để nạp sửa; lịch lỗi/dừng an toàn có thể thử lại, Phim 50% phải kiểm tra bài trước.

## Nguồn local — Sửa giờ của lịch đăng đã lưu (2026-12-07, chưa build)

Trong **Lịch & kết quả đăng**, chọn một dòng → **Giờ đăng mới** (có lịch) → **Lưu giờ đăng**.
Lịch đang chờ hoặc lỗi/dừng trước khi gửi đăng được chuyển về chờ tới giờ tương lai mới;
giữ ID/video/caption/nơi đăng, không tạo tác vụ hoặc snapshot thêm. Không đổi lịch đang chạy,
đã có bài/remote ID/link hoặc kết quả chưa rõ; phải dừng/kiểm tra theo luồng hiện có trước.
Lưu trên đĩa và đọc lại; lỗi ghi giữ lịch cũ. Scheduler kiểm tra lại giờ trong lock trước khi chạy
để không dùng ứng viên cũ sau khi sửa. Giữ giờ tạo ý định riêng để bot replay không đổi lại lịch hoặc tạo trùng.
Telegram `/posts` hiển thị giờ hiện tại của từng lịch; chưa thêm lệnh Telegram sửa giờ lịch đã enqueue.

140 ca liên quan đạt (exit 0), Ruff/format 203 file đạt, source smoke ok/exit 0.
UI Windows VI/EN + MP4/DPAPI thật ở thư mục QA riêng đã kiểm tra lưu/mở lại và khóa lịch chưa rõ;
accounts/queue thật giữ nguyên, không đăng bài hoặc gọi model. Chi tiết ở `13-validation.md`.
Chưa build; mở lại bản local để dùng mã mới.

## Nguồn local — Thêm Fanpage không ghi đè trang cũ (2026-12-07, chưa build)

Kiểm tra dữ liệu hiện tại vẫn có ba Fanpage với ID/URL riêng, không thay dữ liệu khách khi QA.
Đã tái hiện lỗi: thêm với URL đã lưu âm thầm upsert tên trang, ô tên/URL lại giữ nguyên sau lần thêm trước.
Nút đổi thành **Thêm nơi đăng mới**; URL đã tồn tại báo tên trang cũ và không ghi dữ liệu.
Thêm thành công xóa trống tên/URL, chọn/cuộn tới dòng mới; lỗi giữ nội dung để sửa, đổi VI/EN tại chỗ.
Storage kiểm tra trùng trong lock; chặn tái dùng ID để ghi đè đích khác, vẫn giữ cập nhật credential/reconnect cũ.

117 ca liên quan đạt (exit 0), Ruff/format 202 file đạt. UI Windows VI/EN và đọc lại DPAPI thật
với ba trang fixture đạt; SHA accounts/queue của người dùng giữ nguyên. Xem `13-validation.md`.
Chưa build; mở lại ứng dụng từ source để nạp sửa đổi, không cần xóa các Fanpage đã lưu.

## Nguồn local — Ba nền tảng, nhiều Fanpage và lệnh Telegram (2026-12-07, chưa build)

Đã bổ sung đích TikTok bên cạnh Fanpage/YouTube Shorts; chọn nhiều nơi, Chọn tất cả/Bỏ chọn,
khai báo quyền xem/AI/trẻ em đúng nền tảng. Mỗi nơi có lịch, lỗi và link kết quả riêng.
Facebook prepare chỉ cho chuyển tư cách tới đúng Page được chọn; helper mở composer hiển thị,
bỏ nút ẩn gây lặp trước đây, chờ thấy dialog thật. Chưa đo helper này trên Facebook thật.

Telegram dùng cùng hàng đợi: `/publish` → video hoàn thành → một/nhiều nơi → xem lại → xác nhận;
có sửa tiêu đề/caption, hẹn giờ, `/posts` và thông báo link từng nơi. Chỉ chủ đã ghép trong chat riêng;
lưu ý định trước enqueue, replay chống tạo lịch trùng, phục hồi xác nhận dở ở trạng thái tạm dừng.
Dọn menu cũ đã gửi đủ kết quả, giữ lịch/video. Không tự đăng lại bài có kết quả chưa rõ.

921 ca hồi quy toàn bộ và 132 ca chốt đạt (exit 0), Ruff/format 202 file đạt;
giao diện Windows VI/EN và Chromium thật với web fixture đạt.
Source smoke đạt, xác nhận Telegram dùng chung SocialController; bot tắt và không đồng ý đăng mặc định.
Hồi quy toàn bộ và bằng chứng chi tiết ở `13-validation.md`; hướng dẫn ở `55-multi-platform-telegram.md`.
Không thay config/output/draft của người dùng, không build trong lượt này. Chưa live YouTube/TikTok,
nhiều Fanpage hoặc Telegram; không dùng Reel có operator hỗ trợ để khẳng định model tự đăng đạt.

## Nguồn local — Đã đăng thử Facebook có hỗ trợ trực tiếp (2026-12-07, chưa build)

Chủ tài khoản đã cho phép đăng bài thử và sẽ tự xóa sau. Dùng video/nội dung của lịch đã lưu,
đích Làm Tool; không cần xin lại quyền đăng. Lượt sản phẩm đầu: prepare đạt, publish chỉ đọc tabs/snapshot/text
rồi trả blocked/uncertain, không upload/click; tổng 778,64 giây, checkpoint giữ uncertain.
Đã tách prompt theo action để lệnh chỉ đọc của prepare/verify không xuất hiện trong publish,
thêm hướng dẫn act/upload đúng schema, snapshot efficient/compact/có giới hạn.
98 ca liên quan đạt với exit code 0 sau giữ QApplication cho toàn session kiểm thử.

Đã đối chiếu trace đầy đủ chỉ có 3 thao tác đọc, kiểm tra trang và hash trước thử lại. Lượt sau sửa đã gọi
act/click nhưng lặp lại ref của nút “Chia sẻ suy nghĩ...” bị ẩn, không chọn file. Đã dừng riêng cây tiến trình
QA để kết thúc vòng lặp; **luồng model tự đăng chưa đạt**. Không diễn giải 98 test hợp đồng là đăng thật tự động đạt.

Theo cùng ủy quyền, đã hỗ trợ trực tiếp bằng trình duyệt riêng: chọn file đúng SHA-256/dung lượng 147.127.841 byte,
điền caption đã lưu, kiểm tra actor Làm Tool/Công khai, qua các bước Reels và bấm Đăng cuối đúng một lần.
Facebook báo chia sẻ công khai; đã tìm permalink mới, mở Xem thêm và đối chiếu tên/caption/video qua provider thật.
Tác vụ gốc đã **completed/100%**, receipt đánh dấu `operator_assisted`; không tạo lịch/video khác và không xóa bài.
`logs/facebook-operator-publish/result.json`, `published-reel-verified.png`, `13-validation.md`.
Kết nối công cụ QA gián đoạn sau submit, chỉ kiểm tra lại bài đã gửi khi khôi phục, không submit thêm.
Cần sửa tiếp chọn control hiển thị/phục hồi lỗi tương tác và đo lại tốc độ trước khi coi AI tự đăng ổn định.

## Nguồn local — Kiểm tra Facebook thật, sửa phản hồi model (2026-12-07, chưa build)

Theo yêu cầu chủ tài khoản, đã thử luồng `prepare` chỉ đọc với phiên Facebook đã lưu và Fanpage Làm Tool.
Hai lượt trước sửa đọc được trang nhưng Qwen3.5:4b trả đoạn văn thay vì JSON; adapter từ chối đúng,
không coi lời khẳng định của model là receipt hợp lệ. Một lượt còn dùng sai tham số công cụ rồi phục hồi.
Đã thêm mẫu JSON với identity/version cụ thể, mặc định blocked, giữ kiểm tra request/action/đích;
prepare hướng dẫn chỉ đọc tabs + snapshot/text, không evaluate/click/upload/publish.
Lượt sau sửa: **ready/none**, receipt hợp lệ, DOM đích khớp, 2 browser tool calls và 0 lỗi,
tổng **265,11 giây**. Đây vẫn là thời gian chờ model đáng kể, không phải thời gian tải video lên.
Fingerprint queue/accounts/sessions giữ nguyên. Không tải video, tạo lịch mới hay đăng bài công khai.
`logs/openclaw-facebook-readonly-latest.json`, `logs/openclaw-facebook-contract-tests.txt`;
chi tiết và giới hạn ở `13-validation.md`. Chưa kiểm chứng upload/publish thật hoặc kênh YouTube thật.
Sau chốt prompt, 96 kiểm thử liên quan và Ruff/format 199 file đạt. Mở lại local để nạp mã mới.

## Nguồn local — Chẩn đoán OpenClaw đứng 5% (2026-12-07, chưa build)

Trên máy phát triển, profile OpenClaw trỏ Ollama cổng 11434 trong khi dịch vụ thực tế nghe 11435.
Đã sửa riêng profile OpenClaw do ứng dụng quản lý; giữ bản cấu hình cũ, không đổi cấu hình pipeline/global,
không chạy lại lịch thật. Cổng này là kết quả đo trên máy hiện tại, không phải giá trị mặc định cho khách.
Trước lượt agent, kiểm tra metadata dịch vụ/model/tools bằng worker, timeout/hủy và lỗi VI/EN rõ endpoint.
Ở 5%, bảng ghi đang chuẩn bị/kiểm tra AI; chi tiết hiển thị bước thực tế, tổng thời gian và thời gian bước,
heartbeat 2 giây; không tăng phần trăm giả hoặc coi đó là dung lượng đã tải lên.

Native Ollama nhận `params.num_ctx` đúng context đã chọn (cả profile cũ qua overlay), `num_predict=4096`,
tắt thinking cho lượt Ollama và cung cấp trực tiếp công cụ browser thay vì tool-search trung gian.
Qwen3.5:4b thật đã gọi browser status qua OpenClaw/Chromium thật: 1 tool, 0 lỗi; tổng thời gian model
92,04 giây trong QA máy hiện tại. Chỉ kiểm tra trạng thái browser riêng, không truy cập/đăng tài khoản thật.
884 hồi quy trước chốt context + 96 ca chốt đạt, Ruff/format 199 file, source smoke và UI Windows VI/EN đạt.
`logs/openclaw-real-agent-verified.json`, `logs/openclaw-live-status-native-latest.json`, `13-validation.md`.
Chưa build product; mở lại ứng dụng local để nạp mã và dùng lịch cũ để thử lại khi cần.

## Nguồn local — OpenClaw không còn chờ ở about:blank (2026-12-07, chưa build)

Luồng cũ khởi động browser rỗng rồi phụ thuộc model tự mở trang. Đã chuyển điều hướng sang CDP của app:
mở trang đăng nhập/URL Fanpage-kênh đã lưu trước lượt AI; verify có permalink thì mở link kết quả đã kiểm tra hợp lệ.
Ưu tiên dùng lại tab đúng đích hoặc tab trắng, tạo tab mới khi cần và gửi bring-to-front.
Chờ document rời about:blank và readyState interactive/complete trước khi báo đang chờ model;
lỗi tải/hủy/timeout có thông báo VI/EN và không dispatch thêm lượt AI trong lần điều hướng lỗi.
Không đổi browser profile, cookie hay dữ liệu/lịch của người dùng.

878 hồi quy Python đạt (232,19 giây); 85 ca tập trung đạt sau chốt điều hướng.
Ruff/format 197 file, pip check/source smoke đạt. Chromium thật đã tải HTML fixture loopback,
dùng lại tab trắng, tái dùng đúng tab và mở/đưa trang thứ hai lên trước; đã xem ảnh trang tải.
`logs/openclaw-navigation-native-latest.json`, `logs/openclaw-navigation-tests.txt`,
`logs/openclaw-navigation-regression.txt`, `logs/openclaw-navigation-source-smoke.json`.
Chưa dùng model hoặc đăng lên tài khoản thật trong QA; cần mở lại local để nạp mã. Chưa build product.

## Nguồn local — Chạy lại lịch đăng bị dừng/lỗi (2026-12-06, chưa build)

Đã sửa tác vụ OpenClaw dừng lúc chuẩn bị rồi kiểm tra kết quả bị chuyển thành uncertain và khóa Retry.
Publisher ghi checkpoint chuẩn bị/chưa gửi lệnh; nhận được cả bản cũ `uncertain/5%/social.interrupted/session trống`.
Nút **Chạy lại / tiếp tục** bật cho trạng thái lỗi/tạm dừng/chưa rõ. Chưa gửi lệnh thì thử lại trực tiếp;
có thể đã gửi thì yêu cầu xác nhận đã kiểm tra chưa có bài, giữ cùng video/nội dung, không tạo lịch mới.
Xác nhận **Chưa có bài · cho phép chạy lại** chỉ mở khả năng Retry, không tự đăng ngay.
Giữ uncertainty khi kiểm tra bị lỗi bất ngờ; đã có remote ID chỉ tiếp tục đối chiếu, không tải/đăng lại.
Nút Mở kênh/Fanpage dùng URL đã lưu trong trình duyệt riêng, không nối nhầm hash `oc_...` vào URL.

874 hồi quy Python đạt (168,90 giây); sau chốt UI/URL, 66 ca tập trung đạt (3,07 giây).
Ruff/format 197 file, pip check, source smoke và Windows UI thật đạt; popup VI/EN, mặc định không xác nhận,
Quay lại giữ trạng thái và xác nhận giữ cùng lịch/video. Tất cả dùng fixture; chưa gửi lệnh đăng thật.
Không sửa tác vụ thật trong quá trình QA; cần mở lại app local để nạp mã. Chưa build product.
Xem `54-openclaw-publishing.md`, `13-validation.md`, `logs/social-retry-*.txt`.

## Nguồn local — Chọn video hoàn thành để đăng (2026-12-06, chưa build)

Nút **Chọn video…** trong màn hình đăng mở thư viện tác vụ đã hoàn thành ngay trong app,
không mở thư mục trước. Có tên tác vụ, giờ cập nhật theo máy, tên tệp, tìm kiếm và tải lại;
mới nhất trước, chọn dòng/bấm đúp để dùng. Vẫn có nút chọn tệp khác từ máy.
Ưu tiên export hiện tại trong manifest (kể cả revision); thiếu export đã khai báo thì không thay bằng video gốc.
Quét/kiểm tra tệp chạy worker và dùng thư mục output hiện cấu hình. Chọn mới giữ nội dung đang soạn,
bỏ dấu đồng ý cũ để người dùng xác nhận lại; hủy không đổi video.
58 kiểm thử liên quan đạt; Ruff/format 196 file, pip check đạt. Native Windows đã bấm nút Chọn video,
chọn trong thư viện mà không mở file browser, VI/EN/800px/offline; fixture metadata, chưa đăng bài thật.
`logs/video-library-tests.txt`, `logs/video-library-native-latest.json`. Chưa build product.

## Nguồn local — Cài đặt OpenClaw/model trong UI (2026-12-06, chưa build)

Đã thêm **Cài đặt OpenClaw / model** trong Cài đặt AI và header màn hình đăng bài.
Cửa sổ VI/EN có kiểm tra Node/CLI, nút cài bản npm riêng sau xác nhận, tải Node chính thức,
chọn Ollama local hoặc API tương thích OpenAI, model/context/key, quản lý Ollama và thử tool calling.
Lưu tạo profile riêng, validate bằng CLI thật, giữ cấu hình ngoài và rollback khi không hợp lệ.
API key dùng Windows DPAPI + environment theo đúng profile, không hiện lại hay ghi rõ trong JSON.
Không đổi model khi đang đăng; lịch được tạm ngưng trong lúc mở thiết lập rồi khôi phục.

**860 hồi quy Python đạt** (172,50 giây); sau chốt snapshot key/điểm mở Cài đặt AI, **90 ca tập trung đạt**
(17,87 giây, gồm 20 ca mới). Ruff/format 193 file và pip check đạt. Source smoke có ba cờ setup mới.
UI Windows thật, config native Ollama/API được CLI 2026.11.1 validate, DPAPI thật, loopback HTTP và browser tool thật
đã kiểm tra với model-protocol fixture; key tới đúng endpoint. Không chạy model AI thật hoặc đăng bài thật.
Nhánh npm install mới được kiểm tra bằng runner fixture, chưa tải/cài lại gói thật hay thử trên máy Windows sạch.
Máy hiện có OpenClaw; chưa thay cấu hình model cá nhân. Product vẫn 0.5.11 cũ, chưa có thay đổi này.
Xem `54-openclaw-publishing.md` và `13-validation.md`.

## Nguồn local — Đăng bằng OpenClaw (2026-12-06, chưa build)

Theo yêu cầu mới, controller đăng bài đã chuyển sang OpenClaw điều khiển trình duyệt riêng.
UI bỏ các ô developer/OAuth/Apps Script, thay bằng kiểm tra OpenClaw, mở trình duyệt đăng nhập,
lưu URL/tên nơi đăng và kiểm tra bằng model. Giữ soạn bài, lịch local, bảng kết quả và tránh đăng trùng.
Hướng dẫn offline trong UI có hai tab VI/EN. Spec không còn đóng gói mẫu social-auth/config OAuth.
Luồng API/tài liệu 53 bên dưới chỉ còn là lịch sử; xem `54-openclaw-publishing.md` cho luồng hiện tại.

Đã kiểm tra native UI Windows, CLI npm OpenClaw 2026.11.1, config thật và Chromium loopback riêng.
CLI thật qua runner sản phẩm đã gọi browser/dispatch_action, 2 lượt giao thức model local, không có lỗi công cụ.
Đã sửa truyền cấu hình browser vào state, dùng state tạm ngắn để tránh lỗi SQLite đường dẫn lồng sâu,
và nhận terminal JSON để dọn CLI khi Windows còn giữ tiến trình sau kết quả.
840 hồi quy Python đạt (245,12 giây); sau chốt runner, 77 ca tập trung đạt (6,05 giây).
Ruff check/format 190 file và pip check đạt; source smoke, native UI VI/EN và CLI/browser thật đạt.
Chi tiết/bằng chứng ở `13-validation.md`. Model trong lượt CLI là fixture local, không phải AI thật.
Máy chưa có cấu hình model OpenClaw của người dùng; chưa đăng nhập/đăng lên tài khoản thật.
ZIP product vẫn 0.5.11 đã phát hành, **chưa chứa thay đổi này**.

## Nguồn local — Đăng tự động Fanpage / YouTube (2026-12-06, chờ cấu hình developer)

Đã có **Hướng dẫn sử dụng** ngay trên cửa sổ đăng tự động và **Hướng dẫn lấy cấu hình** dưới các ô developer.
Ba tab offline phân rõ khách sử dụng / chủ sản phẩm thiết lập Fanpage / chủ sản phẩm thiết lập YouTube,
liên kết chính thức chỉ mở khi bấm và có mạng. Có nút sao chép nguyên mã mẫu Apps Script, không kèm bí mật;
spec đã thêm mã mẫu vào dữ liệu bộ cài cho lần build sau. VI/EN đổi tại chỗ, cửa sổ 800×600 và clipboard thật
đã kiểm tra trên Windows: `logs/social-guide-native/result.json`. 51 ca liên quan đạt trong 4,06 giây;
Ruff check/format 187 file đạt. Chưa build product hay đăng thật.

Đã thêm **Mở nền tảng** ngay cạnh ô chọn nền tảng, dùng được khi chưa có video;
mở đúng trang Facebook/TikTok/YouTube trong trình duyệt mặc định, khóa khi offline.
18 ca publishing/network UI đạt; đã xem giao diện Windows thật tại `logs/platform-open-button.png`.
Ruff check/format đạt. Chưa build lại thay đổi nhỏ này.
Trong tab **Kết nối tài khoản** cũng có **Mở YouTube / Mở Facebook** riêng, không cần developer config.
Thiếu cấu hình được báo ngay dưới nút; bấm Kết nối mở phần cấu hình, không khởi chạy OAuth khi chưa có ID/URL.
51 ca UI/publishing đạt (4,43 giây), VI/EN/offline và thao tác mở trang không credential đã kiểm tra;
native UI tại `logs/social-open-browser/missing-config-vi.png`. Cần khởi động lại tiến trình local để nạp mã mới.

Nền tảng có nút **Đăng tự động · Fanpage / YouTube**: kết nối bằng trình duyệt, chọn nhiều nơi đăng,
video đã xuất/tệp local, tiêu đề/mô tả/hashtag, hiển thị/khai báo YouTube, đăng ngay hoặc lịch theo máy.
Token và upload session lưu Windows DPAPI; có bản video riêng + SHA-256, lịch mới nhất trước,
tiến độ tải/xử lý/link, hủy/tiếp tục/kiểm tra và chặn lặp bài khi mất xác nhận.
Lịch vẫn chạy khi đóng hộp thoại, cần ứng dụng mở/mạng/bản quyền online; mở lại quá giờ cần xác nhận.
Fanpage dùng Video API/file handle và Apps Script OAuth riêng, không đưa App Secret vào bộ cài.
YouTube dùng Desktop PKCE/loopback/refresh token và resumable upload; TikTok giữ đăng thủ công.

**814 hồi quy Python đạt** trong 170,18 giây; sau chỉnh giao diện, **51 ca tập trung đạt** trong 4,40 giây
(gồm 33 ca mới cho tính năng). **43 ca Node đạt**: 37 API license cũ + 6 Apps Script OAuth mới.
Ruff check/format 186 file, pip check đạt. Source diagnostics có 5 cờ mới, không gọi mạng đăng bài.
Windows UI VI/EN/800×600, PyAV video thật và DPAPI thật đã kiểm tra; packet API dùng MockTransport,
Apps Script dùng Node VM. `logs/social-regression.txt`, `.xml`, `logs/social-final-ui-tests.txt`,
`logs/social-api-tests.txt`, `logs/social-source-smoke.json`, `logs/social-native/result.json`.

Chủ sản phẩm đã có app developer và sẽ gửi cấu hình sau. Code/hướng dẫn/cấu hình build tùy chọn đã sẵn sàng;
chưa triển khai Apps Script hay đăng thật, chưa chứng minh xét duyệt/quyền/upload thực tế trên tài khoản khách.
**Chưa build lại**; ZIP product vẫn 0.5.11, chưa chứa tính năng này. Xem `53-social-publishing.md`.

## Bản product mới nhất — 0.5.11 (2026-12-05)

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

Các mục nguồn local bên dưới là lịch sử kiểm chứng trước khi đóng gói 0.5.11.

## Nguồn local — Album Douyin và khung che/chữ (2026-12-05, chưa build)

Đã tải album Douyin → MP4 có nhạc gốc, ảnh đúng thứ tự, mặc định Chỉ tải khi nhận album;
giữ riêng ảnh/nhạc, có cache/hủy/tiếp tục. Sửa ưu tiên ảnh hiển thị trước biến thể download có dấu;
ảnh đầu của đúng bài khách đã được tải/kiểm tra không còn dòng ID do biến thể đó thêm.
Nút **Khung che & chữ** cho nền trắng, nội dung sửa/để trống, kéo ngang/dọc, vị trí/kích thước/màu/cỡ/độ đậm.
Lưu/xuất tạo revision MP4 và bộ PNG album đã chỉnh; nguồn và revision cũ giữ nguyên, draft/VI/EN.

**780 hồi quy đạt**, không lỗi/bỏ qua, 150,58 giây; sau chốt đo font/khoảng trắng, **20 ca đạt**, 9,93 giây.
Ruff check/format 177 file và pip check đạt. Log `logs/album-cover-regression.txt` / `.xml`,
`logs/video-overlay-final-tests.txt`; 79 ca album/Douyin/browser riêng đạt trước tích hợp lớp.
Native UI Windows tải đúng album 6 ảnh/nhạc → **720×956, 34,933333 giây, 1.048 frame**,
audio tương quan 0,99854 với nguồn PCM, Qt phát/nạp frame/audio được. Đã xuất thêm khung trắng/chữ
trên video và 6 ảnh, kiểm tra SHA nguồn, ảnh/pixel/VI/EN. Bằng chứng ở `logs/douyin-album-native-ui/`
và `logs/douyin-cover-native/`. Xem `51-douyin-albums.md`, `52-editable-cover.md`.
Product vẫn **0.5.10**, chưa build lại; chưa thử bản đóng gói trên máy sạch.

## Lịch sử chẩn đoán bài ảnh Douyin (2026-12-05, trước khi thêm tải album)

Link `v.douyin.com/ic8wwApd-tw/` chuyển tới `/note/7551027449367366946`, thuộc nhánh bài ảnh/album
chưa được tác vụ tải video hỗ trợ. Đã thay lỗi chung bằng thông báo VI/EN đúng loại bài, nhận cả
link note trực tiếp và link ngắn chuyển hướng; không báo đã tải được ảnh/video. 59 kiểm thử liên quan đạt,
provider/browser/Deno thật trả lỗi phân loại mới trong 7,23 giây. Chưa lấy trọn metadata ảnh/nhạc,
chưa thêm tải album hay ghép album thành MP4. Xem `24-douyin-download.md`, `logs/check-douyin-share.txt`.
Product vẫn **0.5.10**, chưa build lại.

## Nguồn local — Nền phụ đề tự co giãn (2026-12-05, chưa build)

Thêm tùy chọn tự co giãn nền đè theo chữ gốc và câu dịch từng câu, OCR CPU chạy trên máy.
Có vùng dò/vị trí/khoảng đệm, dò khung xem trước trong worker và VI/EN; giữ chỉnh tay và các tùy chọn màu/độ đậm.
Xuất ngắn/chunk đều nhận chữ sau trim/crop/fit; tiếp tục giữ phần xuất đã xong, tương thích checkpoint cũ.
**736 hồi quy đạt**, 0 lỗi/bỏ qua, 168,52 giây; gồm 16 ca riêng OCR/MP4/Qt và dừng/tiếp tục.
Sau chốt đổi ngôn ngữ, 53 ca nền/vị trí/editor đạt trong 30,77 giây. Ruff check/format 169 file,
pip check và git diff --check đạt (Git có nhắc chuẩn hóa CRLF). Log ở `logs/adaptive-cover-regression.txt`
và `.xml`, `logs/adaptive-cover-final-tests.txt`.
Đã xuất đoạn nguồn chữ Trung 7,7 giây và kiểm tra ảnh so sánh; bằng chứng ở `logs/adaptive-cover-native/`.
Xem `50-adaptive-subtitle-cover.md`. Product vẫn **0.5.10**, chưa build lại.

## Nguồn local — Mẫu bình luận đọc theo Shorts (2026-12-05, chưa build)

Đã đối chiếu video `rSvAGiLaoic` và sửa bố cục: hero phủ toàn khung, thẻ đọc căn giữa/giữ tỉ lệ,
chọn vùng riêng từng ảnh, intro và lựa chọn OCR nội dung bài/bình luận. Có nút **Mẫu bình luận đọc**;
dự án mới dùng sẵn, draft cũ không tự đổi. Phần body nhận chữ rồi chọn ID dòng, không tự viết thêm.
Model thật lọc đúng hai thẻ mẫu, Windows TTS tạo clip 7,243 giây; native UI VI/EN/800×600 đạt.
Thử thêm bình luận tiếng Việt: bỏ metadata, giữ đúng số "2 ngày" trong câu.
**720 hồi quy đạt**, 0 lỗi/bỏ qua, 146,86 giây; Ruff check/format 167 file và pip check đạt.
`logs/comment-layout-regression.txt` / `.xml`; bản thử tiếng Việt ở `logs/comment-layout-native/body-vi.json`.
Xem `49-comment-video-layout.md`, `logs/comment-layout-native/`. Product vẫn **0.5.10**.

## Nguồn local — Tạo video từ ảnh (2026-12-05, chưa build product)

Nút **Tạo video từ ảnh** cạnh **Xử lý hàng loạt** mở cửa sổ riêng, không chặn Cài đặt AI.
Nền/ảnh gốc giữ xuyên suốt, từng ảnh đọc xuất hiện theo audio PCM thật, rồi ẩn/chuyển ảnh.
Có OCR vision local, chọn nguyên văn/dịch, nhập/sửa chữ, ngôn ngữ/nam/nữ/online/Windows,
nghe thử, kéo vị trí/kích thước lớp, đổi thứ tự, lưu dự án/draft và dừng/tiếp tục xuất.
Kết quả vào Lịch sử/Edit video; giữ revision cũ, cổng bản quyền/mạng/consent và cache có hash.

**702 hồi quy đạt**, gồm 20 ca riêng; Ruff check/format 166 file và pip check đạt.
Lượt chốt 144,39 giây: `logs/image-video-final-regression.txt` / `.xml`.
Native UI VI/EN và cửa sổ 800×600 đã kiểm tra. Qwen 3.5 4B thật đọc hai ảnh
mẫu Việt/Anh, dịch sang Anh và Windows TTS nữ tiếng Anh xuất MP4 11,709 giây.
`Pillow==13.0.0` đã thêm vào lock/cài trên venv; pip check đạt, giữ nguyên pin Whisper/PyAV.
Xem `48-images-to-video.md` và `logs/image-video-smoke/`. Chưa đổi product **0.5.10**.

## Nguồn local — Edit video (2026-12-05, chưa build product)

Nút **Edit video** cạnh **Video mới** mở timeline cắt/tách/ghép các đoạn của một nguồn.
Có bỏ/đổi thứ tự/cắt ngắn đoạn, hoàn tác/làm lại, sửa chữ và thời gian câu,
kéo phụ đề lên/xuống trên hình và dùng lại tùy chỉnh nền/chữ. Câu và nhân vật đi theo đoạn.
Lưu nháp qua Lịch sử; xuất vào hàng đợi, checkpoint từng đoạn và khôi phục sau restart,
không chạy lại ASR/dịch. Giữ video nguồn/revision cũ; hỗ trợ thêm phụ đề thủ công cho tác vụ download.

17 ca riêng và Windows native đã kiểm tra: nguồn H.264 720×960/22 câu nhận được hình,
không có player error; phát đoạn cuối nối về đầu đúng thứ tự. Log `av1_mf` vẫn xuất hiện
khi Qt dò codec nhưng không làm video này lỗi. Xem `47-video-editor.md` và
`logs/video-editor-native.json`, `logs/video-editor-playback.json`.
Lượt chốt **682 Python test đạt**, không bỏ qua/lỗi; Ruff check/format 159 file đạt.
Báo cáo `logs/video-editor-final-regression.txt` / `.xml` (379,57 giây).
Product bên dưới vẫn là **0.5.10**, chưa chứa Edit video; cần chạy lại source local để thử.

## Product 0.5.10 — 2026-12-05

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


## Telegram trả thêm nội dung đăng — 0.5.10 đã build, 2026-12-05

Đã thêm tin nhắn tiêu đề/hashtag trả lời video, hai nút Sao chép và gửi lại riêng phần chữ.
Ưu tiên bài lưu, đề xuất từ phụ đề đúng revision bằng AI local/cache; fallback metadata khi AI không sẵn sàng/hết 90 giây.
Worker chữ riêng, không chặn nhận lệnh/upload video; outbox/restart/uncertain, tương thích dữ liệu cũ và VI/EN.
Các ca liên quan và Qwen 4B thật/cache đã thử; Telegram gửi tin/nút copy dùng fixture, chưa có Token để thử dịch vụ thật.
665 hồi quy + 88 ca chốt liên quan đạt; Ruff 155 file và pip check đạt. **Đã build EXE/ZIP 0.5.10**;
ZIP 0.5.9 bên dưới là lịch sử. Xem `46-telegram-post-text.md`.

## Product 0.5.9 — 2026-12-05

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


## Tên tác vụ và đăng nhập Khám phá — 0.5.9 đã build, 2026-12-04

Đã thêm tên `Video • ngày giờ tạo • thời lượng • tiêu đề`, lưu manifest, dùng Tác vụ/Lịch sử/Telegram,
giữ qua restore/tiếp tục/xuất sửa và đọc tương thích tác vụ cũ. ID/checkpoint không đổi.
Chọn Douyin/Rednote trong Khám phá hiện Kiểm tra đăng nhập và Mở trình duyệt đăng nhập.
Phiên riêng lưu lại và dùng cho cả hai nút tìm, khóa profile, worker/hủy/offline/VI/EN.
646 hồi quy đạt; Windows UI, DOM fixture trong Chromium và lưu cookie thử nghiệm qua restart đã kiểm tra.
Trang công khai thật: Douyin cần xác minh, Rednote cần đăng nhập; chưa kiểm chứng bằng tài khoản thật.
Lượt tập trung có timeout gửi lại Telegram chưa rõ nguyên nhân; chạy riêng và có theo dõi đều đạt, xem tài liệu 45.
**Đã build và kiểm tra EXE/ZIP 0.5.9**; product 0.5.8 bên dưới là lịch sử. Xem `45-task-names-and-platform-login.md`.

## Product 0.5.8 — 2026-12-04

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


## Telegram riêng từng khách — 0.5.8 đã build, 2026-12-04

Đã có nút Telegram cạnh phiên bản/Hỗ trợ, Token riêng lưu DPAPI, ghép tài khoản bằng mã có hạn.
Nhận link/chọn cài đặt từ chat riêng, đưa vào hàng đợi, thông báo và gửi MP4; tạo bản nhẹ dưới 48 MB giữ gốc.
Có pause/resume/gửi lại không chạy AI lại, khôi phục sau restart, bot không chặn UI và thu khay.
633 Python hồi quy + 54 ca liên quan + 27 ca chốt đạt; Windows UI, source diagnostics và FFmpeg thật đã đo.
Telegram/model trong phép tích hợp dùng fixture; chưa có Token cá nhân để kiểm chứng bot thật.
Đã kiểm tra EXE/ZIP 0.5.8. Product 0.5.7 bên dưới là lịch sử. Xem `44-telegram.md`.

## Product 0.5.7 — 2026-12-04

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


## Sửa chất lượng Khám phá — source 0.5.7, 2026-12-04

Đã tái hiện `video hài` đọc được 28 thẻ nhưng bị lọc hết; chỉ mục nguồn đầu lỗi thì không chạy fallback.
Nút Tìm video kết hợp nguồn, bổ sung khi thiếu; sửa từ chung/hashtag, xếp khớp tiêu đề và đếm từng nền tảng.
606 Python hồi quy và 120 ca liên quan đạt; UI Windows thật ba từ khóa `video hài`, `phấn phủ`, `video ai` có 10 YouTube mỗi từ.
TikTok lỗi dịch vụ, Douyin xác minh và Rednote hạn chế IP trên máy QA; chưa khẳng định cả bốn nguồn đều lấy được video.
Đã đóng gói bản sửa 0.5.7; mục product 0.5.6 ở dưới là lịch sử. Chi tiết `43-discovery-quality.md`.

## Product 0.5.6 — 2026-12-04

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

## Lịch sử trước khi đóng gói 0.5.6

Các trạng thái chưa build/product 0.5.5 dưới đây là ghi nhận tại thời điểm kiểm tra source.

## Tìm ngầm trên nền tảng — 2026-12-04

Đã đổi nút mở tab ngoài thành Tìm ngầm trên nền tảng: phiên Edge/Chrome/Cốc Cốc riêng đọc DOM/link vào bảng,
cập nhật từng nền tảng, dùng lại từ khóa Việt/Anh/Trung và lọc sai chủ đề. Tự đóng browser khi xong/hủy/offline/lỗi;
kiểm tra cổng đã đóng rồi mới báo 100%, giữ thanh tiến độ sau hoàn tất. Không đóng browser cá nhân.
Đã kiểm tra UI Windows lấy ba link YouTube thật, không tab ngoài, browser đóng trước 100%.
Douyin đang xác minh, Rednote hạn chế IP, TikTok báo lỗi dịch vụ trên máy QA; có thông báo riêng, không tạo dữ liệu giả.
85 ca liên quan và lượt hồi quy chốt **571 Python đạt** (111,29 giây), process exit 0;
`logs/platform-browser-regression-verified.txt` và `.json`. Ruff check/format 137 file đạt.
Không đổi dependency; source chưa build, product 0.5.5 giữ nguyên. Xem `42-platform-background.md`.

## Sửa tìm theo từ khóa và ngôn ngữ — 2026-12-04

Khám phá tách Ngôn ngữ từ khóa tìm khỏi Ngôn ngữ hiển thị/AI; giữ nguyên hoặc dịch sang Việt/Anh/Trung/cả ba.
Bấm Tìm tự dịch nếu chưa có, cho xem/sửa bản dịch, dùng đúng phrase và search_lang mỗi lượt tìm,
giữ bản dịch khi mạng lỗi, bỏ bản dịch cũ khi đổi từ khóa/ngôn ngữ. Lọc kết quả và lịch sử theo nhiều từ/cụm/chữ Hán;
video MỸ MỸ của truy vấn `Mỹ phẩm phấn nền` đã bị loại khỏi cache khi đọc, không xóa dữ liệu gốc.
Lượt chốt 554 Python đạt; 82 ca liên quan đạt sau sửa cleanup Worker; Qwen 4B thật dịch ví dụ sang `Makeup foundation` / `化妆品粉底`.
UI Windows VI/EN đã kiểm tra; tìm API success dùng fixture, chưa xác minh live với key hợp lệ.
Sửa thêm deadlock Qt/PySide khi worker bị hủy cùng lúc GUI polish QComboBox: chuyển affinity worker về UI sau task trước deleteLater.
Ruff check/format 135 file. Source chưa build, product 0.5.5 giữ nguyên. Chi tiết `41-content-and-discovery.md`.

## Source sau 0.5.5 — nội dung đăng và khám phá (2026-12-04)

Đã thêm TXT lời thoại theo revision/đoạn xuất; AI local tạo tóm tắt và ba phương án caption/hook/CTA/hashtag
từ phụ đề mới nhất, gồm sửa chưa xuất lại, có lưu và áp dụng có chủ đích. Nút Khám phá cạnh Tác vụ:
tìm nhiều nền tảng, từ khóa Trung/Anh, dịch tiêu đề/phân tích kết quả, nguồn/thời điểm, thư viện ý tưởng,
CSV và chuyển link sang nguồn tác vụ mới. Chia sẻ lượt Ollama với hàng đợi; hủy, offline gates, VI/EN.
526 Python hai app đạt; 44 ca tập trung đạt sau bổ sung nhận diện token Brave sai HTTP 422/ngôn ngữ từ khóa;
ruff check/format 132 file, pip check đạt. Qwen 4B thật tạo ba phương án, UI Windows đã xem.
Nguồn công khai thực trống/bị yêu cầu xác minh; chưa có Brave key hợp lệ để kiểm chứng kết quả live.
Hashtag ghi là liên quan/quan sát từ kết quả, không gắn nhãn hot khi chưa có bằng chứng.
**Chưa build hai tính năng mới**; product 0.5.5 bên dưới giữ nguyên. Chi tiết `41-content-and-discovery.md`.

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

## Lịch sử kiểm tra source trước khi build 0.5.5

## Source sau 0.5.4 — di chuyển phụ đề (2026-12-04)

Đã thêm kéo vùng phụ đề lên/xuống trong Tùy chỉnh nền & chữ, thanh trượt/ô % và nút Trên/Giữa/Dưới.
Đổi giữa Đè lên video/Dưới video ngay trong dialog; di chuyển áp dụng cho overlay, cả nền và chữ;
kiểu dưới hình vẫn giữ dải riêng. Viền kéo chỉ ở preview, giữ vùng trong khung.
Preview tính aspect/crop/fit và giải mã frame từ mốc đoạn đã chọn trong worker. Áp dụng giữ vị trí vào
options/draft/manifest; chỉnh rồi xuất lại không chạy ASR/dịch. Job cũ thiếu trường mới mặc định dưới 100%.
483 Python hai app đạt (112,27 giây), 18 ca vị trí chạy lại đạt; ruff check/format 123 file.
Đã kiểm tra pixel FFmpeg thật, khung dọc/chunk band, native Windows kéo đến 30%, VI/EN cùng widget,
và xem frame video xuất đối chiếu preview. JSON config cá nhân giữ nguyên.
**Chưa build**. Chi tiết `40-caption-position.md`.

## Source sau 0.5.4 — phiên bản driver/Ollama (2026-12-04)

Đọc phiên bản display driver NVIDIA bằng NVAPI System32, tách với mức CUDA API; không chạy shell,
không cài/sửa driver. Cài đặt AI hiện driver dưới cấu hình máy và model dịch, cảnh báo dưới ngưỡng tài liệu
Ollama (550 chung, 570 cho compute 5.0–6.2), nút mở trang NVIDIA, khóa link khi offline.
Kiểm tra model đọc thêm phiên bản dịch vụ Ollama qua GET /api/version; endpoint này lỗi/không có vẫn xem model được.
Đây là cảnh báo theo tài liệu ngày 04/12/2026, không so số version driver với số version Ollama,
không chứng nhận mọi CUDA/PTX tương thích hoặc tự chặn/fallback CPU. Thiếu dữ liệu thì báo chưa xác định.
465 Python hai app đạt, 66 ca UI/thiết bị chạy lại sau sửa cuộn tab Cấu hình xử lý đạt;
ruff check/format 122 file. UI Windows VI/EN cảnh báo driver mô phỏng đã xem, config cá nhân giữ nguyên.
Máy kiểm tra Intel/0 CUDA; NVAPI phiên bản NVIDIA dùng mô phỏng, chưa xác minh trên máy khách.
**Chưa build**. Chi tiết `39-driver-versions.md`.

## Source sau 0.5.4 — lỗi Ollama CUDA/PTX trên máy khách (2026-12-03)

Ảnh mới: nhận dạng hoàn tất, bước dịch lỗi HTTP 500 / runner 0xc0000409 và
`the provided PTX was compiled with an unsupported toolchain`. Lỗi thuộc bộ chạy CUDA của Ollama,
độc lập lựa chọn CPU/CUDA Whisper. Đã đối chiếu issue Ollama #19485 cùng GTX 1080/lỗi;
người báo sửa được bằng driver 582.78. Chưa biết driver/Ollama máy khách, không cam kết phiên bản cụ thể.
Source có thông báo VI/EN riêng với hướng dẫn driver đúng card/Windows, khởi động lại và Tiếp tục;
áp dụng cả dịch và Khởi động model, không tự retry lỗi tương thích, không đổi cấu hình hoặc fallback CPU.
444 Python hai app đạt (24 ca liên quan đạt riêng); ruff check/format 121 file đạt.
UI Windows VI/EN trạng thái lỗi mô phỏng đã xem, hướng dẫn hiển thị đủ.
Chưa sửa/cài trên máy khách, chưa build. Chi tiết `38-ollama-cuda-toolchain.md`.

## Source đang sửa sau 0.5.4 — nhận dạng chờ lâu (2026-12-03)

Ảnh báo `large-v3 / cpu / int8_float32 (yêu cầu cpu)`; cấu hình local lưu `cpu/int8`,
không phải bằng chứng engine đang chạy CUDA. Không sửa config cá nhân. Đã thêm trạng thái chờ
Whisper mỗi 15 giây khi nạp model, chuẩn bị âm thanh hoặc chưa trả thêm câu; hiện số câu/mốc đã lưu.
Giữ phần trăm đo được; ETA nhận dạng tính cả thời gian chờ cửa sổ suy luận và ẩn khi 15 giây không tăng %.
Cảnh báo medium/large-v3 đang dùng CPU; giải phóng model cũ trước khi nạp model thay thế.
Checkpoint ASR v2 không buộc thiết bị/compute; đọc cả v1 để đổi CPU/GPU rồi tiếp tục cùng nguồn/model/ngôn ngữ.
438 test Python hai app đạt; ruff check/format 121 file. Whisper base CPU thật: dừng sau một câu,
đổi int8→auto và tiếp tục, 1→4 câu, checkpoint hoàn tất; UI Windows VI/EN trạng thái chờ/ETA đã xem.
Chưa kiểm chứng NVIDIA thật hoặc tái hiện treo của máy khách; heartbeat không chứng minh native engine tiến triển
và không cưỡng bức hủy lệnh SDK. Chi tiết `37-asr-waiting.md`; **chưa build thay đổi này**.

## Product 0.5.4 (lịch sử)

Bản **0.5.4** (lịch sử), build `rebuild-0.5.4-20261203-213308` (2026-12-03, giờ Việt Nam).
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

## Lịch sử 0.5.3

Bản **0.5.3** (lịch sử), build `rebuild-0.5.3-20261203-125807` (2026-12-03, giờ Việt Nam).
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

Hỗ trợ Douyin 2026-12-03: ảnh khách còn giao diện Cookie cũ. `dist/VideoAIStudio.zip` là 0.4.4;
`bannew.zip` khớp 0.5.2, đã khôi phục thêm bản sao ZIP tên gốc theo manifest. Probe đúng link trong ảnh
thành công trên máy phát triển (video 183,274 giây); chưa xác minh phiên bản/mạng của máy khách.
Không sửa mã/build lại; xem `24-douyin-download.md`.

**Quản lý Key 1.2.0 / server API v4 — 2026-12-02:** đã bổ sung và build Key dùng thử chung nhiều máy,
cùng ngày hết hạn do chủ sở hữu chọn; Key thường giữ một máy. EXE quản lý chính đã cập nhật, giữ kết nối cũ.
351 test Python (hai app) + 37 API đạt; native VI/EN và file Code.gs đi kèm đã kiểm tra.
**Google thực vẫn API v3, cần chủ sở hữu triển khai Code.gs mới trước khi tạo Key thử; chưa tạo Key thật.**
Khách tiếp tục dùng Video.O.T 0.5.2, không cần rebuild product. Xem `34-shared-trial-key.md`.

Bản **0.5.2** (lịch sử), build `rebuild-0.5.2-20261202-150139` (2026-12-02, giờ Việt Nam).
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

Lịch sử bản 0.5.1: `rebuild-0.5.1-20261202-122242`, CPU/GPU và Cài đặt AI chỉ xem khi tác vụ chạy; EXE/ZIP cũ giữ nguyên.

Lịch sử bản 0.5.0 trước đó:

Cập nhật 2026-12-02, giờ Việt Nam. Source và EXE tại thời điểm đó **0.5.0**.
**Trước build 0.5.1, source đã có sửa:** mở Cài đặt AI để xem khi có tác vụ,
kiểm tra CPU/GPU trong worker, log thiết bị Whisper thực và thông tin VRAM Ollama; tách lỗi thiết bị
khỏi lỗi cache model. Máy hiện tại Intel Iris Xe/0 CUDA; Whisper base Auto thật chạy CPU/int8_float32.
Regression 311 + 13 focused và UI/native đạt; xem `31-ai-device-runtime.md`. Chưa kiểm chứng GPU NVIDIA thật.
Đã build/cập nhật product và ZIP sạch: Douyin phiên khách không nhập token/cookie, bỏ menu cookie;
bao gồm nhập hàng loạt, phân vai giọng thủ công, cắt/đổi khung, Tác vụ mới, lưu %/checkpoint khi đóng.
304 test Python + 25 API test đạt; ruff 106 file; 49 module đóng gói khớp source.
Đã build lại từ mã hiện tại: **`rebuild-0.5.0-20261202-093658`**, không thay đổi phiên bản tính năng.
Candidate `dist/release-20261202-093737-591a54/VideoAIStudio`; EXE chính/alias ở `dist/VideoAIStudio`.
ZIP gửi khách mới nhất `dist/Video.O.T-0.5.0-Windows-x64-20261202-093658.zip`, 252.330.861 byte/519 file,
không config cá nhân/output/cache/model. Native gate + smoke decoder/FFmpeg/Deno/theme/QR/
Whisper base cache/giọng Windows đạt ở candidate và canonical. Giữ cấu hình/output/draft cũ.
Lần build lại: 304 test Python đạt trong 193,60 giây, 25 API đạt; báo cáo `logs/latest-product-rebuild.json`
và `dist/LATEST_PRODUCT.json`. ZIP lần trước được giữ nguyên.
Xem `24-douyin-download.md`, `29-batch-voices-clips.md`, `30-resume-checkpoints.md`, `14-windows-release.md`.

Mốc 0.4.5 trước đó: theme cố định, ảnh nền và QR đóng gói đầy đủ;
257 Python + 25 API test, 39 module khớp source, smoke/model/giọng offline/native gate đạt.
Bản này có phiên bản/Hỗ trợ ở chân màn hình chính và
Đăng ký sử dụng ở màn hình nhập Key, chung cửa sổ QR Zalo VI/EN, mở được offline/chưa Key.
Đã có `qr.png` gốc, copy nguyên byte vào assets và xem được
ở cửa sổ Hỗ trợ/Đăng ký. Xem `27-support-registration.md`.
Product có theme tối cố định toàn ứng dụng và ảnh nền chính/các dialog,
không lấy màu sáng/tối Windows. Xem `28-fixed-theme.md`.
Đã sửa hai lỗi hàng đợi, build/kiểm tra và cập nhật EXE chính cùng alias, giữ cấu hình/dữ liệu cũ.
Đã hoàn thiện MVP cho workflow video → phụ đề → chỉnh sửa/xuất lại theo yêu cầu hiện tại.

## Đã có

- Thử tải không tài khoản: TikTok tải trực tiếp được; **prototype phiên khách Douyin** giữ link modal
  đã tải đúng video 37:01,7, MP4 256,56 MB, giải mã hình/tiếng đầu/giữa/cuối.
  2026-12-02: tìm thêm 8 link web, **8/8 MP4 hoàn tất**, 97.995.083 byte, 8 profile khách mới;
  audit hình/tiếng đầu/giữa/cuối cả 8 file đạt, từ 12,6 giây đến 4:33,5.
  0.5.0 đã tích hợp provider Python + Deno đóng gói + Edge/Chrome khách riêng, bỏ nút Cookie/Token;
  không cần Node.js hoặc cookie cá nhân. Kiểm tra UI tải thật/VI/EN/hủy trình duyệt đạt.
  Matrix sau build bằng provider và Deno/helper lấy từ bundle: **8/8** MP4, hình/tiếng đầu/giữa/cuối đạt;
  report `logs/douyin-release-0.5.0.json` (harness source khớp PYZ; EXE gate kiểm tra riêng).
  Xem `24-douyin-download.md`, report `logs/douyin-guest-verified.json`.
- 0.5.0: **Lưu tiến độ và tiếp tục sau khi đóng hẳn**: giữ %/đồng hồ, cả chỉnh sửa/xuất lại;
  ASR lưu từng câu, dịch/giọng dùng lại cache, video dài chia đoạn xuất khoảng 60 giây.
  Đã kiểm tra tắt cưỡng bức tiến trình QA và Whisper base thật offline; đã có trong product.
  Xem `30-resume-checkpoints.md` về điểm lưu, thời gian và giới hạn phần đang xử lý.
- 0.5.0: nút **Tác vụ mới** cạnh **Tác vụ** trên header, VI/EN và Ctrl+N; về bước nhập
  video sau khi xem lịch sử/kết quả, lưu bản nháp và giữ job đang chạy trong nền.
  Kiểm tra workflow/history/draft/queue và screenshot 1240×820; đã có trong product.
- Source: **Xử lý hàng loạt** dán link/chọn tệp/thư mục, kiểm tra nền, chọn cấu hình một lần,
  xác nhận thêm nguồn hợp lệ; giữ nguồn lỗi để sửa, dùng hàng đợi 3 job hiện có.
- Source: **Giọng theo nhân vật** gán từng câu, nam/nữ/rate/pitch/pause riêng; lưu phân vai
  và cache theo giọng, giữ consent/engine/ngôn ngữ chung. Chưa tự nhận diện người nói.
- Source: **Cắt video & khung hình** theo giây, 9:16/1:1/16:9, fit/crop/vị trí/cạnh ngắn;
  SRT/TTS đổi mốc theo đoạn xuất, khung tính cả dải phụ đề. Hỗ trợ download-only và xuất lại,
  giữ source/revision. 277 Python test, ruff 99 file; chưa build product mới.
- 0.4.5: theme chung Fusion/palette tối/QSS đầy đủ, bảo vệ khỏi thay palette lúc chạy.
  Nền `bg.png` giữ nguyên trên màn hình chính và dùng chung cho các dialog; scroll/tab
  không còn nền trắng làm bạc màu chữ. 257 Python test, ruff check/format (93 file) đạt;
  đã xem screenshot và probe palette giả lập. Product đã build/smoke/native gate đạt;
  cấu hình cũ giữ nguyên, chưa kiểm tra trên máy khách. Xem `14-windows-release.md`.
- 0.4.5: chân màn hình phiên bản/Hỗ trợ, nút Đăng ký trước kích hoạt,
  cửa sổ liên hệ local không request mạng/ghi Key; cập nhật VI/EN tại chỗ, thiếu ảnh có
  thông báo và số Zalo. Bố cục đã xem bằng screenshot source với cấu hình QA riêng.
  253 Python test/91 file format đạt ở mốc local; release 0.4.5 đạt 257 test/93 file.
  Đã bổ sung ảnh QR thật vào package và xem screenshot; chưa kiểm chứng quét Zalo thủ công.
- 0.4.4: tự nhận dạng link RedNote discovery/explore, giữ query/token/fragment và URL gốc;
  không đổi host giả mạo/userinfo/cổng lạ, không nạp cookie Douyin. Chọn đúng luồng portrait theo cạnh ngắn
  khi giới hạn chất lượng, best giữ bản gốc; file partial khác biểu diễn được tải lại tránh trộn byte.
  Đã tải link chia sẻ đầy đủ ID 6b065cbc000000002a024fb4, bản 720×1280/283,47 giây/231,7 MB và bản gốc
  1440×2560/649,2 MB; PyAV giải mã hình/tiếng. 246 Python + 25 JavaScript đạt, 35 module khớp source;
  smoke/model/giọng offline/startup gate đạt. Đã cập nhật EXE chính/alias, giữ cấu hình/dữ liệu.
  Xem `26-rednote-share.md`.
- Kiểm chứng mốc 0.4.3: tải được RedNote/Xiaohongshu video `6a1ace270000000035033e2c` qua hostname
  `www.xiaohongshu.com`, 1080×1920/40,84 giây/44,8 MB; PyAV giải mã cả hình/tiếng, không dùng cookie.
  Link `ww.rednote.com` lỗi DNS, `www.rednote.com` chuyển login; hiện dùng link Xiaohongshu tương ứng.
  Không đổi mã sản phẩm/build ở mốc này; alias tự chuẩn hóa được bổ sung tại 0.4.4. Xem `13-validation.md`.
- 0.4.3: bảng Tác vụ mặc định mới nhất trước theo thời gian tạo; hiển thị ngày giờ,
  giữ ngày tạo khi restore, không đổi ưu tiên chạy. Có chế độ Ưu tiên xử lý để kéo thả;
  đổi ngôn ngữ giữ lựa chọn/mode, ngày cũ lỗi không làm hỏng danh sách.
  228 Python + 25 JavaScript đạt; 35 module khớp source, kiểm tra UI VI/EN/newest/priority,
  smoke/model/giọng offline và startup gate đạt. Đã cập nhật EXE chính/alias, giữ cấu hình/dữ liệu.
- 0.4.2: %/đồng hồ/ETA từng bước ở sidebar, thanh tiến độ và Tác vụ, riêng theo video.
  Không cộng chờ tài nguyên/tạm dừng; FFmpeg dùng out_time_us, pha giọng/ảnh/mix gộp không giảm %;
  100% sau hoàn tất, lỗi/hủy giữ số đo; thiếu dữ liệu giữ % và báo đang ước tính.
  Lưu thời gian nguồn/preflight/xuất, đọc job cũ; xuất lại khởi động đồng hồ mới.
  225 Python + 25 JavaScript đạt; kiểm tra UI VI/EN và 960×700. Đã build/kiểm tra/cập nhật EXE chính
  và alias; 35 module khớp source, smoke/model/giọng offline/startup gate đạt, giữ cấu hình/dữ liệu.
  Xem [25-step-progress.md](25-step-progress.md).
- 0.4.1: nhận link Douyin Jingxuan/modal_id; menu chọn/bỏ cookie Netscape local,
  chỉ dùng cho Douyin trong phiên app, đọc worker, không ghi file/config/job hoặc đọc trình duyệt.
  Lỗi cookie có hướng dẫn VI/EN. Probe thật video 7694206162778017058 không cookie bị Douyin yêu cầu
  cookie mới; chưa có MP4 thật để nghiệm thu. Xem [24-douyin-download.md](24-douyin-download.md).
  215 test Python + 25 JavaScript đạt. Đã build/kiểm tra/cập nhật EXE chính và alias;
  32 module đóng gói khớp source, smoke/model/giọng local/startup gate đạt, giữ cấu hình/dữ liệu cũ.
- 0.4.0: tùy chỉnh rộng/cao tối thiểu nền phụ đề theo %, màu/độ đậm nền, màu/cỡ chữ và xem bố cục
  với frame local giải mã trong worker. Có nút ở tùy chọn và editor; lưu manifest/draft, tương thích job cũ.
  Gắn vào ASS/MP4 cho burn/overlay; track mềm giữ hành vi cũ. Player dùng bản xuất để thấy tùy chỉnh.
- 0.4.0: nhạc nền local có chọn/nghe thử, âm lượng và lặp; trộn cùng tiếng gốc/narration.
  Nhạc dài cắt theo video; nhạc ngắn không lặp được bù im lặng; giữ thời lượng và track mềm.
  Kiểm tra file trước download/AI, lưu lựa chọn trong job/draft, giữ file nguồn và revision trước khi lỗi.
  Đã build/kiểm tra/cập nhật EXE; xem [23-caption-and-music.md](23-caption-and-music.md).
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

- 0.4.0: **209 test Python + 25 test Apps Script đạt**, lint/format và pip check đạt.
  Thêm 15 ca cho pixels nền/chữ, alpha/kích thước/cue, âm thanh ba nguồn, loop/trim/pad đúng thời lượng,
  track mềm, manifest/draft, rollback/preflight, UI VI/EN, giải mã frame worker và nghe nhạc offline.
  Smoke EXE đạt hai màn hình mới, bản quyền bắt buộc, nền/hàng đợi/catalog, decoder/Whisper cache,
  giọng Windows/FFmpeg/Deno. Mở bình thường bằng profile QA mới hiện Bản quyền trước MainWindow.
  EXE chính và alias 0.4.0 đã cập nhật; 31 module PYZ khớp source, MSVC giữ 14.51.36247.0,
  cấu hình/Key/dữ liệu cũ không bị ghi đè. Báo cáo `logs/packaged-smoke-0.4.0.json`, `dist/VideoAIStudio/BUILD_INFO.json`.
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

Chưa có Piper, voice cloning/lip-sync, live translation, timeline đồ họa, online translation fallback,
tự đăng nhập/trích cookie trình duyệt hoặc playlist. Cookie Douyin hiện chọn từ file local; chưa nghiệm thu MP4 thật.
Chưa đánh giá WER/độ chính xác trên tập giọng tự nhiên,
chưa kiểm tra máy Windows sạch khác hay mọi website/codec. Chất lượng tải phụ thuộc định dạng nguồn cung cấp.
Resume theo stage và nhóm dịch đã hoàn thành; nhóm đang xử lý chưa hoàn thành có thể cần dịch lại.
Hủy tải Whisper là cooperative, có thể phải chờ kết nối hoặc khối dữ liệu hiện tại kết thúc.

Đây là các phần mở rộng/kiểm chứng tiếp theo, không phải chức năng đang giả lập trong UI.
