# Bản ghi kiểm chứng — 2026-11-30

## Tạo video ba bước và kiểm tra trước đẩy Git — 2026-12-16

- Chốt toàn bộ mã kết hợp trước commit:
  `.venv/Scripts/python.exe -m pytest code/tests ungdungquanlykey/tests -q --junitxml=logs/prepush-regression.xml`:
  **1241 passed**, 465,06 giây, exit 0; không có test bỏ qua.
  Ruff check + format check **265 file** đạt; staged diff check đạt.
  Các file thực thi/kiểm thử không đổi giữa snapshot trước chạy và phần đưa vào commit.

- Màn tạo chia Mẫu và nhân vật → Nội dung → Xem và chỉnh; một nút chính thay đổi theo bước,
  menu Dự án, công cụ/cài đặt/thủ công/bài đăng thu gọn. Native mỗi bước thường có tối đa 5 nút bấm.
  Ảnh và hoạt hình tạo liền đến preview, sửa lời yêu cầu cập nhật, người dùng bấm duyệt rõ ràng mới hoàn thành.
- `test_simple_creation_ui.py test_flow.py`: **25 passed**, 34,30 giây,
  `logs/creation-simple-integrated.xml`. Nhóm kiểm thêm việc mở lại giữ đúng giọng của tập và hồ sơ kênh.
  Baseline màn tạo/hoạt hình/ảnh/series/template/LumReels: **100 passed**, 24,60 giây,
  `logs/creation-simple-baseline.xml`, trước ca mới về giọng khi mở lại.
- Nhóm nút chính chạy CreationService/FFmpeg/WAV/video thật với AI/ảnh/giọng provider fixture:
  nội dung → 2 cảnh/2 giây/60 frame → sửa lời → preview revision mới → bấm duyệt → History.
  Không coi ca này là đo chất lượng model ảnh hay giọng thật.
- Lỗi giữa chừng giữ scene ID/lời và tiếp tục tài sản/render, không viết lại kịch bản;
  đóng hủy/chờ worker, đổi VI/EN giữ widget/nội dung, chọn series bằng Continue hoặc bấm tab đều gắn đúng snapshot.
  Thao tác thủ công cũ còn trong phần thu gọn, test mở phần đó trước khi kiểm nút.
- Native Windows: `logs/creation-simple-native.py`, `logs/creation-simple-native/result.json`:
  Setup/Content/Review ở 980×760 và 800×600, VI/EN, khôi phục video 3D thật 10 giây đã dựng trước,
  sửa lời làm nút chuyển Cập nhật đúng; không render/đăng mới trong lượt native này.
  Đã xem `setup-vi.png`, `content-800.png`, `review-800.png` trong cùng thư mục.
- Lần native đầu phát hiện mở lại đã thay `profile.audio` bằng audio của tập, làm identity không khớp preview.
  Đã sửa giữ cấu hình khi đọc form; chỉ cập nhật giọng của hồ sơ khi người dùng đổi/lưu giọng rõ ràng.
  Ca hồi quy riêng và mở lại preview 3D thật sau sửa đạt.
- Kiểm file trước commit: không có config cá nhân/runtime/model/video hoặc file trên 10 MiB trong phần chuẩn bị Git;
  không thấy token thật theo các mẫu kiểm tra. Token giả trong test Telegram là fixture đã có, được đối chiếu rõ ràng.
  Audit ở `logs/prepush-audit.json`; không đưa log hay dữ liệu kiểm thử riêng lên repo.
- Hướng dẫn `70-creation-simple-ui.md`; bổ sung luồng nối chức năng tại `69-linked-functions.md`.
  Không build product trong đợt này. Mã nguồn được đẩy theo yêu cầu người dùng, không kèm dữ liệu runtime.

## Hồ sơ bộ phim và từng tập — 2026-12-16

- Thêm hồ sơ local nhiều bộ phim và ba vai nhân vật, mẫu đúng Vịt Báo–Heo Lươn–Chó Khịa,
  mặc định 3D/9:16/60 giây. Mỗi tập có ID, số tập, tên, nháp và snapshot hồ sơ riêng;
  sửa thư viện không đổi tập cũ, áp dụng vào tập cũ là thao tác rõ ràng và hủy duyệt cũ.
- `.venv/Scripts/python.exe -m pytest code/tests ungdungquanlykey/tests -q --junitxml=logs/series-regression.xml`:
  **1216 passed**, 240,60 giây, exit 0; không có test bỏ qua.
- Nhóm mới `test_series.py`: **16 passed**, 2,88 giây, `logs/series-focused.xml`;
  baseline `test_actor_animation.py test_creation.py test_animated_templates.py test_automatic_creation.py`:
  **71 passed**, 35,24 giây, `logs/series-baseline.xml`.
  Ruff check + format check **260 file** đạt; `git diff --check` đạt.
- Kiểm profile roundtrip/giới hạn/tên khác nhau/path ID, lưu và giữ counter khi chỉnh hồ sơ,
  cấp số từ nhiều thread trong cùng app, import tập số 8 tạo tập tiếp từ số 9;
  tập 1/tập 2 không mất nội dung hoặc snapshot, áp dụng profile mới hủy duyệt đúng một tập,
  dự án cũ/hash duyệt vẫn tương thích, AI nhận đúng hồ sơ và số tập (provider fixture).
- Parse kịch bản 60 giây với tên riêng: bỏ nhãn tên khỏi lời đọc, giữ câu cửa miệng/cười,
  tên tùy chỉnh trong diễn biến ánh xạ đúng actor, không gọi AI khi script đủ mốc.
  Test HTML escape/tên 2D/cache, UI editor sửa tên/đổi VI–EN tại chỗ/lưu/lỗi vẫn giữ input,
  main UI tạo hai tập và khôi phục tập 1 đạt.
- Native Windows: `logs/series-native.py`, `logs/series-native.log`,
  ảnh `logs/series-native/{series-overview-vi,character-duck-vi,character-duck-en,episode-one-vi,episode-two-800,episode-two-en}.png`:
  profile mặc định, tạo hai tập qua UI thật, kiểm snapshot/tập 1, 760×690 và 800×600, VI/EN đạt.
  Đã xem ảnh hồ sơ và màn tạo tập ở kích thước nhỏ; dùng QA root riêng, không sửa hồ sơ/draft người dùng.
- Binary/plan thật: `logs/series-real.py`, `logs/series-real.log`, `logs/series-real/result.json`.
  Policy offline; preflight Blender thật, đọc script tên riêng **2 cảnh × 30 giây** không gọi model,
  lưu plan/hồ sơ/thoại đúng vào `logs/series-real/episode-plan.json`.
  LumReels thật dựng **1 giây/30 frame** ở lớp học với nhãn **Vịt Báo–Heo Lươn–Chó Khịa**;
  đã xem `logs/series-real/named-actors-frame.png`. Audio đoạn kiểm nhãn là silence có chủ ý,
  không coi là thử giọng diễn xuất hoặc đã dựng trọn tập 3D 60 giây.
- Hướng dẫn `68-series-and-character-profiles.md`. Giọng hiện vẫn dùng chung theo cài đặt tập;
  mô tả giọng/ngoại hình hướng dẫn viết kịch bản, chưa sinh mesh/trang phục/màu/voice mới,
  chưa phân vai giọng/lip-sync hoặc nghiệm thu chất lượng phim qua nhiều tập. Chưa build/push.

## Thư viện nhân vật 2D/3D chung — 2026-12-16

- Thư viện chung 30 mẫu: 24 bố cục ảnh + 3 bối cảnh 2D + 3 bối cảnh 3D. Chọn mẫu chuyển đúng chế độ,
  khung dọc và bộ dựng; không ẩn thư viện trong chế độ hoạt hình. AI nhận đúng bối cảnh mẫu.
  Các mẫu dùng chung cast/động tác dựng sẵn; không phải model sinh nhân vật/chuyển động bất kỳ.
- `.venv/Scripts/python.exe -m pytest code/tests ungdungquanlykey/tests -q --junitxml=logs/animated-templates-regression.xml`:
  **1194 passed**, 267,42 giây, exit 0; không có test bỏ qua. Lượt này trước chốt prompt bối cảnh và sáu test thêm.
- Chốt sau prompt bối cảnh đúng mẫu và sáu ca tương ứng:
  `.venv/Scripts/python.exe -m pytest code/tests/test_animated_templates.py code/tests/test_actor_animation.py code/tests/test_template_library.py code/tests/test_automatic_creation.py code/tests/test_creation.py -q --junitxml=logs/animated-templates-delivery.xml`:
  **85 passed**, 50,07 giây, exit 0. Ruff check/format 256 file đạt sau thay đổi này.
- Sau sửa timestamp ghép AAC: `test_animated_templates.py test_image_video.py test_actor_animation.py`,
  **60 passed**, 24,11 giây, `logs/animated-timeline-focused.xml`.
  Test kiểm cả đầu PTS video bằng 0 và số frame sau gắn phụ đề; speech/render3D trong test routing là fixture,
  bằng chứng binary/model thật tách bên dưới.
- Bộ kiểm mới gồm: dữ liệu 3D/roundtrip/động tác/trạng thái đĩa qua cảnh, scene cache khác bối cảnh,
  ZIP Unicode/chặn traversal/link/hủy, offline không tải, không chuyển secret qua môi trường,
  cài lỗi giữ runtime cũ, SHA binary/marker; routing 3D giữ preview khi duyệt, không gọi bộ dựng 2D.
  Gallery lọc nhóm/chọn mẫu/đổi mode/giữ lời/VI–EN/giữ kích thước khi tạo mới; GIF chạy/dừng được.
- **Bộ dựng thật**: tải gói Blender 4.5.3 Windows x64 từ nguồn chính thức, SHA đã đối chiếu;
  `logs/download-blender-package.log`, `logs/install-blender-runtime.log`: tải/giải nén/smoke/activate đạt.
  Runtime riêng, không đổi lock hoặc Python/Whisper/PyAV. Worker bpy kèm nguồn + GPL-3.0-or-later notice.
- Sáu PNG/GIF đều dựng thật bằng hai renderer tương ứng, không dùng mock/model ảnh để giả chuyển động:
  `logs/generate-animated-template-previews.log`, `logs/animated-template-preview-provenance.json`.
  Các GIF có ít nhất 20 frame khác nhau, 320×568; ảnh/clip minh họa do dự án tạo, không chứa video khách.
- **Pipeline sản phẩm thật**: `logs/animated-3d-product-real.py`,
  `logs/animated-3d-product-real-result.json`, `logs/animated-templates-real-review.json`:
  Blender EEVEE + VieNeu offline + ghép/phụ đề qua CreationService;
  **2 cảnh × 5 giây, 480×854, 30 fps, 10,00 giây/300 frame**, có tiếng (RMS ~0,0836),
  ảnh nhân vật/đạo cụ thay đổi; kiểm trạng thái duyệt dùng lại preview đạt.
  Lần đầu mất ~296 giây trên Intel Iris Xe/i7-1185G7 khi có tác vụ kiểm tra khác;
  lượt sửa AAC chỉ tái ghép từ WAV/cảnh có sẵn mất ~8,95 giây, không phải tốc độ dựng mới.
  Lần đầu phát hiện video ghép lệch 42,6 ms do AAC priming, gắn CFR sinh frame 301;
  đã sửa `join_stills` giữ timestamp đầu vào, timeline version làm mới ghép và giữ scene cache/revision cũ.
- Bản thuận tiện xem: `output/mau-hoat-hinh-2d-3d-20261216/nhan-vat-3d-10s.mp4`,
  `6-mau-nhan-vat.png`, `canh-3d-chi-tay.png`, `canh-3d-phun-lua.png` trong cùng thư mục.
  Đã xem khung 3D có lửa/đạo cụ/phụ đề và ảnh gallery native.
- Kịch bản thô 3D có thời gian: `logs/3d-raw-script-qa.py`, `logs/3d-raw-script-qa/result.json`:
  preflight runtime thật, 2 cảnh × 10 giây, parse/direction offline, cấm gọi model trong ca này, đạt.
  Không coi ca parse này là đã dựng thêm video 20 giây.
- Native Qt: `logs/animated-templates-native.py`, `logs/animated-templates-native.log`:
  gallery 1000×760, nhóm 3D tại 800×600, VI/EN, QMovie đang chạy, CreationDialog 3D đổi chữ tại chỗ đạt.
  Ảnh trong `logs/animated-templates-native/`. QA dùng draft riêng; con trỏ active cũ đã được khôi phục,
  dự án/video kiểm thử được giữ trong gần đây, không xóa config/output/draft cũ.
- Ruff check + format check **256 file** đạt. Hướng dẫn `67-animated-template-library.md`.
  Chưa build product/push; chưa kiểm máy khách, video 3D 30 giây/sáu cảnh, giọng theo vai/lip-sync,
  tạo nhân vật tùy ý hoặc các model Wan/FramePack/ToonCrafter/Hunyuan3D/UniRig/Rhubarb/RIFE.

## Thư viện 24 mẫu / 7 nhóm — 2026-12-16

- Danh mục giữ 5 ID cũ và thêm 19 mẫu với bố cục riêng, 7 nhóm có tìm không dấu/lọc/đếm.
  Thumbnail dùng đúng renderer, tạo ở worker có cache, hủy/chờ đóng; đổi ngôn ngữ cập nhật tại chỗ.
  Cache ảnh cảnh/renderer gắn phiên bản bố cục và định nghĩa mẫu để không dùng nhầm ảnh cũ.
- `.venv/Scripts/python.exe -m pytest code/tests ungdungquanlykey/tests -q -o faulthandler_timeout=60 --junitxml=logs/template-library-regression.xml`:
  **1172 passed**, 266,44 giây, exit 0. Không có test bị bỏ qua trong lượt này.
- Sau chốt vùng chữ dành cho phụ đề ở khung ngang và thêm kiểm tra liên quan:
  `.venv/Scripts/python.exe -m pytest code/tests/test_template_library.py code/tests/test_automatic_creation.py code/tests/test_creation.py code/tests/test_actor_animation.py code/tests/test_lumreels.py -q -o faulthandler_timeout=60 --junitxml=logs/template-library-focused.xml`:
  **73 passed**, 48,99 giây, exit 0. Ruff check + format check **252 file** đạt; `git diff --check` đạt.
- `test_template_library.py`: render ảnh thật đủ 24 mẫu × 3 tỉ lệ, có logo/tên kênh,
  kích thước đúng và không trùng ảnh bố cục; vùng mô tả nằm trên band phụ đề tính từ engine thật.
  5 kiểu camera zoom/pan/chuyển dọc/phóng theo nhịp/đứng yên đều chạy FFmpeg thành MP4 có audio,
  15 frame/0,5 giây. Pipeline CreationService với mẫu mới giữ revision và ảnh bìa/preview/SRT thật.
  Speech trong bộ test là fixture; không coi là phép đo chất lượng AI ảnh/giọng.
- UI kiểm tìm `my pham`, nhóm rỗng, giữ mẫu khi đổi VI/EN, đổi ngôn ngữ nhanh khi worker đang chạy,
  dùng lại cache không render lại, đóng khi còn worker và chặn áp dụng mẫu đã bị lọc ẩn.
  Đã cập nhật fixture gallery cũ vốn cố định 5 mẫu và đồng bộ việc chờ thumbnail hoàn tất.
- Native UI: `logs/template-library-native.py`, `logs/template-library-ui-result.json`,
  `logs/template-library-{vi,sales,search,en,small}.png`, kích thước 1000×760 và 800×600.
  Đã xem contact sheet `logs/template-library-24-previews.png`: 24 bố cục có khung/ảnh/chữ/trang trí riêng.
  Dùng chung ảnh mẫu để so bố cục; ảnh này không phải kết quả AI theo sản phẩm của người dùng.
  Bản xem thuận tiện: `output/thu-vien-24-mau-20261216/24-mau-video.png`.
- Không đổi dependency/lock, không cần tải model để mở thư viện, chưa build product/push.
  Các mẫu này thuộc video từ ảnh; hoạt hình nhân vật 2D vẫn theo `64-actor-animation-2d.md`.
  Hướng dẫn thư viện: `65-template-library.md`.

## Hoạt hình nhân vật 2D trong ứng dụng — 2026-12-15

- Đã nối chế độ `animation2d` vào CreationDialog/CreationService, không chỉ prototype ngoài UI.
  Kịch bản có mốc đọc trực tiếp để giữ lời và thời lượng; ý tưởng tự do dùng schema hành động theo actor.
  Thư viện Việt/Anh đối chiếu động tác rõ trong mô tả; người dùng sửa tay từng nhân vật.
- `.venv/Scripts/python.exe -m pytest code/tests ungdungquanlykey/tests -q -o faulthandler_timeout=60 --junitxml=logs/animation-complete-regression.xml`:
  **1159 passed**, 312,80 giây, exit 0. Lượt này trước tối ưu đọc trực tiếp kịch bản có mốc.
  Sau tối ưu và sửa UI, nhóm chốt
  `test_actor_animation.py test_creation.py test_automatic_creation.py test_lumreels.py`:
  **59 passed**, `logs/animation-delivery-focused.xml` (gồm cấu trúc AI mỗi actor một trường).
  Ruff check + format check 250 file đạt; không đổi lock Python/model Whisper/PyAV.
- Nhóm mới kiểm tra dữ liệu actor/động tác, JSON/SVG chống chèn mã, trạng thái thức ăn qua cắt cảnh,
  hủy/tiếp tục chọn động tác, một request kịch bản+động tác, đọc kịch bản không gọi model,
  worker auto dựng nhưng không tự duyệt, giữ preview khi duyệt, hai cảnh cùng ảnh/giọng không dùng nhầm cache,
  chế độ ảnh cũ, VI/EN đổi tại chỗ và nút chỉnh động tác sáng ngay khi chọn dòng.
- Bộ dựng thật: `logs/install-animation-runtime.py`, `logs/install-animation-runtime-retry.log`.
  Lần đầu Windows giữ tệp sau smoke render gây WinError 5 khi đổi tên; đã thêm chờ/thử lại có hủy,
  giữ bản cũ nếu kích hoạt thất bại. Lượt lại cài và dựng thử thành công ở runtime riêng của workspace.
- Bài thật qua **CreationService**: `logs/animation-product-real.py`,
  `logs/animation-product-real-accepted.log`, `logs/animation-product-real-result.json`:
  policy offline; bắt đầu từ kịch bản thô, **6 cảnh × 5 giây**, **6/6 lời giữ nguyên**;
  giọng Adam bựa dùng WAV thật đã tạo trước đó; MP4 **30,000 giây, 900 frame**, có audio/phụ đề.
  Tổng lượt 189,657 giây khi đang chạy hồi quy, không phải benchmark hoặc tốc độ tạo WAV mới.
  Preview vẫn chưa duyệt; kiểm trạng thái duyệt không cần dựng lại đạt.
- Ý tưởng tự do: `logs/animation-freeform-real.py`, `logs/animation-freeform-real.json`:
  Qwen 3.5 4B thật, **một request**, hai cảnh có động tác, không yêu cầu ảnh/mô tả ảnh,
  tổng 41,219 giây; mới kiểm phần lên cảnh/động tác, không coi là benchmark hay nghiệm thu mọi kịch bản.
  Lượt đầu model trả trùng actor khiến validation chặn; đã đổi schema sang object một trường/actor,
  lượt thật sau đổi đạt. Tiêu đề model vẫn có thể sai ngôn ngữ; cần duyệt/sửa nội dung model sinh.
- `logs/review-actor-product.py`, `logs/animation-accepted-review.json`: pixel của Vịt đổi vị trí khi
  ngã/chạy; vùng lửa 0→787 pixel; vùng xúc xích 240→0 sau khi ăn. Đã xem contact sheet 6 cảnh.
  Bản xem: `output/hoat-hinh-2d-xuc-xich-moi-20261215-234709/hoat-hinh-2d-30s.mp4`,
  kèm project JSON/SRT/TXT/contact sheet/ghi chú. Bản này không phải pipeline ảnh lỗi trước đó.
- Native UI: `logs/actor-ui-review.py`, `logs/actor-{creation-vi,scenes-vi,actions-vi,scenes-en,scenes-small}.png`.
  Đã xem 1040×820 và 800×600: ở cửa sổ nhỏ cuộn ngang bảng thay vì ép cột lời thoại quá hẹp,
  cuộn dọc các công cụ; nút diễn xuất bật đúng, ảnh cast riêng và ngôn ngữ đổi tại chỗ.
- Giới hạn: ba actor và sân vườn cố định; một giọng cho toàn bộ thoại, chưa lip sync/3D/sinh video tự do.
  AI trước khi đối chiếu đã từng chọn idle sai; không coi output JSON đúng schema là đúng diễn xuất.
  Chưa build product/push Git. Hướng dẫn `64-actor-animation-2d.md`.

## Tạo ảnh local, mẫu bố cục và bài thử xúc xích — 2026-12-15

- 8 ca mới tại `code/tests/test_automatic_creation.py`: tự tạo ảnh không ảnh đầu vào,
  cache/tạo lại một cảnh, giữ ảnh sản phẩm thật, hủy/tiếp tục, AI giữ thời lượng và truyền cast,
  chặn ID sai, 5 bố cục khác nhau, video thật đúng frame/audio, gallery/metadata/đổi ngôn ngữ.
  Model trong ca tự động là fixture; không tính là kiểm chứng chất lượng ảnh.
- Nhóm liên quan `test_automatic_creation.py test_creation.py test_image_video.py test_lumreels.py test_workflow_ui.py`:
  **68 passed**, 28,54 giây ở lượt chốt UI. Ruff check/format 245 file đạt.
- Thêm duration tùy chọn vào ImageScene; giá trị mặc định bị loại khỏi fingerprint cũ.
  Fixture mô phỏng định dạng cũ được sửa để loại trường mới này; riêng `test_comment_layout.py`
  **18 passed**, 4,39 giây. Một lượt toàn bộ trước khi sửa fixture: 1138 passed/1 fixture failed;
  lượt toàn bộ sau sửa đạt **1139 passed**, 226,28 giây (`logs/automatic-images-final-regression.xml`).
- Thật/offline: `logs/local-image-real.py`, `logs/local-image-real-result.json`:
  model 2.133.804.992 byte, SHA ghim đúng, tạo ảnh 384×512 trên CPU khi policy offline,
  87,703 giây tính cả kiểm/nạp model trong lượt đó. Không phải benchmark cho mọi máy.
- Vulkan: `logs/local-image-vulkan-real.py`, `logs/local-image-vulkan-result.json`:
  Intel Iris Xe được CLI nhận diện, dựng ảnh offline thành công; tổng 54,5 giây gồm setup/kiểm.
  Không suy ra các GPU/driver khác đều được hỗ trợ. Không thay dependency Python/Whisper/PyAV.
- `logs/automatic-creation-real.py`: Qwen 3.5 4B → hai cảnh/ảnh → VieNeu Adam bựa → FFmpeg,
  không có ảnh đầu vào, MP4 11,80931 giây, duyệt cuối và bộ nội dung đăng thành công.
  Tổng 349,25 giây khi còn kiểm tra khác; chỉ chứng minh service, không đo chất lượng tổng quát.
- Bài user **Vụ trộm xúc xích thế kỷ**:
  `logs/sausage-parse-real-result.json` chứng minh Qwen trả 6 cảnh, 6 duration=5,
  6/6 đoạn lời thoại giữ nguyên. `logs/sausage-story-result.json` và `logs/sausage-review-path.json`
  ghi pipeline ảnh/giọng/phụ đề, 0 ảnh cung cấp, MP4 **30,042643 giây**,
  timeline 0–5/5–10/10–15/15–20/20–25/25–30. VieNeu dùng một giọng Adam bựa.
- Đã xem contact sheet 6 ảnh và khung hình MP4: **không đạt yêu cầu nhân vật**.
  Model trộn loài/màu/hình dáng; cảnh chỉ có chuyển động máy quay, chưa diễn hoạt động tác.
  Đã ghi `quality_pass=false`, không coi pipeline xuất được file là nghiệm thu hoạt hình.
  Bản xem `output/test-vu-trom-xuc-xich-20261215-192849/`, có `DANH-GIA.txt`.
- Native UI gallery/6 cảnh/thiết lập và 800×600 Việt–Anh:
  `logs/automatic-creation-native.py`, `logs/automatic-ui-result.json`,
  `logs/automatic-{gallery-vi,scenes-vi,scenes-en,scenes-small,setup-en}.png`.
  UI dùng dữ liệu thật đã tạo, không tự gọi model/mạng khi mở màn hình.
- Theo chỉnh lại của user, bản **hoạt hình 2D có actor rig và chuyển động** ban đầu:
  `logs/animal-animation-test.py` dùng Qwen chọn JSON động tác trong thư viện giới hạn theo actor,
  LumReels dựng SVG rig có hành động. Sau đó đã tích hợp vào UI/service và kiểm theo mục mới phía trên;
  vẫn chưa có 3D hoặc model video tự do đã đo.

## LumReels chuyển động và video dài → Shorts — nguồn local 2026-12-15

- Lượt toàn bộ chốt:
  `.venv/Scripts/python.exe -m pytest code/tests UngdungQuanLyKey/tests -q -o faulthandler_timeout=60 --junitxml=logs/motion-shorts-final-regression.xml`:
  **1131 passed**, 178,61 giây, exit 0; không bỏ qua ca playback từng bị kẹt.
- Nhóm chốt `.venv/Scripts/python.exe -m pytest code/tests/test_shorts.py code/tests/test_lumreels.py code/tests/test_creation.py code/tests/test_discovery_simple.py -q --junitxml=logs/motion-shorts-focused.xml`:
  **49 passed**, 17,05 giây. Gồm 8 ca Shorts và 12 ca LumReels (có parametrization),
  các ca tạo video/discovery cũ.
- Sau chốt dùng chung Whisper để tránh nạp hai model, chạy nhóm liên quan
  `.venv/Scripts/python.exe -m pytest code/tests/test_shorts.py code/tests/test_creation.py code/tests/test_lumreels.py code/tests/test_image_video.py code/tests/test_workflow_ui.py -q --junitxml=logs/motion-shorts-focused.xml`:
  **68 passed**, 32,72 giây, exit 0. Kiểm cửa sổ Shorts giữ đúng instance transcriber của pipeline.
  Sau bổ sung hợp đồng `SceneRenderer` và thông báo lỗi tải đúng bộ chuyển động,
  nhóm `test_lumreels.py test_image_video.py`: **32 passed**, 9,80 giây, exit 0.
- Một lượt hồi quy bị kẹt ở `VideoEditorDialog.done → QMediaPlayer.stop` của ca editor cũ
  `test_editor_split_text_position_undo_language_and_cancel`; đã xác định stack bằng py-spy
  cài riêng trong `logs/qa-pyspy` (không thêm dependency vào môi trường ứng dụng).
  Dừng đúng PID pytest do tác vụ tạo; ca này chạy riêng **1 passed**, 1,96 giây.
  Đây là hiện tượng không ổn định của lượt kiểm playback native, chưa coi là đã sửa lỗi Qt.
  Lượt chốt chạy lại tuần tự với `-o faulthandler_timeout=60`; không đổi hoặc bỏ qua ca kiểm này.
- Ruff check và format toàn `code`: **239 file**, đạt; `git diff --check` đạt.
  Không thay dependency lock hay PyAV/Whisper/Python SDK.
- Test media tự tạo dùng FFmpeg thật: cắt đúng mốc, khung 480×854, audio, cue/SRT rebasing,
  gắn chữ, bản soạn/tag, giữ revision, hủy sau clip đầu và tiếp tục không render lại clip đó,
  chặn nguồn bị đổi. Cắt tay không cue vẫn đọc lại được manifest; preview không vào History.
- Test AI fixture kiểm schema enum đúng cue ID, phản hồi sai bị chặn, dedup và cache từng phần.
  Test UI sửa mốc sai khóa xuất, sửa lại mở, checkbox giữ qua lưu/đổi VI/EN;
  main mở một dialog và chờ worker khi đóng. Test installer: ZIP traversal/Windows path/link,
  offline không tải/chạy lệnh, marker thiếu/hash binary sai, không chuyển key/token qua env,
  hủy/timeout tiến trình thật và mặc định ảnh tĩnh không gọi runtime.
- Bộ cài sản phẩm thật: `logs/motion-production-qa.py`, `logs/motion-production-result.json`.
  Tải 3 archive SHA đã ghim, npm ci, setup, dựng cảnh thử rồi ghi installed.json thành công
  trong root QA riêng; tổng 185,53 giây của máy phát triển/lượt tải đó, không phải benchmark cho khách.
  Render trượt ngang 2 giây: **60 frame**, chênh lệch pixel trung bình frame đầu/cuối **9,8018**,
  H.264/audio/kích thước/thời lượng hợp lệ. File và ảnh đầu/cuối ở `logs/motion-product-qa/`.
- Model/binary thật: `logs/motion-shorts-real.py` đã chạy VieNeu
  `vieneu-3.8.7-adam-bua` CPU + hai cảnh LumReels + ghép/gắn phụ đề/duyệt thành phẩm,
  MP4 **8,342643 giây**. Video có trong manifest QA
  `logs/motion-product-qa/output/creative-8c06c8dac2ef4f288d67dde870c8b6c4/job.json`.
  Dùng lại được 4 cue từ video hoàn thành; Whisper base thật nhận dạng ra 2 cue.
  Lần đầu Qwen trả ID 0 không tồn tại và bị chặn; sau sửa schema enum,
  `logs/shorts-real-retry.py` với **qwen3.5:4b** trả ID đúng, xuất đoạn **0–8,24 giây** thành công,
  lưu MP4/post/tags; kết quả `logs/shorts-real-result.json`, 26,344 giây trong lượt đó.
  Đây là chuỗi kiểm service qua các lượt, không phải E2E UI hay đo chất lượng nội dung tổng quát.
- Native Windows VI/EN, profile motion và Shorts 1060×800/800×600 đã xem:
  `logs/motion-shorts-native.py`, `logs/motion-shorts-native.json`,
  `logs/motion-ui-{vi,en}.png`, `logs/shorts-ui-{vi,en,small}.png`.
  UI dùng fixture/0 request mạng; media thật được xem tại
  `logs/motion-real-frame.png`, `logs/shorts-real-frame.png`.
- Chưa đo video dài hàng chục phút/4 giờ, máy khách/GPU khác, chất lượng chọn highlight,
  chưa đóng gói EXE/ZIP hoặc tự đăng từ các luồng mới. Giữ giới hạn trong wiki 61/62.

## Tạo video từ ý tưởng/ảnh sản phẩm — nguồn local 2026-12-15

- `.venv/Scripts/python.exe -m pytest code/tests UngdungQuanLyKey/tests -q --junitxml=logs/creation-final-regression.xml`:
  **1111 passed**, 184,25 giây, exit 0. Sau chốt nhỏ options editor/nhãn hồ sơ/cache version:
  `.venv/Scripts/python.exe -m pytest code/tests/test_creation.py code/tests/test_discovery_simple.py code/tests/test_image_video.py code/tests/test_content_research.py -q`:
  **93 passed**, 13,69 giây ở lượt chốt nhãn ngôn ngữ/hiển thị ảnh. Không cộng các lần chạy lặp thành số ca mới.
- Ruff check và format toàn `code`: **232 file**, đạt. Không đổi requirements lock/PyAV/Whisper.
- 17 ca riêng: source/dữ liệu sai, approval/hash, phản hồi AI, ảnh/lời theo cảnh, MP4 thực,
  preview chưa vào History, bản hoàn thành đọc lại được, bộ caption/post, cache chỉ chạy lại cảnh cần thiết,
  hủy/tiếp tục, lỗi nhạc giữ hình/phụ đề, metadata mới không ghi đè revision đã duyệt,
  nguồn Khám phá mở đúng dự án, UI đổi tại chỗ, main đóng chờ worker, profile giữ giọng/ngôn ngữ.
  Phần giọng/AI trong các test tự động là fixture, không coi là đo chất lượng model.
- Service thật: `logs/creation-real.py`, `logs/creation-real-result.json`.
  Qwen `qwen3.5:4b` local tạo hai cảnh, VieNeu `vieneu-3.8.7-adam-bua` CPU tạo tiếng;
  FFmpeg xuất video 8,80931 giây, SRT/TXT/bài soạn/ảnh bìa và duyệt cuối thành công.
  Tổng 139,53 giây trong lượt đầu có tải model vào RAM/chạy kiểm tra khác song song;
  đây là số của một mẫu, không phải benchmark tốc độ cho khách. Không gọi media API trả phí.
- Đã chạy lại mẫu thực với cache/nguồn chốt trước tinh chỉnh options cuối: 7,12 giây,
  không gọi lại AI hay tạo lại tiếng, video mới theo revision. Không dùng để so sánh hiệu năng model.
- Native Windows `logs/creation-native.py`, `logs/creation-ui-native.json` và ảnh
  `logs/creation-ui-{content-vi,profile,scenes-vi,scenes-en,small}.png` đã xem;
  dữ liệu UI fixture, 0 request mạng, 800×600 giữ footer. Khung hình video thật đã xem ở
  `logs/creation-real-frame.png`, có dấu Việt và chữ phụ đề.
- Chưa kiểm toàn luồng thao tác UI bằng giọng thật, máy khách sạch, chất lượng nội dung/timing rộng,
  LumReels/Flow/Veo, đăng bài thật hoặc lệnh tạo nội dung qua Telegram. Chưa build EXE.

## Khám phá ít thao tác — nguồn local 2026-12-15, chưa build

- `.venv/Scripts/python.exe -m pytest code/tests -q --junitxml=logs/discovery-simple-regression.xml`:
  **1071 passed**, 207,47 giây, process exit 0. Bản chốt sau thêm kiểm tra hiển thị đăng nhập
  và trigger menu: 22 ca discovery/session đạt; chạy cùng `UngdungQuanLyKey/tests` là **45 passed**,
  5,73 giây (23 ca admin, không thay mã admin). Không cộng lại các ca đã chạy lặp thành tổng mới.
- Nhóm discovery/content/keyword/session/platform/recall ban đầu: **140 passed**, 5,82 giây;
  giữ tìm theo từ khóa/dịch, partial results, offline, hủy và Qt worker.
- Ruff check toàn `code` đạt, format **226 file** đạt; `git diff --check` không lỗi whitespace.
- Các ca mới dùng provider giả: nhớ bộ lọc, từ chối preference hỏng, không lưu key/từ khóa vào preference,
  quyền lần đầu không tự bật, nhớ theo lựa chọn/thu hồi/thêm nền tảng, lịch sử offline không chạy request,
  giữ kết quả/từ khóa giữa tab, đổi ngôn ngữ tại chỗ, chuyển link tạo tác vụ, thao tác menu thật.
- QA Windows native: `logs/discovery-simple-native.py`, báo cáo `logs/discovery-simple-native.json`;
  ảnh `logs/discovery-simple-{vi,en,filters,saved,history,small}.png`, đã xem màn chính và màn nhỏ.
  Platform `windows`, 1040×780 và 800×600; footer có đủ ba hành động chính.
  **Dữ liệu metadata fixture, 0 request mạng**; không phải kiểm chứng tìm kiếm live hay tải video thật.
- Chưa chạy lại live mọi nền tảng, chưa đo chất lượng tìm mới, chưa build EXE hoặc thay bản portable.
  Không chạy model/đăng bài/đổi key của người dùng. Chức năng sáng tạo/LumReels trong kế hoạch còn ở backlog.

## Phát hành Windows 0.5.12 — 2026-12-14

- Bump pyproject/PE/README sang 0.5.12, build bằng `build.ps1` với requirements lock hiện tại và policy bắt buộc Key.
- Candidate đầu phát hiện NameError do import translate cục bộ trong phần diagnostics mới; đã bỏ import dư,
  kiểm lại source smoke đạt rồi build candidate khác. Bản đầu không được đưa vào gói khách/canonical.
- Hồi quy release: **1082 passed in 191.00s**, exit 0 (`logs/release-0512-regression.xml`).
  Ruff check/format 225 file và pip check đạt; source smoke `logs/release-0512-source-smoke.json` ok=true.
- Build cuối `release-0.5.12-20261214-210145`: 176.25 giây; source policy restored=true,
  protected_files=4857, protected_changes=[] (`logs/release-0512-build.json`).
- `validate_release_0512.py`: candidate/ZIP fresh/canonical đều smoke + speech + model + normal license gate đạt.
  `logs/release-0512-{candidate,archive,canonical}-{packaged-smoke,native-license-startup}.json`.
  EXE version0.5.12, voice_library_ui/vi_en/offline_gate/region=true, vieneu_presets=25/helper_bundled=true,
  license_enforced=true/online_features_unlocked=false/diagnostic_cleanup_complete=true.
- `package_release_0512.py`: 136 module PYZ khớp source, policy enabled, PE0.5.12,
  manifest/helper/artwork/JS bytes đúng, ZIP allowlist 548 file/CRC đạt; không kèm dữ liệu riêng/model giọng.
  ZIP `Video.O.T-0.5.12-Windows-x64-20261214-210659.zip`, SHA `316c806d5ada2b1e9791fde4c0c1ec5678de7e6f3c981c8819f4c2f2bbdf70cf`.
- `validate_bundled_vieneu_0512.py`: code provider lấy từ PYZ và helper của gói, Windows DLL search giống frozen,
  model QA sẵn có, offline Adam bựa tạo WAV215084 byte trong20,88 giây, worker đóng; component_test_only=true.
  Không coi đó là export VieNeu qua UI EXE đã kích hoạt hoặc kiểm máy khách độc lập.
- Portable canonical giữ 6 file dữ liệu ngoài chương trình; alias SHA khớp,
  rollback chương trình ở `dist\rollback-before-0.5.12-20261214-210920`. Latest manifest `dist/LATEST_PRODUCT.json` phase=complete.
- Audit thay đổi Git: không thấy mẫu private key/GitHub/OpenAI/Telegram token trong các tệp chuẩn bị commit;
  runtime/model/config/cache/private bị ignore. Binary ZIP giữ ở dist local; mã nguồn/tài liệu đưa lên repo.
- Không đăng Facebook/YouTube/TikTok hoặc gửi Telegram thật để kiểm bản build. Giới hạn mạng/GPU theo các mục trước.

## VieNeu SDK 3.8.7 và 25 preset thật — 2026-12-14, chưa build

- Nguồn PyPI SDK 3.8.7 + model card/repo chính thức; wheel SHA
  `bc117105dc0206fa61132a777def858c917044c830509e17c80123c76dbf36e2`.
  Manifest `assets/vieneu-runtime.json`: 28 wheel + CPython embeddable 3.12.10 + 16 artifact model/codec/license,
  tổng 617,118 MiB. Model FP32 commit b5daee790bf7f94da74232259b4d8388dd2b80a7;
  codec ONNX commit ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae. Không dùng main/latest trên máy khách.
- `build/validate_vieneu.py`: cài thật trong `build/vieneu-qa/Thử giọng Việt/`, path Unicode/khoảng trắng,
  probe nạp model và đủ roster thành công (140,33 giây gồm download/cache/extract/probe).
  Đọc Hải Đăng/Trúc Ly/Ngọc Trân/Kim Thanh offline ra PCM thật, RMS >3200, không cần GPU.
- `build/validate_vieneu_all_voices.py`: **25/25** preset tạo WAV mono PCM16 24 kHz hợp lệ từ câu tự viết,
  socket child bị khóa + HF offline. Một PID 8736 được dùng xuyên 25 giọng, không nạp model lại mỗi tên.
  `all-voices-validation.json` và 25 WAV thật: 1,44–2,88 giây âm thanh/mẫu, RMS >2700;
  Adam bựa 92204 byte, 1,92 giây. SDK GPU/performance marketing không dùng làm kết quả kiểm chứng này.
- `build/validate_vieneu_export_ui.py`: MP4 Adam bựa **52748 byte**, audio decode **8,021 giây**, RMS float ~0,084.
  Mẫu dài `adam-bua-preview.wav` **435884 byte**. Kết quả MP4 dùng các nhóm giọng thật trong cache;
  không nhầm việc dùng lại cache với đo tốc độ sinh mới.
  Cancel lúc worker đang sinh bỏ output, đóng process; lần kế tiếp PID mới đọc thành công.
  `ui-export-validation.json`: cancel_and_restart=true, worker_closed=true, ui_vi_en_region=true.
  Native Windows + Segoe UI10, chụp/xem `vieneu-library-vi.png`, `vieneu-library-en.png`,
  `vieneu-central-en.png`: đúng 25 hàng, Adam bựa, metadata vùng/giới tính/size chung, đổi EN và Trung còn 2 hàng.
- Phép thử đầu phát hiện cancel ngay lúc verify trước synth chưa đóng worker idle; đã đưa cleanup vào scope
  toàn yêu cầu và kiểm lại cancel/restart thật. Verify toàn bộ chạy trước worker mới; worker đã nạp giữ model
  trong RAM và bỏ quét hàng nghìn tệp mỗi câu khi marker không đổi. Một lượt script sau cache hit không có PID
  vì không cần synth; sửa helper warm rõ ràng trước phép thử hủy, không coi đây là lỗi pipeline.
- `pytest code/tests/test_vieneu.py code/tests/test_voice_library.py -q --tb=short`:
  **28 passed in 4.23s**, exit 0. Bao gồm consent/offline, pin/roster/Adam, shared download unlock25,
  region/gender/VI-EN, reuse/cancel/error/timeout/ZIP và persistence.
- Nhóm thư viện + narration/speech_speed/image_video: **55 passed in 14.01s**, exit 0.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/vieneu-regression.xml`:
  **1082 passed in 193.58s**, exit 0. Chốt nhãn tải chung 25 giọng sau đó: 28 test thư viện/VieNeu
  đạt trong 4,07 giây. Ruff check + format **225 file** đạt.
- `python -X utf8 -m video_ai_studio --smoke-test --smoke-report logs/vieneu-source-smoke.json`:
  ok=true, workspace/preferences riêng, diagnostic_cleanup_complete=true, exit 0.
- Không thay dependency lock ứng dụng; packaging source đã thêm manifest/helper vào spec/package-data,
  **chưa build hoặc kiểm EXE**. Không gửi phụ đề khách ra online, không đăng bài/Telegram hay đẩy Git.
  Không khẳng định chất lượng nghe/ngữ điệu tất cả nội dung, GPU VieNeu hoặc máy khách đã được kiểm chứng.

## Thư viện giọng đọc, model thật và xuất MP4 — 2026-12-14, chưa build

- Nguồn: GitHub Piper release/Edge TTS và model card Hugging Face v1.0.0, đối chiếu API blob SHA/size.
  Pin commit `375a0fe641dea077c2a47b4e9a056d6da521eed3`, runtime archive SHA
  `f3c58906402b24f3a96d92145f58acba6d86c9b5db896d207f78dc80811efcea`.
  Không dùng main vì model retrain mới có yêu cầu runtime khác; không đưa dataset Unknown/NC vào tải.
- `.venv/Scripts/python.exe -X utf8 build/validate_voice_library.py`: tải/kiểm model + runtime thật,
  root `build/voice-library-qa/Thử giọng tiếng Việt/`. Sau mỗi cài đặt đặt NetworkPolicy offline rồi tạo WAV:

  | Model | Thời gian tạo mẫu | Âm thanh | RMS PCM16 |
  | --- | --- | --- | --- |
  | VAIS1000 | 2,50 giây | 4,323 giây | 5424 |
  | LJ Speech | 3,83 giây | 6,181 giây | 4300 |
  | Joe | 3,03 giây | 5,519 giây | 4023 |
  | John | 3,44 giây | 6,401 giây | 3984 |

  `validation.json` + bốn WAV thật trong root QA; mẫu tự viết, không gửi phụ đề khách.
  Số đo chỉ của mẫu ngắn trên máy phát triển, không là cam kết tốc độ hoặc chất lượng trên máy khách.
- `.venv/Scripts/python.exe -X utf8 build/validate_voice_library_ui_export.py`: Edge list thật trả 66 giọng,
  cache chính xác VI 2/EN 47/ZH 12/JA 2/KO 3; preview `en-GB-SoniaNeural` WAV 179756 byte.
  Tắt gate Internet, căn hai dòng VI bằng Piper và xuất `narrated-offline.mp4`: 46311 byte,
  decode audio thật 8,021 giây, RMS float ~0,122, có video H.264 và audio AAC.
  Native Qt Windows + Segoe UI 10: chụp/xem `voice-library-vi.png`, `voice-library-en.png`,
  `voice-library-piper-en.png`, cửa sổ 1000×740, tên/nguồn/nút và trạng thái offline đọc được.
  QA offscreen không nạp font hệ thống đúng (ô vuông), đã thay bằng Windows platform để kiểm chứng hiển thị.
- `pytest code/tests/test_voice_library.py -q --tb=short`: **17 passed in 2.64s**, exit 0.
  Bao gồm voice_id roundtrip/mismatch/Windows named, không gửi preview nếu chưa đồng ý,
  catalogue cancel/cache, checksum/size, ZIP traversal/symlink/case collision, install/repair model/runtime
  bằng fixture nhỏ, UI worker ngoài main thread/close-cancel/VI-EN/network gate.
  Fixture repair không phải bằng chứng model thật; WAV/MP4 phía trên là phép kiểm binary thật riêng.
- Nhóm sẵn có `test_narration.py test_speech_speed.py test_batch_voices_clips.py test_translation_speech.py
  test_image_video.py`: **66 passed in 19.41s**, exit 0.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/voice-library-regression.xml`:
  **1071 passed in 168.24s**, process exit 0. Sau chốt guard ngôn ngữ/preview mẫu theo dòng chọn:
  riêng `test_voice_library.py` **17 passed in 2.77s**, exit 0.
- Ruff check đạt, format 222 file đạt.
- `.venv/Scripts/python.exe -X utf8 -m video_ai_studio --smoke-test --smoke-report logs/voice-library-source-smoke.json`:
  source smoke thành công, process exit 0; workspace/preferences QA riêng được dọn.
- Không thay lockfile/PyAV/faster-whisper; không build EXE, không đẩy Git, không đăng bài hoặc gửi Telegram.
  Không coi đây là chứng minh độ tự nhiên, mọi giọng Edge luôn sẵn sàng, hay tương thích máy khách chưa thử.

## Kiểm tra Fanpage và lớp chọn tab trước inspect — 2026-12-14, chưa build

- Đọc lịch/diagnostic mới nhất: bốn Page ngày 13/12 lúc 21:01 failed/5%/wrong_target,
  account step lỗi và `attempted=false`; prepare trả blocked/destination trước chọn tệp.
  Helper `build/review_fanpage_state.py` chỉ đọc metadata và tab đang mở, không điều hướng/post.
  Browser riêng không còn chạy tại thời điểm đọc; không suy đoán trạng thái đăng nhập từ dữ liệu này.
- Thêm hồi quy ở `test_facebook_session.py`: ba biến thể URL create (trống, /, query) ưu tiên đúng work tab
  ngay cả khi tab khác có URL Page; từ chối composer không sở hữu, host lạ và work tab trỏ Page khác.
  Trước sửa: 5 failed/1 passed (`logs/fanpage-redirect-before.txt`); lỗi lớp chọn tab được tái hiện.
  Bổ sung cả trường hợp chỉ còn tab creator, không có tab Page cũ. Nhóm session/state-script/OpenClaw sau sửa:
  **82 passed in 5.49s**, exit 0 (`logs/fanpage-redirect-after.txt`).
- `build/check_fanpage_redirect_native.py`: Chromium thật/HTTP loopback chuyển `/page` → `/post/create`,
  khung có preview Page QA; inspector giữ đúng work tab và trả ready/create.
  Đổi expected actor sang Other Page bị từ chối actor, không bỏ kiểm tra danh tính.
  `logs/fanpage-redirect-native.json` ok=true, no_upload_text_or_post=true, exit 0.
- `build/check_fanpage_preflight_review.py`: chạy mã provider thật, kiểm tra không có lịch đang chạy/chờ trước
  khi dùng browser riêng. Prepare + destination_ready + publish preflight của Làm Tool (29,61 giây), Phim
  (27,08), Decor Trang Trí Sự Kiện (24,50), Phim ngắn hay (26,34) đều đạt.
  Callback dừng ngay trước chọn tệp, runner từ chối mọi model exec `--message-file`; không Post/type/upload.
  `logs/fanpage-preflight-review.json` ok=true/no_upload_or_post=true/no_model_exec=true,
  queue_accounts_sessions_unchanged=true; SHA ba tệp trước/sau khớp, process exit 0.
  Chỉ là chuẩn bị trước upload/submit, không phải bằng chứng đăng E2E mới; lịch lỗi cũ giữ nguyên.
- Cập nhật chú thích hàng đợi VI/EN và `56-publishing-workflow.md` cho đúng yêu cầu ngày 12/12
  (Fanpage 100% có thể không có link; nơi lỗi không giữ lượt batch), không thay đổi chính sách thành công/hàng đợi.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/fanpage-review-regression.xml`:
  **1054 passed in 204.48s**, process exit 0 (`logs/fanpage-review-regression.txt/xml`).
- `.venv/Scripts/python.exe -m ruff check code` và `-m ruff format --check code`: đạt, 218 file đúng định dạng.
- `.venv/Scripts/python.exe -X utf8 -m video_ai_studio --smoke-test --smoke-report logs/fanpage-review-source-smoke.json`:
  ok=true, runtime/preferences QA riêng, social UI/VI-EN đạt, không gọi đăng mạng,
  diagnostic_cleanup_complete=true, process exit 0. Chưa build EXE hoặc đẩy thay đổi lượt này lên GitHub.

## Native Facebook/Reel, WhatsApp và permalink — 2026-12-08, chưa build

- Lượt `685657c3bd5a4c1ea054eba4f9c02d0b`: diagnostic invalid_result/final_json, task uncertain/50%,
  upload done/0,70 giây, content uncertain/226,51 giây. Không có agent exec đang chạy khi QA bắt đầu.
  Đọc DOM: caption thật khớp nhưng còn màn Edit reel; bấm Next riêng (không Post) để kiểm tra Reel settings.
  `logs/facebook-step-current.json/png`; checkbox AI và Public được đọc từ đúng modal, Page nền bị aria-hidden
  do modal nhưng heading vẫn render, adapter dùng heading Page và khóa tab/URL đã kiểm tra trước chọn tệp.
- `build/check_facebook_finish_ready.py`: nội dung/Public/AI/video đúng, dừng callback trước Post,
  SHA queue/accounts/sessions không đổi. `logs/facebook-finish-ready-real.json` ok=true/exit 0.
- `build/check_facebook_steps_native.py`: Chrome thật trên loopback, tự đi composer → Edit reel → Reel settings,
  caption Unicode chính xác, bật AI đúng lựa chọn, chỉ một Post. Bỏ offer WhatsApp bằng Not now,
  feed không có article, timestamp chỉ hiện permalink khi hover; không nhầm hashtag thành video.
  `logs/facebook-steps-native.json` ok=true, post_clicks=1, whatsapp_offer_skipped=true,
  lazy_timestamp_permalink=true, unlabelled_feed_card=true, process exit 0. Không tài khoản/model thật.
- Thử thật chỉ bản soạn đã được chủ tài khoản ủy quyền: `build/check_facebook_finish_real.py` có marker độc quyền
  `.private/openclaw-runs/685657c3bd5a4c1ea054eba4f9c02d0b/native-submit-attempt.json` tạo ngay trước Post,
  không cho chạy lại. Lần đầu đã bấm một Post nhưng gặp offer WhatsApp, đọc link hết hạn và giữ trạng thái cần kiểm tra.
  Các lượt recovery **chỉ bỏ gợi ý/đọc/hover/đối chiếu**, không có hành động Post thứ hai.
  Bộ chọn ban đầu thấy watch/hashtag; validator post_url từ chối, không ghi thành công.
  Sau sửa matcher nghiêm ngặt và hover timestamp ở feed thật mới thu được permalink thật từ DOM:
  **https://www.facebook.com/reel/2653031291785979**.
- `logs/facebook-native-result-recovered.json`: ok=true, no_second_post_click=true,
  author_caption_video_verified=true, receipt_saved=true, exit 0. Receipt ghi operator_assisted/native_remaining_steps,
  vì mở/chuyển màn ban đầu có hỗ trợ trong phiên QA; không gọi model để hoàn tất/gửi/kiểm tra bài này.
- `build/reconcile_facebook_native_result.py`: kiểm tra lại qua SocialEngine/OpenClawPublisher thật;
  đã xử lý caption bị thu gọn (Xem thêm) và việc trình duyệt chuyển trang sau khi đăng bằng URL receipt.
  `logs/facebook-native-reconciled.json` ok=true, completed/100%, error rỗng, other_posts_unchanged=true,
  no_post_or_agent_called=true, process exit 0. Đã xem `logs/facebook-native-published.png`: video thật,
  tên Page và caption/hashtag đầy đủ. Chỉ ghi hoàn tất sau đối chiếu, không ép trạng thái.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/facebook-steps-regression.xml`:
  **1018 passed in 295.66s**, process exit 0; `logs/facebook-steps-regression.txt` và `.xml`.
  Có composer → Edit reel → Reel settings, caption đã khớp không nhập lại, sai caption/Public/AI/unknown modal không Post,
  chờ upload, Post một lần, WhatsApp bỏ một lần, hủy không gửi lệnh; native runtime không gọi model,
  checkpoint trước chọn tệp và verify dùng đúng URL receipt khi người dùng đổi trang.
- `.venv/Scripts/python.exe -m ruff check code` và `-m ruff format --check code`: đạt, 215 file đúng định dạng.
- `.venv/Scripts/python.exe -X utf8 -m video_ai_studio --smoke-test --smoke-report logs/facebook-steps-source-smoke.json`:
  ok=true, runtime/preferences QA riêng, UI social/VI-EN đạt, không gọi đăng mạng,
  diagnostic_cleanup_complete=true, process exit 0; source vẫn 0.5.11, chưa build.

Giới hạn: một bản soạn thật có hỗ trợ trước các bước cuối, không phải lần chạy mới toàn pipeline từ đầu;
không khẳng định model tự đăng đạt, API xác nhận hay hash video remote. DOM Facebook đổi/màn khác phải dừng.
Nếu đã có bài cùng nội dung, adapter chọn kiểm tra thay vì đăng thêm; chưa phân biệt được cùng caption/khác video bằng API.
Các tác vụ khác, model/config/output không bị thay; không build product trong lượt này.

## Chọn tệp Facebook bằng native adapter — 2026-12-08, chưa build

- Lượt thật `65b9642477da459fbffa3cbcb337cc39` của Phim ngắn hay: committing/50%, upload waiting,
  metadata snapshot=2/act=1/upload=1, tool_errors=2, DOM file_selected=false/videos=0.
  Đã dừng riêng agent CLI đúng request (hai node PID khớp đường dẫn request), app giữ tác vụ chưa rõ.
  Không chạy lại lượt đăng hay bấm nút gửi bài.
- `build/check_facebook_file_native.py`: Chrome thật/loopback, MP4 tạo bằng PyAV, đường dẫn tiếng Việt,
  một input feed và input ảnh trong composer cạnh input video ẩn, tiêu đề dialog lồng.
  Change React giả lập reset input sau nhận file; adapter vẫn đối chiếu đúng tên/kích thước sự kiện change.
  `logs/facebook-file-native.json` ok=true: preview=true, selected=963, feed=0, posted=false,
  unicode_filename=true, react_reset_file_input=true, process exit 0. Không tài khoản/model thật.
- `build/check_facebook_file_real.py`: xác thực SHA/kích thước tệp staging của đúng tác vụ,
  kiểm tra không còn lịch đang chạy, mở lại browser riêng sau khi phiên agent cũ kết thúc,
  prepare đúng Page rồi chỉ `DOM.setFileInputFiles` (không agent/type/click submit).
  `logs/facebook-file-real.json` ok=true, native_selection=true, exact_staged_file_hash_verified=true,
  no_agent_or_post_clicked=true, queue_accounts_sessions_unchanged=true, process exit 0.
  SHA state.json/social.bin/social-sessions.bin trước/sau không đổi; browser mới do QA mở được đóng sau ảnh.
  Đã xem `logs/facebook-file-real.png`: đúng tư cách Phim ngắn hay, khung video có nút phát, nút Tiếp bật.
  Góc tiến độ Facebook còn 0% tại thời điểm chụp: không khẳng định tải mạng/video processing hoàn tất.
- Lần thử helper đầu nối port cũ đã bị đóng, chưa thực hiện chọn tệp; đã sửa helper dùng `_ensure_browser`
  và kiểm tra lại Page. Không dùng lần lỗi kết nối đó làm bằng chứng adapter đạt.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/facebook-file-regression.xml`:
  **1005 passed in 244.62s**, process exit 0; `logs/facebook-file-regression.txt` và `.xml`.
  Thêm 11 ca file attachment (giữ draft/actor/target/dialog/login, không chọn input feed khi không có duy nhất input,
  từ chối tệp không nhận/preview thiếu, hủy/tab đổi), hai ca runtime checkpoint/agent nhận file sẵn,
  adapter fixture đa nền tảng xác nhận chỉ Fanpage publish chọn tệp native.
- `.venv/Scripts/python.exe -m ruff check code` và `-m ruff format --check code`: đạt, 213 file đúng định dạng.
- `.venv/Scripts/python.exe -X utf8 -m video_ai_studio --smoke-test --smoke-report logs/facebook-file-source-smoke.json`:
  ok=true, runtime/preferences QA riêng, VI/EN/social flow đạt, không gọi đăng mạng,
  diagnostic_cleanup_complete=true, process exit 0. Version nguồn vẫn 0.5.11, chưa đóng gói.

Chỉ chứng minh chọn tệp, chưa chứng minh model tự soạn/submit hoặc E2E. Không đổi dependency, không build.
Lỗi/hủy sau checkpoint tiếp tục giữ phiên/bản soạn cần kiểm tra; không tự xóa draft để retry.

## Guard tab Fanpage và lỗi xác nhận — 2026-12-08, chưa build

- Đọc hàng đợi thật: Phim mới `failed/5%/openclaw.tabs_check_failed`, attempted=false;
  Phim ngắn hay cũ `uncertain/50%/openclaw.invalid_result`, attempted=true, chưa có permalink.
  Không đổi trạng thái/chạy lại các lịch này. Bài Làm Tool có operator hỗ trợ trước đó giữ completed/100%.
- `build/diagnose_page_tabs.py`: đọc DOM trên chính tab Phim. Composer ngoài 500×428 có một editor,
  thanh tiêu đề lồng 500×60 cũng mang role=dialog nhưng không có editor. Trước sửa guard trả loading;
  sau sửa `safe=true/reason=none`, không nhập nội dung/chọn file/đăng. `logs/page-tabs-diagnosis.json`.
- `build/check_page_publish_preflight.py`: native prepare và publish preflight thật của Phim đạt **22,86 giây**,
  dừng bằng callback trước dispatch; runner từ chối mọi agent exec `--message-file`.
  SHA state.json/social.bin/social-sessions.bin trước/sau không đổi.
  `logs/page-publish-preflight-real.json`: ok=true, native_prepare_ready=true, publish_preflight_passed=true,
  no_agent_upload_or_publish=true, queue_accounts_sessions_unchanged=true. Exit 0.
- Chạy lại helper với tham số `Phim ngắn hay`: **24,05 giây**, native prepare/publish preflight qua,
  dừng trước dispatch và SHA ba file không đổi; `logs/page-publish-preflight-short-page.json`, exit 0.
  Lịch thật vừa lưu 10:16:32 là failed/5%/tabs_check_failed, bốn mốc tới chuẩn bị tệp,
  không có mốc upload và không có agent exec đang chạy. Hai tiến trình Python của app mở 09:49:20,
  trước bản sửa browser_tabs.py 09:58:53 (Asia/Saigon 2026-12-08). Không khẳng định lỗi chọn file mới;
  cần mở lại nguồn local để nạp sửa đổi. Không đóng app người dùng hoặc tự retry bài.
- `build/check_single_work_tab.py`: Chrome thật trong profile QA với trang loopback, không tài khoản/model thật.
  Tiêu đề lồng được chấp nhận; skeleton vẫn loading, hộp thoại audience vẫn dialog, bản nháp vẫn draft;
  dialog opacity=0/inert được bỏ qua. Cùng kiểm tra 3 tab → 1, ghim tab và giữ login/upload/draft.
  `logs/page-tab-guard-native.json` ok=true/exit 0. Đây là DOM fixture, không phải đăng video thật.
- Nhóm chín file `test_browser_tabs test_facebook_session test_social_flow test_openclaw test_openclaw_health
  test_social_publishing test_social_retry test_social_schedule test_multi_publishing`: **183 passed in 13.17s**, exit 0.
  `logs/page-publish-fix-tests.txt`; có lỗi lần kiểm tra tab thứ hai, render lịch cũ không đổi metadata,
  các mã lý do xác nhận sai và diagnostic không chứa nội dung model mẫu.
- `build/check_social_flow_native.py`: UI Windows/VI-EN tại chỗ, bước browser lỗi đỏ và nhãn Bước hiện tại đúng,
  metadata lịch cũ giữ nguyên; MP4/DPAPI thật trong thư mục QA. `logs/page-flow-failure-native.json` ok=true/exit 0,
  ảnh `logs/page-flow-failure-native/1796699356200423800/failure-{vi,en}.png` đã kiểm tra hiển thị cả VI/EN.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/page-publish-fix-regression.xml`:
  **992 passed in 229.25s**, process exit 0. `logs/page-publish-fix-regression.txt` và `.xml`.
- `.venv/Scripts/python.exe -m ruff check code` và `-m ruff format --check code`: đạt, 211 file định dạng đúng.
- `.venv/Scripts/python.exe -X utf8 -m video_ai_studio --smoke-test --smoke-report logs/page-publish-fix-source-smoke.json`:
  ok=true, runtime/preferences QA riêng, flow/UI/OpenClaw/VI-EN đạt, không gọi đăng mạng,
  diagnostic_cleanup_complete=true, process exit 0; giữ version nguồn 0.5.11, không đóng gói.

Không phục hồi được phản hồi của lịch Phim ngắn hay cũ nên chưa kết luận nguyên nhân cụ thể của xác nhận sai.
Không chạy lại bài chưa rõ, không upload/post mới, không dùng preflight đạt để khẳng định AI tự đăng đã đạt.
Chưa build product; giữ nguyên cấu hình/output/draft thật và pin dependency.

## Luồng từng yêu cầu/nền tảng — 2026-12-08, chưa build

Phạm vi: tám mốc riêng cho từng dòng/nền tảng, nhật ký/thời gian bền vững, thứ tự batch và
quan sát hoạt động browser của đúng lượt OpenClaw. Không thêm dependency, không sửa config/output/draft thật.

- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/social-flow-regression-final.xml`:
  **985 passed in 150.11s**, process exit 0. `logs/social-flow-regression-final.txt` và `.xml`.
- Nhóm `test_social_flow.py test_social_publishing.py test_openclaw_health.py test_multi_publishing.py test_facebook_session.py test_browser_tabs.py test_openclaw.py test_social_schedule.py test_social_retry.py`:
  **176 ca chốt**; `logs/social-flow-tests.txt`. Có tracker không tự hoàn tất khi chờ 600 giây,
  phân biệt quan sát thật/confirmed-from-result, freeze khi restart không tính downtime,
  metadata hỏng không ghi đè queue, thứ tự batch/cancel/reschedule và rào processing trước nơi kế tiếp.
  UI follow-active/manual selection và VI/EN giữ widget, nhãn riêng ba nền tảng.
- Observer: MP4/queue và subprocess/SQLite thực trong thư mục tạm; producer tạo toolCall/toolResult khi còn chạy,
  reader `mode=ro` thu được upload running/done, không replay lần sau. Cùng kiểm tra snapshot ref nút Đăng,
  nội dung/path/target/profile đúng, bỏ event malformed/wrong target, lỗi không lộ nội dung secret mẫu,
  Prepare/Verify không bị diễn giải thành upload. Metadata lỗi/schema chưa hỗ trợ chỉ để tiến độ chưa biết.
- Đọc help CLI npm đang cài **OpenClaw 2026.11.1**: có JSON envelope, không có stream option ổn định.
  Đối chiếu schema `transcript_events` ở state tạm hiện có và hình dạng role/arguments/isError;
  chỉ in schema/metadata field, không in transcript/caption/credential. Một số thao tác thực tế là browser tool lỗi,
  nên không dùng thời gian/50% làm bằng chứng đã upload hoặc bấm Post.
- `build/check_social_flow_native.py`: UI Windows thật, ba đích/batch/tám bước,
  follow-active/đổi dòng thủ công/VI-EN tại chỗ, đọc lại SocialStore/DPAPI và MP4 nhỏ thật.
  Report `logs/social-flow-native.json` **ok=true**, exit 0; folder
  `logs/social-flow-native/1796663111621726000`. Ảnh VI-active và EN-wait đã xem.
  **Sự kiện và thời gian trong ảnh là fixture**, không phải đo tốc độ model/nền tảng thật.
  Không mở browser, gọi model/network hoặc đăng bài trong QA UI này.
- Source smoke `logs/social-flow-source-smoke.json`: **ok=true, exit 0**,
  per-destination-flow=true, tám dòng, follow mặc định, VI/EN và cleanup hoàn tất trong workspace cô lập.
- Ruff check và format **211 file** đạt.

Lượt hồi quy đầu có 985 assertions đạt nhưng process exit `0xC0000409` lúc Qt teardown,
**không tính là lượt đạt** (`logs/social-flow-regression.*`). Bộ test trước đây tạo/giải phóng QApplication
ở nhiều module. Đã đặt một QApplication sống suốt session từ đầu, dọn widget/timer khi Qt còn sống,
kiểm tra không còn QThread chạy; fixture social dùng lại instance đó. Lượt chốt ở trên exit 0.
Không suy ra đây là lỗi đóng ứng dụng product nếu chưa tái hiện trên product.

Giới hạn: bước chọn tệp chỉ là browser chấp nhận lựa chọn, không phải byte upload; bước nhập là thao tác
nội dung được công cụ chấp nhận. Thiếu metadata thì không bịa bước/thời gian; chỉ sau kết quả cuối đã đối chiếu
mới có confirmed-from-result cho bước không quan sát được. Không gửi lại bài khi chưa rõ kết quả.
Luồng bên trong agent vẫn theo prompt, chưa phải API/sandbox ép từng thao tác; chưa có lượt đăng live mới
Fanpage/YouTube/TikTok/Telegram trong đợt này. Các lịch cũ không có batch không bị tự gộp nhóm.

## Tự dọn tab và giữ một tab làm việc — 2026-12-07, chưa build

- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests/test_browser_tabs.py code/tests/test_facebook_session.py code/tests/test_openclaw.py code/tests/test_multi_publishing.py code/tests/test_openclaw_health.py code/tests/test_social_retry.py code/tests/test_social_publishing.py -q --tb=short`:
  **142 passed in 5.39s**, exit 0; `logs/single-tab-tests.txt`.
  Kiểm tra giữ đúng tab/URL hoặc tab được ghim, không tạo tab cho từng Page,
  giữ tab ngoài nền tảng và mọi tab khi có draft cần bảo vệ; nội dung mới phát sinh không bị đóng/điều hướng.
  Chờ close bất đồng bộ; tab mất hoặc tab mới xuất hiện trước dispatch không gửi agent,
  hủy không thao tác browser, debugger phải loopback, request/prompt có targetId cụ thể.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/single-tab-regression.xml`:
  **972 passed in 146.01s**, exit 0; `logs/single-tab-regression.txt` và `.xml`.
- `.venv/Scripts/python.exe -m ruff check code` và `-m ruff format --check code`: đạt, **207 file**.
- `build/check_single_work_tab.py`: Chromium thật với profile/thư mục QA riêng, HTML loopback.
  Bắt đầu ba tab → dọn còn một; điều hướng sang trang khác giữ nguyên ID và không tạo tab thêm.
  Draft thật trong contenteditable không bị sửa/đóng; password/login và progress upload được giữ;
  spinner feed không bị coi là upload. `logs/single-tab-native.json` **ok=true**, exit 0;
  folder `logs/single-tab-native/1796659900105148200`.
  QA chỉ thêm loopback vào danh sách host trong tiến trình fixture, không đổi HOSTS của ứng dụng thật.
  Không gọi model/nền tảng thật, không upload hoặc đăng bài.
- Source smoke `logs/single-tab-source-smoke.json`: workspace/preferences cô lập, kiểm tra khởi động/cleanup;
  không dùng để khẳng định đăng thật đạt.

QA gặp close HTTP trả 200 trước khi tab biến mất khỏi `/json/list`; đã sửa chờ ID đóng thật, có hủy/giới hạn.
Một ca UI cũ bắt thiếu chữ OpenClaw trong hint được sửa giữ đúng tên sản phẩm/model; không bỏ kiểm tra.
Không can thiệp tiến trình/tab của lượt thật đang chạy. Quy tắc mới có hiệu lực sau khi nạp mã mới,
không hot-swap vào agent đã dispatch. Bằng chứng native thật bốn Fanpage của F78 ở mục dưới;
đợt dọn tab này chưa thử lại đăng công khai hoặc dọn trên phiên thật còn kết quả chưa rõ.
Prompt chỉ định targetId không phải sandbox khóa tuyệt đối công cụ của model; chưa khẳng định model tự đăng đạt.

## Lỗi nhiều Fanpage thật — 2026-12-07, chưa build

### Chẩn đoán và thay đổi

Metadata local cho thấy ba lịch mới lỗi khác nhau: Làm Tool `wrong_target`/5%/attempted=false;
Phim ngắn hay `login_required`/5%/attempted=false; Phim `run_failed`/50%/attempted=true.
Reel cũ completed/100% giữ nguyên. Chỉ đọc queue/phiên thật, không chuyển trạng thái hay chạy lại lịch.
`build/inspect_social_failures.py` đọc tab/profile URL/heading/control qua CDP của browser ứng dụng đang mở:
Phim ngắn hay có giao diện quản trị/composer, Phim có hộp thoại Chuyển, các tab dùng chung tư cách.
Quan sát composer ngay sau mở chỉ có tiêu đề/Đóng; 3 giây sau có actor/editor/AI/privacy đầy đủ.

Chuẩn bị Facebook mới không dùng model để đoán login/quyền: native kiểm tra đúng URL/heading,
Quản lý trang và actor trong composer đã tải đủ. Tab cũ được reload một lần sau khi loại trừ draft/login/dialog khác;
chỉ click Switch/Chuyển đúng Page và mở composer trống. Kiểm tra hit-test bỏ control bị clip/che.
Không ghi đè draft/tệp, không nhập nội dung/tải/đăng bài. YouTube/TikTok không đi qua helper Facebook.
Lượt publish kiểm tra lại actor; marker attempted/committing chuyển tới ngay trước agent dispatch.
Lỗi preflight vẫn thử lại được, lỗi sau dispatch vẫn uncertain. CLI lỗi lưu summary/ref có giới hạn,
không lưu error text hoặc stdout/stderr thô có thể chứa credential.

### Kết quả

- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/facebook-session-regression.xml`:
  **961 passed in 151.99s**, process exit 0; `logs/facebook-session-regression.txt` và `.xml`.
- Nhóm `test_facebook_session.py test_social_schedule.py test_multi_publishing.py test_openclaw.py test_openclaw_health.py test_social_publishing.py test_social_retry.py`:
  **152 ca chốt**, report `logs/facebook-session-focused.txt`.
  Bao gồm chuyển Page/chờ loading, không reload/click khi draft/login/dialog, hủy, debugger loopback,
  guard trước dispatch không commit, sau dispatch giữ uncertainty, native prepare không gọi model,
  diagnostic timeout giữ ref/counter và loại nội dung secret mẫu.
- Ruff check và format **205 file** đạt.
- `build/check_facebook_page_sessions.py` dùng đúng browser riêng đang đăng nhập, không khởi động/đóng browser của người dùng.
  **Bốn Fanpage thật** đã lưu đều trả ready với actor đúng: Làm Tool, Phim, Decor Trang Trí Sự Kiện,
  Phim ngắn hay. Mỗi Page chỉ chuyển tư cách, mở composer trống và đóng khi không có editor text/file.
  Trả tư cách về Phim ngắn hay sau cùng; SHA accounts/queue/sessions thật giữ nguyên.
  `logs/facebook-page-sessions-real.json` và các bản theo thời gian trong `logs/facebook-page-sessions-real/`.
- `build/check_facebook_dom_fixture.py`: SCRIPT thật chạy trên Chromium/loopback, đủ hai bước Switch,
  không nhận skeleton thiếu editor, draft giữ nguyên, sai actor/thiếu Manage Page không ready,
  không click control clip và không bấm Post. Report `logs/facebook-dom-fixture.json` ok=true/exit 0.
- `build/check_multi_publish_native.py`: helper composer cũ cũng phải chờ editor;
  fixture có skeleton trước khi thêm textarea sau 650 ms. Chromium thật/UI VI-EN đạt,
  `logs/facebook-composer-native-final.txt` và `logs/multi-publish-native-latest.json`.
- Source smoke: `logs/facebook-session-source-smoke.json`, workspace/preferences cô lập, cleanup hoàn tất;
  không dùng kết quả này làm bằng chứng đăng bài.

Lượt kiểm tra thật đầu chưa reload: Phim kẹt xác nhận Switch 25 giây, các Page khác đạt;
sau reload đạt cả bốn. Fixture đầu có contenteditable cao 0 nên không được coi editor hiển thị;
sửa fixture có kích thước thực và đạt. Không tính các lượt thất bại là kết quả đạt.
Các helper đã kiểm tra trực tiếp trên Facebook thật, nhưng **chưa upload hoặc đăng video mới trong lượt này**.
Phản hồi CLI của lịch Phim cũ đã bị dọn nên không xác định chính xác lỗi agent lần đó;
khoảng chờ gần 15 phút trùng mức timeout 900 giây chỉ là dấu hiệu, không phải kết luận timeout.
Giữ lịch đó uncertain, cần kiểm tra thực tế trước retry. Model tự đăng end-to-end vẫn chưa được chứng minh.

## Đổi giờ lịch đăng đã tạo — 2026-12-07, chưa build

- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests/test_social_schedule.py code/tests/test_multi_publishing.py code/tests/test_openclaw.py code/tests/test_openclaw_health.py code/tests/test_social_publishing.py code/tests/test_social_retry.py -q --tb=short`:
  **140 passed in 5.73s**, process exit 0; `logs/social-reschedule-tests.txt`.
- Ca mới: queued/paused/failed an toàn đổi lịch và đọc lại; giữ cùng media/ID, giờ tương lai hữu hạn;
  chặn uploading/committing/processing/completed/cancelled/uncertain, remote ID/link/attempted.
  Lỗi ghi rollback lịch cũ; ứng viên scheduler được lấy trước sửa không chạy sớm, tới giờ mới mới gọi publisher.
  Bot replay sau sửa giữ giờ mới từng đích và không tạo trùng. UI giữ ngày đang nhập qua refresh/đổi VI-EN,
  lưu cập nhật cột ngày giờ và khóa lịch đang chạy. Không dùng fake receipt để khẳng định đăng thật đạt.
- `.venv/Scripts/python.exe -m ruff check code` và `-m ruff format --check code`: đạt, 203 file format.
- `build/check_social_reschedule.py`: MP4 nhỏ thật, DPAPI/SocialStore thật, UI Windows thật ở folder riêng.
  Đổi lịch bằng ô calendar + nút Lưu, đọc lại đúng giờ, chỉ một tác vụ, bytes video giữ nguyên,
  trạng thái uncertain khóa sửa; đổi VI/EN giữ widget. Ảnh `schedule-vi.png` đã xem.
  Report **ok=true**, exit 0 tại `logs/social-reschedule-native.json`; folder
  `logs/social-reschedule-native/1796651392513944200`. SHA accounts/queue người dùng giữ nguyên;
  không browser, model, network hoặc đăng bài.
- `.venv/Scripts/python.exe -X utf8 -m video_ai_studio --smoke-test --smoke-report logs/social-reschedule-source-smoke.json`:
  exit 0, report nguồn kiểm tra khởi động/cleanup trong workspace cô lập. Không build product.

Giới hạn: sửa lịch trên PC từng dòng; Telegram xem giờ hiện tại qua `/posts`, chưa nhận lệnh sửa lịch đã tạo.
Không đổi lịch của bài đã gửi lên nền tảng; việc đó cần thao tác nền tảng riêng. Chưa thử đăng thật theo giờ mới.

## Thêm nơi đăng không ghi đè — 2026-12-07, chưa build

- Đọc metadata local (không in token/không ghi lại) thấy ba Page với ID/URL khác nhau.
  Nguyên nhân tái hiện: `register` gọi upsert cùng URL nên đổi tên trang cũ, form giữ URL sau lưu.
- Trước sửa, ba ca URL trùng Facebook profile.php/YouTube/TikTok đều fail `DID NOT RAISE`.
  Sau sửa register chỉ thêm mới, duplicate kiểm tra trong lock và báo tên đích hiện có;
  add_accounts mặc định vẫn cập nhật cho credential/reconnect, ID khác đích bị chặn.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests/test_openclaw.py code/tests/test_openclaw_health.py code/tests/test_social_publishing.py code/tests/test_multi_publishing.py code/tests/test_social_retry.py -q --tb=short`:
  **117 passed in 5.84s**, process exit 0; `logs/destination-registration-tests.txt`.
  Gồm thêm hai trang riêng/đọc lại, URL trùng không đổi tên, ID collision, reconnect cũ,
  UI clear form/chọn dòng mới/giữ input khi lỗi/đổi VI-EN và hàng đợi/Telegram nhiều nơi.
- `.venv/Scripts/python.exe -m ruff check code` và `-m ruff format --check code`: đạt, 202 file đã format.
- `build/check_destination_registration.py`: UI Windows thật, SocialStore/DPAPI thật ở thư mục QA riêng;
  thêm ba Page, highlight dòng mới, clear form, nhập URL cũ có `sk=about` báo trùng mà không đổi dữ liệu.
  Mở lại store vẫn đủ ba Page; VI/EN giữ widget/input. Ảnh `duplicate-vi.png` đã xem.
  Report **ok=true** tại `logs/destination-registration-native.json`, folder
  `logs/destination-registration-native/1796633635506900700`.
  SHA `.private/social.bin` và `cache/social/state.json` của người dùng giữ nguyên;
  không mở browser/gọi model/network/đăng bài. Không build hay chạy lại toàn bộ suite 921 ca trong lượt sửa nhỏ này.

## Nhiều nền tảng và Telegram — 2026-12-07, nguồn local chưa build

Phạm vi: Fanpage/YouTube Shorts/TikTok, chọn nhiều Page, menu Telegram dùng chung hàng đợi,
ý định bền vững và phản hồi từng nơi. Không đổi dependency/lockfile và không đăng bài thật trong lượt này.

- `.venv/Scripts/python.exe -m ruff check code`: đạt.
- `.venv/Scripts/python.exe -m ruff format --check code`: **202 file** đạt.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests/test_multi_publishing.py code/tests/test_openclaw.py code/tests/test_openclaw_health.py code/tests/test_openclaw_setup.py code/tests/test_social_publishing.py code/tests/test_social_retry.py -q --tb=short`:
  **132 passed in 9.87s**, process exit 0; `logs/multi-publish-focused-final.txt`.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60 --junitxml=logs/multi-publish-regression-final.xml`:
  **921 passed in 170.89s**, process exit 0, gồm các ca mode nền tảng/hủy/dọn menu mới.
  `logs/multi-publish-regression-final.txt` và `logs/multi-publish-regression-final.xml`.
- `build/check_multi_publish_native.py`: **Chromium thật + giao diện Windows** với bốn đích thuộc ba nền tảng;
  chọn tất cả, khai báo theo đích, không đồng ý/không file thì không gửi, đổi VI/EN giữ widget/lựa chọn.
  Ảnh accounts-en/compose-vi đã xem; report `logs/multi-publish-native-latest.json`, folder
  `logs/multi-publish-native/1796633061776425400`. Trang loopback có nút ẩn/clipped và nút thật dưới fold:
  helper cuộn/mở đúng dialog, không click nút ẩn. Không gọi model/nền tảng thật hoặc upload/post.
- `.venv/Scripts/python.exe -X utf8 -m video_ai_studio --smoke-test --smoke-report logs/multi-publish-source-smoke.json`:
  **ok=true, exit 0**, runtime/preferences cô lập, ba đích VI/EN, Telegram chia sẻ SocialController,
  bot tắt mặc định, cleanup hoàn tất. Các kiểm tra media/model/binary của source smoke hiện có cũng đạt.

`test_multi_publishing.py` dùng MP4 thật qua PyAV và SocialStore thật trong thư mục tạm:
bốn đích/2 Page, hash snapshot, ổ đĩa không hỗ trợ hardlink, xác nhận đồng thời không tạo trùng,
replay khi nguồn gốc đã di chuyển, thay nội dung cùng request bị từ chối, Shorts vuông/dọc/180 giây,
TikTok không tự đổi quyền xem. Bot kiểm tra chủ/chat, revision menu, caption Unicode dài,
ghi ý định lỗi không enqueue, restart tạm dừng rồi replay, bot/owner đổi không gửi nhầm,
kết quả/link từng nơi, lỗi giữ endpoint, chỉ dọn menu đã gửi đủ kết quả và giữ media/lịch gốc.
API Telegram và CLI receipt dùng fixture; không coi đó là chứng nhận tài khoản/nền tảng thật.

Các lỗi gặp trong QA đã sửa: hướng dẫn tiếng Anh mất cụm mà test cũ kiểm tra;
test mới gọi nhầm tên helper media; assertion smoke đòi nút mạng bật khi monitor chưa online.
Composer fixture ban đầu không chạy khi requestAnimationFrame bị Chrome tạm dừng do cửa sổ che,
và lệnh chuột CDP không tạo dialog; đổi sang chờ ngắn + DOM click đã hit-test + kiểm tra dialog thật.
Các report thất bại cũ không được dùng làm bằng chứng đạt.

`build/check_facebook_composer_only.py` dự định chỉ mở/đóng composer trống trên phiên thật,
nhưng **browser profile không khởi động được** (`douyin.browser_start_failed`) trước khi tới trang.
`logs/multi-publish-real-empty-composer.*`; SHA queue thật giữ nguyên. Không suy đoán đây là lỗi model,
không dừng trình duyệt người dùng hoặc tự đăng lại bài cũ. Chưa kiểm chứng helper mới trên Facebook thật.
Máy chỉ có một Page được lưu; **chưa đăng thật YouTube/TikTok, chuyển nhiều Page thật, hoặc Telegram thật**.
Reel có operator hỗ trợ ở mục sau vẫn không chứng minh AI tự đăng hoàn toàn.

## Một Reel Facebook thật có operator hỗ trợ — 2026-12-07, chưa build

Chủ tài khoản đã cho phép đăng bài thử và tự xóa sau. Dùng đúng lịch/video/caption đã lưu và Fanpage Làm Tool.
Không đăng thử YouTube hoặc đăng lên đích khác.

- `build/test_openclaw_live_publish.py`: dùng SocialEngine thật, retry an toàn vì checkpoint cũ attempted=false.
  Prepare đạt; publish chỉ gọi tabs/snapshot/text rồi trả blocked/uncertain, không có upload/click.
  Tổng **778,64 giây**, không có bài được tạo trong lượt AI này. `logs/openclaw-live-publish-latest.json`.
- Tách prompt theo action, chỉ gửi quyền/hướng dẫn của thao tác đang chạy; thêm ví dụ act/upload đúng schema,
  snapshot efficient/compact/maxChars. Ba mode prepare/publish/verify được kiểm thử độc lập với identity cố định.
- `build/test_openclaw_live_publish_retry.py`: trước retry kiểm tra trace đủ 3 lời gọi đều chỉ đọc, mở lại trang
  không thấy caption thử, đối chiếu SHA-256 staging. Dùng prepare thật đã đạt + native destination check mới,
  gọi publish thật; không giả kết quả prepare. Lượt sau sửa model có act/click nhưng lặp nút e34
  “Chia sẻ suy nghĩ...” không hiển thị; browser trả not-interactable. Không chọn file/caption hoặc bấm Đăng cuối.
  Đã dừng cây tiến trình riêng của QA sau đối chiếu PID/command, giữ checkpoint/traces; không dừng Ollama của chủ máy.
  `logs/openclaw-live-publish-retry-counters.txt`, `logs/openclaw-live-publish-retry-latest.json`.
- **AI tự đăng chưa đạt**. Không coi số test hợp đồng hoặc một bài do operator hoàn tất là bằng chứng AI tự đăng thành công.
- `build/facebook_publish_console.py`, `facebook_select_authorized_video.py`: hỗ trợ trực tiếp bằng CDP trong
  đúng browser profile đã đăng nhập. Kiểm tra actor Làm Tool, file đúng hash/dung lượng **147.127.841 byte**,
  chọn input media của composer (không phải ô bình luận), điền caption đã lưu, Công khai và các tùy chọn bổ sung tắt.
  Facebook chuyển video qua luồng Reels; giữ nội dung/biên tập hiện có, qua Tiếp và **bấm Đăng cuối một lần**.
  Bỏ qua gợi ý thêm nút WhatsApp, không đổi cài đặt tài khoản. Có phản hồi chia sẻ công khai và thông báo Reel hiển thị.
- Kết nối tool QA bị gián đoạn sau submit; process/browser/dữ liệu vẫn còn. Khi khôi phục chỉ đọc bài đã gửi,
  không đăng lại. Khoảng gián đoạn công cụ không được dùng làm số đo tốc độ sản phẩm.
- Tìm permalink mới từ tab Reels, không suy đoán ID từ thứ tự/thumbnail (trang còn nhiều Reel cũ).
  `build/verify_facebook_published_reel.py`: mở caption bằng Xem thêm, so nội dung sau chuẩn hóa whitespace,
  đúng URL/tên Fanpage/caption và video element. Sau đó SocialEngine.reconcile/status thật xác nhận **completed/100%**,
  error rỗng, receipt có `operator_assisted=true`. Không thực hiện thêm upload/post trong bước này.
  `logs/facebook-operator-publish/result.json`, `final-submit.json`, `published-reel-verified.png` (đã xem ảnh).
  Giữ bài cho chủ tài khoản tự xóa. Đóng browser/context do QA mở sau khi đối chiếu xong.
- `.venv/Scripts/python.exe -X utf8 -m pytest code/tests/test_openclaw_health.py code/tests/test_openclaw.py
  code/tests/test_social_retry.py code/tests/test_social_publishing.py code/tests/test_openclaw_setup.py -q --tb=short`:
  **98 đạt**, **12,27 giây**, exit **0** (`logs/openclaw-live-publish-tests.txt`).
  Lượt trước in passed nhưng Qt abort lúc thoát; đã giữ QApplication bằng session fixture và dọn DeferredDelete,
  rồi chạy lại với exit 0. Ruff check/format **199 file đạt**.

Giới hạn còn lại: chọn control hiển thị/phục hồi ref lỗi trên Facebook, độ trễ model local, đối chiếu URL chia sẻ
và kiểm chứng upload/publish tự động hoàn toàn. Chưa kiểm chứng tài khoản YouTube thật hoặc build product mới.

## Facebook đã đăng nhập — local 2026-12-07, chưa build

Chủ tài khoản yêu cầu test sau khi đăng nhập. Dùng đúng Fanpage đã lưu **Làm Tool**, profile riêng hiện có,
Qwen3.5:4b/Ollama và OpenClaw thật, không nhập lại cookie/token và không dùng fixture cho trang Facebook.

- `build/check_openclaw_facebook_readonly.py`: gọi đúng `OpenClawRuntime.run("prepare", account, {}, ...)`
  và `destination_ready` như UI. Không gọi `publish`, không chọn/copy/upload video, không tạo lịch mới.
- Lượt đầu: **277,84 giây**, 2 browser calls/0 lỗi; agent nói thành công nhưng final sai contract.
  Lượt hai: **347,20 giây**, 4 browser calls/1 lỗi tham số sau đó phục hồi; final là đoạn văn tiếng Anh
  "Account is ready...", không có JSON. Adapter giữ `openclaw.invalid_result`, không báo ready giả.
  Giữ các báo cáo lỗi gốc trong thư mục được tạo từng lượt dưới `logs/openclaw-facebook-readonly/`.
- Sửa prompt: mẫu JSON cụ thể có version số và request/action/đích phải giữ nguyên; mặc định blocked,
  chỉ đổi status/reason/post_url theo bằng chứng. Prepare chỉ đọc tabs + snapshot/text và trả kết quả,
  không yêu cầu evaluate/click/upload/publish. Không nới parser để chấp nhận đoạn văn hoặc suy ra đã đăng.
- Lượt chốt sau sửa: **ok=true**, `prepare/ready/none`, JSON đủ trường, version=1, request/action/đích
  qua validation sản phẩm, DOM match=true; **2 browser calls, 0 lỗi**, **265,11 giây**.
  `logs/openclaw-facebook-readonly-latest.json` trỏ tới thư mục kết quả; stdout QA ở
  `logs/openclaw-facebook-readonly-run3.txt`. Final envelope để chẩn đoán nằm trong `.private/`, không đưa vào Git/gói.
- Kiểm tra DOM riêng `build/check_openclaw_page_state.py`: trang complete, đúng tên đích,
  có Quản lý/Business Suite/Thông báo, không có input password/đường dẫn login/nút Đăng nhập.
  `logs/openclaw-facebook-dom-check.json`; chỉ lưu cờ UI, không lưu feed/cookie/mật khẩu.
  DOM vừa interactive trước agent chưa có tên trang là trạng thái loading, không diễn giải là đăng xuất.
- Cả ba lượt fingerprint file queue/accounts/sessions trước/sau không đổi; không tự retry lịch thật.
  Browser do QA mở được đóng khi xong; không xóa profile đăng nhập hoặc cookie.
- Hồi quy sau sửa:
  `.venv/Scripts/python.exe -m pytest code/tests/test_openclaw_health.py code/tests/test_openclaw.py
  code/tests/test_social_retry.py code/tests/test_social_publishing.py code/tests/test_openclaw_setup.py -q --tb=short`.
  **96 đạt**, exit code **0**, `logs/openclaw-facebook-contract-tests.txt`. Ruff check/format **199 file đạt**
  với các lệnh chuẩn của dự án.
  Lượt kiểm thử ban đầu in 96 passed nhưng Qt abort khi kết thúc tiến trình (0xC0000409);
  đã sửa teardown của test heartbeat để xóa dialog/controller và xử lý DeferredDelete sau thread-finished,
  rồi chạy lại toàn bộ 96 ca với exit code 0. Không coi lượt abort là bộ kiểm tra thành công.

Đạt luồng **kiểm tra nơi đăng chỉ đọc** trên một Fanpage thật, chưa đo/upload/publish video lên Facebook;
không kết luận toàn bộ đăng tự động ổn định từ phép thử này. Chỉ có một đích Facebook đã lưu nên chưa test
kênh YouTube thật. Thời gian trên là đo ở máy hiện tại, không phải ETA cho khách. Chưa build product.

## OpenClaw chờ 5% và model thật — local 2026-12-07, chưa build

- `.venv/Scripts/python.exe -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short
  -o faulthandler_timeout=60 --junitxml=logs/openclaw-live-status-regression.xml`:
  **884 đạt**, 300,72 giây, trước chốt native context/overlay. Log cùng tên `.txt`.
- Sau chốt: `.venv/Scripts/python.exe -m pytest code/tests/test_openclaw_health.py
  code/tests/test_openclaw.py code/tests/test_social_retry.py code/tests/test_social_publishing.py
  code/tests/test_openclaw_setup.py -q --tb=short`: **96 đạt**, 11,37 giây
  (`logs/openclaw-live-status-tests.txt`). Bao gồm metadata-only/cổng, service lỗi, thiếu model/tools,
  API ngoài không preflight trái phép, migration context không sửa config cũ, worker/heartbeat/UI VI/EN.
- `.venv/Scripts/python.exe -m ruff check code` và `-m ruff format --check code`: đạt, 199 file.
  `-m video_ai_studio --smoke-test --smoke-report logs/openclaw-live-status-source-smoke.json`: đạt,
  runtime cô lập, không gọi model/nền tảng trong smoke.
- `build/check_openclaw_context_config.py`: CLI thật validate overlay chứa native model params và
  toolSearch=false từ profile cũ thiếu params; giữ nguyên config gốc, không gọi model/browser/nền tảng.
  `logs/openclaw-context-config-latest.json`: đạt.
- `build/check_openclaw_live_status.py`: QThread và cửa sổ Windows thật, 5% ghi chuẩn bị,
  bước model_wait/thời gian/heartbeat đúng, VI/EN và 800×600. Đã xem ảnh VI; thời gian lùi trong QA
  là fixture để kiểm tra hiển thị, không phải đo tốc độ model. `logs/openclaw-live-status-native-latest.json`.
- `logs/openclaw-real-model-probe.json`: model Qwen3.5:4b local thật trả tool call giả chẩn đoán,
  17,52 giây. Không có nội dung/video của người dùng.
- `build/check_openclaw_real_agent.py`: Ollama + OpenClaw npm + Chromium thật, chỉ browser action=status
  trong profile cô lập, không đăng nhập/mở nền tảng/tải video/đăng bài. Terminal JSON thật ghi ok/status=ok,
  browser tool 1 lượt, 0 lỗi. Metadata HTTP xác nhận `think:false`, `num_ctx:32768`, `num_predict:4096`.
  Tổng `total_duration` hai lượt model **92,04 giây**; toàn QA khoảng 188,53 giây gồm khởi động/dọn CLI.
  Không dùng thời gian này làm ETA đăng video. Proxy QA chỉ bind loopback, chuyển tiếp tới Ollama thật,
  ghi tham số/số đếm/thời gian, không ghi prompt.
- Báo cáo `result.json` ban đầu của QA trên ghi false do tiến trình ghi terminal rồi thoát giữa hai lần poll;
  đã sửa QA đọc lại stdout sau vòng lặp. `build/verify_openclaw_real_agent_result.py` đối chiếu terminal JSON
  và metadata gốc, tạo `verified-result.json` riêng, giữ nguyên báo cáo cũ.
  Bằng chứng chốt: `logs/openclaw-real-agent-verified.json`, thư mục được trỏ tới chứa stdout/metadata gốc.

Máy phát triển có Ollama nghe 11435 thay vì endpoint profile OpenClaw cũ 11434; đã lưu profile OpenClaw
mới theo thực đo, không đổi cấu hình pipeline/global hoặc task thật. Không tự retry/post lịch người dùng.
Đây là kiểm chứng model/tool/browser, **chưa phải** kiểm chứng đăng Facebook/YouTube thực tế.

## Điều hướng OpenClaw khỏi about:blank — local 2026-12-07, chưa build

- `pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60
  --junitxml=logs/openclaw-navigation-regression.xml`: **878 đạt**, 232,19 giây.
- Sau chốt chờ document: `pytest code/tests/test_openclaw.py code/tests/test_social_retry.py
  code/tests/test_social_publishing.py code/tests/test_browser_startup.py -q --tb=short`: **85 đạt**
  (`logs/openclaw-navigation-tests.txt`). Bổ sung 3 ca lỗi điều hướng không gọi model,
  verify mở permalink hợp lệ trước model và hủy trước khi mở browser; case chuẩn bị kiểm tra thứ tự mở trang trước dispatch.
- Ruff check/format 197 file, pip check và source smoke `logs/openclaw-navigation-source-smoke.json` đạt.
- `build/check_openclaw_navigation.py`: Chromium thật, profile riêng trong thư mục QA, HTTP fixture chỉ bind loopback.
  Tab ban đầu about:blank được navigate và dùng lại đúng ID; URL/title document đúng, document đã tải,
  mở lại cùng URL không nhân tab; URL khác tạo/dùng tab khác và bring-to-front.
  `logs/openclaw-navigation-native.txt`, `logs/openclaw-navigation-native-latest.json`, `result.json` và
  `opened-page.png` trong thư mục kết quả. Đã xem ảnh. Lượt chốt ghi nhận foreground ở cả hai trang.
  Không dùng API/model hay truy cập Fanpage/tài khoản thật, không đăng bài.
- Khi chốt QA phát hiện acknowledgement mở tab có thể sớm hơn document; đã sửa production để chờ readyState.
  Khả năng quan sát foreground có thể thay đổi khi cửa sổ khác che Chrome; QA ghi nhận visibility riêng,
  không coi window occlusion của hệ điều hành là lỗi URL. Không ghi thành công từ những lần kiểm tra lỗi trước đó.

Đây là xác minh browser/component; chưa chứng minh model đọc/đăng thành công trên Facebook/YouTube.
Không tự chạy lại lịch thật khi kiểm tra, không thay phiên đăng nhập cá nhân. Chưa build product.

## Chạy lại lịch đăng OpenClaw — local 2026-12-06, chưa build

- `pytest code/tests UngdungQuanLyKey/tests -q --tb=short -o faulthandler_timeout=60
  --junitxml=logs/social-retry-regression.xml`: **874 đạt**, 168,90 giây.
  `logs/social-retry-regression.txt`, `.xml`.
- Sau chốt popup và URL: `pytest code/tests/test_social_retry.py code/tests/test_openclaw.py
  code/tests/test_social_publishing.py -q --tb=short`: **66 đạt**, 3,07 giây (`logs/social-retry-tests.txt`).
  7 ca mới: case cũ uncertain 5% chưa dispatch; hủy chuẩn bị/verify vẫn retry được;
  lệnh đã gửi yêu cầu xác nhận rõ ràng và giữ media/text; lỗi verify không biến thành retry không kiểm tra;
  UI retry an toàn/Quay lại/xác nhận; mở đúng URL đích bằng browser riêng và không gọi model.
- Ruff check/format 197 file, pip check đạt. Source smoke `logs/social-retry-source-smoke.json` đạt.
- `build/check_social_retry_ui.py`: Windows UI thật với publisher fixture, nút retry ở case 5% bật,
  actual QMessageBox cho lệnh chưa rõ, mặc định Quay lại, từ chối giữ uncertainty, xác nhận dùng cùng post.
  VI/EN tại chỗ và 800×600; đã xem popup, bổ sung nhãn nút Việt/Anh riêng thay Yes/No của hệ thống.
  `logs/social-retry-native.txt`, `logs/social-retry-native-latest.json`, `stopped-prepare-vi.png`,
  `confirm-No-vi.png`, `confirm-Yes-vi.png`, `retried-en-small.png` trong thư mục kết quả.
  Timer lịch được dừng; không model/network/platform requests, không thử đăng thật.

Đọc metadata tác vụ thật ở workspace xác nhận `uncertain`, 5%, lỗi interrupted, chưa remote/session marker;
chỉ đọc các cờ cần chẩn đoán, không ghi lại trạng thái hay chạy lịch thật. Case tái hiện/QA dùng thư mục riêng.

## Thư viện video hoàn thành — local 2026-12-06, chưa build

- `pytest code/tests/test_video_library.py code/tests/test_social_publishing.py
  code/tests/test_publishing.py code/tests/test_network_status.py -q --tb=short`: **58 đạt**
  (`logs/video-library-tests.txt`), gồm 7 ca mới: export mới nhất khi source mất, không fallback khi export mất,
  lọc completed/sắp xếp timestamp có timezone, download-only/đường dẫn ngoài job, hủy quét,
  UI tìm/đổi VI/EN/chọn không mở file browser, và file bị xóa sau quét.
- Ruff check/format **196 file**, pip check đạt. Không đổi dependency/lockfile.
- `build/check_video_library_ui.py`: giao diện Windows thật bấm nút Chọn video trong SocialDialog,
  mở thư viện, chọn export mới nhất, giữ nội dung cũ và reset consent, hoạt động offline, đổi VI/EN tại chỗ.
  `logs/video-library-native.txt`, `logs/video-library-native-latest.json`, `library-vi.png`, `library-en-small.png`
  trong thư mục result.json trỏ tới. Đã xem giao diện; sửa header giờ máy để đúng giờ hiển thị.
  Fixture là manifest/tệp không rỗng dùng kiểm tra chọn file, không phải kiểm tra giải mã/xuất video hoặc đăng bài.

## Cài đặt OpenClaw/model trong UI — local 2026-12-06, chưa build

- `.venv/Scripts/python.exe -X utf8 -u -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short
  -o faulthandler_timeout=60 --junitxml=logs/openclaw-setup-regression.xml`: **860 đạt**, 172,50 giây.
- Sau chốt snapshot model/key và điểm mở dialog: `pytest code/tests/test_openclaw_setup.py
  code/tests/test_openclaw.py code/tests/test_social_publishing.py code/tests/test_workflow_ui.py -q --tb=short`:
  **90 đạt**, 17,87 giây (`logs/openclaw-setup-focused.txt`). Có 20 ca mới: private config/key,
  giữ file ngoài, xóa/giữ key/đổi endpoint, không trộn key của lượt đang chạy, validate rollback,
  native Ollama/API tool call, không tự chuyển hướng key, offline, cài prefix riêng/hủy,
  UI VI/EN/key masked và điểm mở sau khi AI panel được QScrollArea reparent.
- Ruff check/format đạt, **193 file**; pip check không lỗi. Không thay dependencies/lockfile cho tính năng này.
- Source smoke `--smoke-test --smoke-report logs/openclaw-setup-source-smoke.json`: đạt,
  `openclaw_model_setup_ui/vi_en/no_requests=true`. Không cài gói, không gửi request model.
- `build/check_openclaw_setup.py`: Windows UI thật, bấm Lưu qua worker và CLI **2026.11.1** validate hai loại config;
  DPAPI thật và key không có dạng rõ trong JSON/ô nhập. Bấm Kiểm tra gửi HTTP tới fixture chỉ bind loopback:
  native `/api/chat` và compatible `/v1/chat/completions`; kết quả gọi công cụ đúng nonce.
  `logs/openclaw-setup-native.txt`, `logs/openclaw-setup-native-latest.json`, thư mục `result.json`,
  `ollama-vi.png` và `api-en-small.png`; đã xem hai ảnh. Không dùng model AI thật.
- `build/check_openclaw_exec_native.py` cập nhật dùng profile/key do UI storage quản lý:
  CLI thật nhận key qua environment, fixture xác nhận đúng Authorization; browser/dispatch_action đúng hồ sơ riêng,
  không lỗi, 2 request model. `logs/openclaw-setup-managed-exec.txt`, `logs/openclaw-exec-native-latest.json`
  có `managed_key_environment=true`. Đây là kiểm tra giao thức bằng fixture, không phải đăng thật.

Giới hạn: chưa chạy npm tải/cài lại gói thật, chưa kiểm tra Node thiếu trên máy sạch, chưa tải thêm model
hoặc thử bằng model/tài khoản người dùng. Bộ OpenClaw hiện có trên máy được dùng để kiểm tra config/protocol.
Không sửa cấu hình OpenClaw cá nhân và chưa build product. Nhánh installer dùng Node+argv npm và runner fixture.

## OpenClaw thay luồng API — local 2026-12-06, chưa build

- `.venv/Scripts/python.exe -X utf8 -u -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short
  -o faulthandler_timeout=60 --junitxml=logs/openclaw-regression-final.xml`: **840 đạt**, 245,12 giây.
  Gồm hồi quy cũ; những test API lịch sử dùng provider được inject, không chứng minh luồng OpenClaw.
- Sau chốt state ngắn và subprocess runner: `pytest code/tests/test_openclaw.py
  code/tests/test_social_publishing.py code/tests/test_publishing.py code/tests/test_network_status.py -q --tb=short`:
  **77 đạt**, 6,05 giây (`logs/openclaw-focused-final.txt`). Có thêm test child thật giữ handle sau terminal JSON,
  hủy subprocess, kiểm tra đích/receipt/evidence, timeout sau dispatch không đăng trùng và UI offline/VI/EN.
- `.venv/Scripts/python.exe -m ruff check code`, `ruff format --check code`: đạt, 190 file đã format.
  `pip check` đạt; `git diff --check` không có lỗi khoảng trắng (có thông báo chuẩn hóa CRLF của file cũ).
- `python -X utf8 -u -m video_ai_studio --smoke-test --smoke-report logs/openclaw-source-smoke.json`: đạt.
  Cờ `social_publish_openclaw`, UI/consent/VI/EN; kiểm tra cô lập, không gửi mạng/đăng bài.
- `build/check_openclaw_ui.py`: giao diện Windows thật, không còn ô developer, hướng dẫn hai tab,
  VI/EN đổi tại chỗ và bố cục 800×600. `logs/openclaw-ui-native/result.json`, `connections-vi.png`,
  `guide-vi.png`, `setup-en-small.png`, `connections-en-small.png`; đã xem ảnh VI sau chỉnh header.
- `build/check_openclaw_native.py`: CLI **2026.11.1**, config overlay được CLI validate,
  helper runtime uploads thật và Chromium/CDP loopback riêng hoạt động, không model/login/post.
  `logs/openclaw-native-latest.json`, `logs/openclaw-native-final-check.txt`.
- `build/check_openclaw_exec_native.py`: dùng **runner sản phẩm**, CLI OpenClaw thật và browser tool thật,
  model-protocol fixture HTTP chỉ bind 127.0.0.1. Hai request model, browser/dispatch_action không lỗi,
  đúng profile `video-ot`, terminal envelope `ok=true`.
  `logs/openclaw-exec-release-check.txt`, `logs/openclaw-exec-native-latest.json` và thư mục result.json nó trỏ tới.
  Đây là kiểm tra thành phần/giao thức, không dùng model AI thật, không mở Facebook để đăng nhập hoặc đăng bài.
- Các thử nghiệm trước đã gặp profile không được truyền, SQLite/state lồng sâu không hoàn tất và CLI giữ process
  sau JSON. Đã sửa bằng config browser trong state riêng, state tạm ngắn `vot-oc-*`, và kết thúc CLI tree của mình
  sau terminal envelope. Không dùng kết quả lỗi trước đó làm bằng chứng thành công.

Giới hạn: chưa có model OpenClaw của người dùng và tài khoản đăng bài được cho phép; chưa kiểm chứng upload,
giao diện chọn Page/kênh, nút đăng, permalink và hẹn giờ thật trên Facebook/YouTube. Xác minh DOM có thể cần người
dùng kiểm tra thủ công. Chưa có build product chứa thay đổi; không coi 840 hồi quy hay fixture là đã đăng thật.
Xem `54-openclaw-publishing.md`; phần API bên dưới là lịch sử.

## Đăng tự động Fanpage / YouTube — local 2026-12-06

- Hướng dẫn trong UI (bổ sung): 51 ca liên quan đạt trong 4,06 giây (`logs/social-guide-tests.txt`).
  Kiểm tra clipboard mã Apps Script thật, thiếu cấu hình không khởi chạy OAuth, đổi VI/EN tại chỗ,
  chặn mở link khi offline; đã xem giao diện native ba tab/800×600 và sao chép khi offline.
  `logs/social-guide-native/result.json`, `customer-vi.png`, `facebook-vi.png`, `youtube-vi.png`,
  `youtube-en-small.png`. Ruff check/format 187 file đạt. Spec có template Code.gs, mới kiểm tra cú pháp/
  nguồn asset, chưa build để xác minh template bên trong EXE/ZIP.
- `.venv/Scripts/python.exe -X utf8 -u -m pytest code/tests UngdungQuanLyKey/tests -vv
  -o faulthandler_timeout=60 --junitxml=logs/social-regression.xml`: **814 đạt**, không lỗi/bỏ qua, 170,18 giây.
- Sau chỉnh bố cục/nhãn và điều kiện chỉ chọn Fanpage: `pytest code/tests/test_social_publishing.py
  code/tests/test_publishing.py code/tests/test_network_status.py -q --tb=short`: **51 đạt**, 4,40 giây.
  Tổng 33 ca cho tính năng mới, gồm OAuth/PKCE/state, endpoint, DPAPI, mất receipt/checkpoint/restore,
  bất biến media, không đăng trùng, xác nhận gửi, backend offline/license, Qt worker/cancel và UI VI/EN.
- `node --test social-auth/tests/broker.test.cjs license-server/tests/server.test.cjs
  license-server/tests/admin.test.cjs license-server/tests/shared-trial.test.cjs`: **43 đạt**, không lỗi/bỏ qua.
  Có 6 ca broker mới: proof polling, chữ ký/expiry, chống callback replay, từ chối, ACK và không lộ secret.
- Ruff check/format **186 file**, pip check đạt. Source smoke `logs/social-source-smoke.json` có 5 cờ
  social mới đều true, cleanup hoàn tất. Không gửi video hay đăng nhập mạng trong diagnostics.
- `build/check_social_native.py`: giao diện Windows thật, đổi VI/EN tại chỗ, 800×600, video PyAV và
  DPAPI thật; tải/kiểm tra xử lý qua MockTransport, 100% có URL fixture. Ảnh và báo cáo:
  `logs/social-native/compose-vi.png`, `accounts-vi.png`, `queue-vi.png`, `queue-en-small.png`, `result.json`.
  Đã xem ảnh; sửa giới hạn chiều cao danh sách và nhãn cột tiêu đề để nút xác nhận/tiêu đề đọc được.
- Chưa dùng credentials thật, chưa triển khai Apps Script, chưa chứng minh upload/quyền/xét duyệt thật.
  Không coi kiểm tra packet/Qt là đăng end-to-end thật. Chưa build product mới. Xem `53-social-publishing.md`.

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

## Album Douyin và khung che/chữ — nguồn local 2026-12-05

- Link `v.douyin.com/ic8wwApd-tw/` và note ID `7551027449367366946`: tải/giải mã 6 ảnh và nhạc thật,
  native UI VI/EN ghép MP4 720×956, 34,933333 giây/1.048 frame, MAE giữa khung hình và ảnh tương ứng
  2,03–3,15/255; âm thanh tương quan 0,99854 với nguồn PCM. Qt đọc audio và nạp frame đúng kích thước.
- Sửa nguồn ảnh ưu tiên display `url_list` trước `download_url_list` có `-water:`: ảnh đầu thật đã
  được kiểm tra không có dòng ID của biến thể download. Không đoán/sửa URL, chỉ dùng nguồn đã cung cấp.
- Video nguồn có dấu của lượt cũ được giữ SHA, xuất khung trắng/chữ Unicode mới lên MP4 và 6 PNG,
  kiểm tra pixel và UI kéo/đổi VI/EN. `logs/douyin-cover-native/`, `logs/douyin-album-native-ui/`.
- 780 hồi quy đạt trong 150,58 giây, 20 ca chốt đạt trong 9,93 giây; Ruff check/format 177 file,
  pip check đạt. Chưa build product/máy sạch, chưa kiểm tra chuyển động Live Photo hoặc Telegram thật.
  Chi tiết: `51-douyin-albums.md`, `52-editable-cover.md`. Không commit/phân phối media tham chiếu.

## Nền phụ đề tự co giãn — nguồn local 2026-12-05

- PP-OCRv4 detector thật qua ONNX Runtime CPU; không gọi Ollama, không gửi frame ra mạng.
  Thử câu gốc dài/câu dịch ngắn, thu nền ở câu kế tiếp, nhiều dòng, khoảng không cue và giữ logo.
  Trim/crop/fit và dừng/tiếp tục chunk đều xuất MP4 thật; nguồn không bị thay đổi.
- Đoạn nguồn chữ Trung sẵn trên máy xuất 7,7 giây, 720×960; dò khung xem trước nhận bbox
  `[194, 841, 528, 879]`. Đã xem ảnh trước/sau và cửa sổ VI/EN 800×600.
  Artifact nằm ở `logs/adaptive-cover-native/`, không commit clip/ảnh thật.
- 736 hồi quy đạt trong 168,52 giây; sau chốt trạng thái VI/EN, 53 ca nền/vị trí/editor đạt
  trong 30,77 giây. Ruff check/format 169 file và pip check đạt. Dữ liệu đóng gói có YAML/model OCR;
  chưa build product hoặc thử EXE mới trên máy sạch. Xem `50-adaptive-subtitle-cover.md`.

## Mẫu bình luận đọc theo Shorts — nguồn local 2026-12-05

- Đã tải bản xem 80 giây của video tham chiếu `rSvAGiLaoic` vào logs, đối chiếu frame và tiếng.
  Không commit/phân phối clip/ảnh tham chiếu cùng sản phẩm.
- 38 ca tập trung (20 cũ + 18 mới) đạt; Ruff check/format 167 file đạt.
- Lượt chốt **720 đạt**, 0 lỗi/bỏ qua, 146,86 giây:
  `.venv/Scripts/python.exe -X utf8 -u -m pytest code/tests UngdungQuanLyKey/tests -vv
  -o faulthandler_timeout=60 --junitxml=logs/comment-layout-regression.xml`. Pip check đạt.
- Qwen 3.5 4B thật lọc hai thẻ bình luận tự viết, loại tên/thời gian/tương tác/ảnh đính kèm;
  Windows TTS nữ tiếng Anh tạo clip 7,242643 giây, giữ hero, chuyển thẻ ngắn/dài và intro.
- Native UI VI/EN tại chỗ, vùng riêng và 800×600: `logs/comment-layout-native/ui-result.json`.
- Thử thêm thẻ tiếng Việt: bỏ tên/thời gian/lượt thích, giữ đúng "2 ngày" thuộc nội dung câu;
  `logs/comment-layout-native/body-vi.json`, `logs/comment-layout-body-vi.txt`. Không tạo giọng online.
- Báo cáo `logs/comment-layout-regression.txt` / `.xml`, native model `logs/comment-layout-native-run.txt`,
  `logs/comment-layout-native/result.json` và video `job/revisions/`. Không gọi Edge online thật.
  Chất lượng lọc/OCR chỉ có phép thử nhỏ; vẫn cần người dùng rà lời đọc. Chưa build product.

## Tạo video từ ảnh — nguồn local 2026-12-05

- **702 hồi quy đạt**, 0 lỗi/bỏ qua, 144,39 giây; gồm 20 ca `code/tests/test_image_video.py`.
  Lệnh `.venv/Scripts/python.exe -X utf8 -u -m pytest code/tests UngdungQuanLyKey/tests -vv
  -o faulthandler_timeout=60 --junitxml=logs/image-video-final-regression.xml`.
  Báo cáo `logs/image-video-final-regression.txt` / `.xml`; Ruff check/format 166 file và pip check đạt.
- FFmpeg/pixels/audio thật: nền và ảnh gốc tồn tại ở cả hai scene và khoảng nghỉ, ảnh đọc
  hiện/ẩn theo độ dài WAV, time/SRT/schedule, hủy/resume và cache bị hỏng, giọng khác,
  giữ revision cũ; cổng bản quyền và local-only OCR. Native Qt có kéo/VI/EN/modeless/đóng worker.
- Native UI 1180×930 và 800×600, không player/task error; `logs/image-video-smoke/ui-result.json`.
- Qwen 3.5 4B thực báo vision, nhận đúng hai ảnh tự viết Việt/Anh, dịch sang Anh;
  giọng nữ Windows tiếng Anh tạo video 11,70931 giây. `logs/image-video-local-smoke.txt`,
  `logs/image-video-smoke/result.json` và MP4 trong `job/revisions/`.
- Không gọi Edge online thật, không gửi ảnh/chữ mẫu ra Internet. Không khẳng định chất lượng
  OCR đa ngôn ngữ ngoài mẫu rõ đã thử. `Pillow==13.0.0` thêm có pin, pip check đạt;
  faster-whisper/PyAV giữ nguyên. Chưa build/cập nhật product. Xem `48-images-to-video.md`.

## Edit video — nguồn local 2026-12-05

- Ruff check và format 159 file đạt; 17 ca `code/tests/test_video_editor.py` đạt.
- Lượt chốt `.venv/Scripts/python.exe -u -m pytest code/tests UngdungQuanLyKey/tests -vv
  -o faulthandler_timeout=60 --junitxml=logs/video-editor-final-regression.xml`: **682 đạt**, 0 lỗi,
  0 bỏ qua, 379,57 giây. Các chỉnh sửa playback cuối cùng đã có trong lượt này.
- FFmpeg thật: hình ba màu để xác nhận thứ tự cắt, thời lượng/video/audio, nhiều đoạn ngắn không
  dồn đệm AAC, video không tiếng, hủy và dùng lại cut đã lưu. Pipeline/queue thật, ASR/dịch fixture
  không được gọi khi xuất; kiểm tra draft/restart, manual caption từ download và hash revision cũ.
- Qt native: nguồn người dùng 720×960/22 cue có hình, không player error; chuyển ngôn ngữ tại chỗ,
  đóng giải phóng media; phát cuối video nối đầu và xác nhận khung hình của cả hai đoạn.
- Báo cáo: `logs/video-editor-native.json`, `logs/video-editor-playback.json`,
  `logs/video-editor-final-regression.txt` / `.xml`. Chi tiết và phạm vi: `47-video-editor.md`.
- Không build/đổi product 0.5.10; không sửa cấu hình/Key/bot, không gửi nội dung online trong ca editor.

## Kiểm tra product 0.5.10 — 2026-12-05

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


## Telegram trả tiêu đề/hashtag — source sau 0.5.9, 2026-12-05

665 Python hồi quy đạt (`logs/telegram-post-regression.txt`, `.json`), sau guard revision/Event.wait chạy lại
88 ca liên quan đạt; Ruff 155 file và pip check đạt. Pipeline/Qt/FFmpeg/MP4 thật, model/Telegram fixture;
payload HTTP JSON, clipboard/UTF-16, retry chữ không upload video, restart/uncertain/migration và polling song song đã kiểm tra.
Qwen 3.5 4B thật sinh đề xuất cho phụ đề mẫu; `logs/telegram-post-local-ai.json` dùng lại cache thật đó và
API giả lập để kiểm tra tin chữ/nút copy, không gọi Telegram hay dùng Token khách. Chưa build lại;
chưa xác minh thao tác nút bằng tài khoản thật. Xem `46-telegram-post-text.md`.

## Kiểm tra product 0.5.9 — 2026-12-05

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


## Tên tác vụ và phiên Khám phá — source sau 0.5.8, 2026-12-04

646 Python hồi quy đạt, Ruff check/format 152 file và pip check đạt.
Windows UI xác minh tên Tác vụ/Lịch sử, Việt/Anh tại chỗ; Chromium thật với 8 DOM fixture
và cookie thử nghiệm giữ qua restart. Trang công khai mới: Douyin xác minh, Rednote chưa đăng nhập.
Chưa dùng tài khoản thật để kiểm chứng sau đăng nhập, chưa build lại; xem `45-task-names-and-platform-login.md`.
Kiểm tra tập trung có timeout gửi lại Telegram chưa rõ nguyên nhân, chạy riêng/có theo dõi exception đạt;
không coi đã sửa lỗi riêng đó. Log hồi quy: `logs/discovery-login-regression.txt` và `.json`.

## Kiểm tra product 0.5.8 — 2026-12-04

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


## Kiểm tra product 0.5.7 — 2026-12-04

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


## Kiểm tra product 0.5.6 — 2026-12-04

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

## Tìm ngầm trên nền tảng — 2026-12-04

- Full Python hai app: `logs/platform-browser-regression-verified.txt`, **571 đạt / 111,29 giây**;
  `.json` đi kèm ghi process exit 0. 85 ca liên quan trong `logs/platform-browser-focused-final.txt` đạt.
  Lượt `platform-browser-regression-final.txt` không hoàn tất, không tính đạt.
- `logs/platform-browser-native.json`: Chromium headless thật đọc DOM của bốn fixture riêng,
  kiểm tra hủy và cổng đóng trước 100%; YouTube live ghi riêng, không nhầm với fixture.
- `logs/platform-browser-ui-native.json`: Qt Windows → Worker → YouTube thật → ba link trong bảng,
  không tab ngoài, progress 100 và cổng đã đóng. Ảnh Việt/Anh trong folder của report đã xem.
- `logs/platform-page-inspection.json`: Douyin captcha, Rednote hạn chế IP/mã 300012,
  TikTok lỗi dịch vụ. Có xử lý riêng và đóng session, chưa xác minh lấy kết quả live ba nguồn đó.
- Các ca mới kiểm tra thành công/partial, hủy/offline/lỗi luôn cleanup, không báo 100 nếu port còn mở,
  DOM cũ trước điều hướng, đăng nhập/xác minh/hạn chế/lỗi dịch vụ, bảng nội bộ và giữ 100% sau hoàn tất.
- Ruff check/format 137 file đạt; không đổi dependency hoặc product 0.5.5, chưa build mới.
  Hướng dẫn/giới hạn: `42-platform-background.md`.

## Sửa tìm kiếm theo từ khóa/ngôn ngữ — 2026-12-04

- Full Python hai app lượt chốt: `logs/search-keywords-regression-release.txt`, 554 đạt / 147,19 giây.
  Lượt trước `logs/search-keywords-regression.txt` có 551 ca đạt.
- Sau bổ sung trả bản dịch về UI trước request và giữ khi lỗi mạng: `logs/search-keywords-focused.txt`,
  66 ca đạt. Có hồi quy video MỸ MỸ so với mỹ phẩm phấn nền; tìm ngôn ngữ được dịch riêng với hiển thị;
  tìm đủ ba ngôn ngữ, chia lượt kết quả, cache cũ không bị xóa, vô hiệu bản dịch cũ, mở native đúng phrase.
- `logs/search-keywords-native.json`: Qwen 3.5 4B thật dịch Việt/Anh/Trung, lượt cuối 21,69 giây;
  cache thực trong ảnh sau lọc còn 0 video/1 bị loại; hash file cache giữ nguyên.
  Qt Windows VI/EN, response success dùng fixture có nhãn TEST DATA, không phải bằng chứng tìm live.
- Đã bắt và sửa deadlock Qt tại QWidget.show/QComboBox polish khi worker destructor chờ GIL,
  log `search-keywords-qt-deadlock.txt`. Worker trả affinity về UI sau task trước deleteLater;
  `logs/search-keywords-lifecycle-tests.txt`: 82 ca đạt. Lượt `…-regression-final.txt` bị treo trước sửa
  đã dừng và không tính đạt. Báo cáo chạy lặp `logs/search-keywords-worker-repeats.json`.
- Ruff check/format 135 file đạt. Không đổi dependency, cấu hình, Key hay product 0.5.5; chưa build mới.

## Source sau 0.5.5 — nội dung đăng và khám phá (2026-12-04)

- `.venv/Scripts/python.exe -X utf8 -X faulthandler -m pytest code/tests UngdungQuanLyKey/tests -q`:
  526 đạt, 117,22 giây, `logs/content-features-regression-final.txt`.
- Thêm nhánh Brave HTTP 422/token không hợp lệ và ba ca bảo vệ provider:
  `.venv/Scripts/python.exe -m pytest code/tests/test_content_research.py -q`: 44 đạt sau kiểm tra ngôn ngữ từ khóa,
  `logs/content-tests-focused-final.txt`. Có kiểm tra sửa chưa xuất, transcript revision, clip,
  đủ các phần video dài, không ghi đè bài soạn, chống URL giả, partial search, consent, offline,
  từ chối model remote/cloud, DPAPI thật Windows, cache/thư viện/CSV, chuyển link sang tác vụ mới,
  dịch tiêu đề theo nhóm giữ đúng ID, VI/EN và chờ thread dừng khi đóng.
- Ruff check/format 132 file và pip check đạt. Không đổi dependency/lock hoặc EXE hiện có.
- Model thật `qwen3.5:4b`: ba phương án từ lời thoại tự tạo; `logs/content-features-native.json`.
  `logs/content-ai-research-native.json` ghi riêng mở rộng từ khóa Trung/Anh, dịch tiêu đề/giải thích.
  Chất lượng nội dung phải được người dùng đọc lại; không coi schema đạt là chất lượng được chứng nhận.
- Qt Windows: `logs/content-ui-final.json`, ảnh trong thư mục nêu trong report; đã xem VI/EN,
  nút Khám phá cạnh Tác vụ, nền ảnh, nút áp dụng và kết quả mẫu ghi DỮ LIỆU KIỂM THỬ.
- Thử tìm công khai thực: Bing không có link phù hợp, Google chặn xác minh. Giao diện hiển thị
  trạng thái này, không tạo video thay thế. Brave thật với token cố ý sai trả HTTP 422
  `SUBSCRIPTION_TOKEN_INVALID`, đã kiểm tra thông báo riêng. Chưa có key hợp lệ để kiểm chứng
  success live đa nền tảng hoặc bảng trend tự động. Response success được kiểm tra bằng fixture.
- Chưa đóng gói source mới; product 0.5.5 bên dưới là bản trước hai tính năng.
  Hướng dẫn/giới hạn ở `41-content-and-discovery.md`.

## Product 0.5.5 — 2026-12-04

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


### Kiểm tra bản chốt và tương thích khi nâng cấp

Build cuối `rebuild-0.5.5-20261204-120455` dùng kết quả 486 Python
(`logs/release-tests-0.5.5-shutdown-final.txt`) và 37 API. Bốn lượt EXE:
candidate, bản portable chính, chạy lặp và bản giải nén từ ZIP đều thoát mã 0,
`diagnostic_cleanup_complete = true`; khởi động profile mới đều hiện nhập Key,
chưa mở màn hình chính. File `…-validate.txt`, `…-validate-canonical.txt`,
`…-validate-repeat.txt`, `…-validate-archive.txt` cùng prefix build chứa kết quả.

Đã sửa thời điểm dọn Qt: chờ worker dừng trước khi hủy cửa sổ kiểm tra và đánh dấu
đang đóng để sự kiện mất mạng không tạo worker cache mới. Ba lượt kiểm tra source
sau sửa cũng thoát mã 0. Lượt build trung gian `…-114252` từng lỗi lúc đóng Qt;
không dùng lượt đó để bàn giao. ZIP `…-113008.zip` là bản trước sửa tương thích
checkpoint, đã bị thay thế; bản gửi khách chỉ dùng đường dẫn ở đầu tài liệu.

Hai ca hồi quy giữ đoạn xuất cũ khi vị trí mặc định 100%; thay vị trí vẫn tạo
revision mới. Đối chiếu module ASS từ EXE 0.5.4 đã sao lưu: 18 tổ hợp kích thước,
chế độ và độ mờ cho kết quả mặc định giống từng byte (`logs/legacy-caption-layout-0.5.5.json`).
SHA-256, CRC toàn bộ ZIP 519 file và EXE/alias đã đối chiếu lại sau đóng gói.

## Lịch sử kiểm tra source trước khi build: di chuyển phụ đề — 2026-12-04

- `.venv/Scripts/python.exe -X faulthandler -m pytest code/tests UngdungQuanLyKey/tests -q`:
  483 đạt (112,27 giây), `logs/caption-position-final-tests.txt`. Lượt trước 480 đạt trước khi thêm
  preview crop/fit/clip-start; không dùng lượt đó thay cho lượt cuối.
- `.venv/Scripts/python.exe -m pytest code/tests/test_caption_position.py -q`: 18 đạt,
  `logs/caption-position-tests.txt`; chạy lại sau khi test editor chuyển QSettings sang profile tạm riêng.
  Ruff check/format code 123 file đạt.
- Pixel FFmpeg thật: chữ/nền ở 0/50/100%, không để nền kéo dài tới đáy sau khi di chuyển,
  nền tắt khi cue hết, opacity 0 vẫn chuyển chữ, output crop 9:16 và chiều cao band chung.
  Schema cũ mặc định dưới; draft/manifest giữ vị trí, xuất revision mới không thêm lần ASR.
- `.venv/Scripts/python.exe -X utf8 -X faulthandler build/verify_caption_position.py` đạt:
  Qt platform Windows, chuột native kéo đến 30%, slider đồng bộ, VI/EN giữ widget,
  FFmpeg xuất MP4 960×540 thật từ video tổng hợp. Ảnh preview và frame xuất đã xem;
  JSON config root/portable giữ SHA trước–sau.
- Báo cáo `logs/caption-position-native.json`, ảnh
  `build/caption-position-native-b2c5eb7a/position-vi.png`, `position-en.png`, `export-frame.png`.
  Preview minh họa câu mẫu, không cam kết trùng pixel mọi font/codec/câu dài; áp dụng toàn video,
  chưa có keyframe/vị trí từng câu. Chi tiết `40-caption-position.md`. Chưa build EXE/ZIP.

## Source sau 0.5.4: phiên bản driver/Ollama — 2026-12-04, chưa build

- `.venv/Scripts/python.exe -X faulthandler -m pytest code/tests UngdungQuanLyKey/tests -q`:
  465 đạt (110,68 giây), `logs/driver-versions-full-tests.txt`.
- 39 ca driver/manager/hardware đạt riêng. Sau sửa cuộn general tab và kiểm tra nhãn không bị cắt,
  66 ca driver/hardware/theme/background/AI acceleration đạt (14,39 giây),
  `logs/driver-versions-ui-regression.txt`. Ruff check/format code 122 file đạt.
- `.venv/Scripts/python.exe -X utf8 -X faulthandler build/verify_driver_versions.py` đạt:
  metadata Windows thật Intel Iris Xe/0 CUDA/driver NVIDIA chưa đọc được; mô phỏng GTX 1080
  driver 560.94 → cảnh báo 570.00, VI/EN cùng widget, link offline khóa, 582.78 chỉ đạt ngưỡng tài liệu
  và vẫn nhắc kiểm tra model. SHA config root/portable trước–sau giữ nguyên.
- NVAPI ABI được test qua CFUNCTYPE callback, cân bằng Initialize/Unload, lỗi/thiếu DLL/hủy trả đúng.
  Chưa có NVIDIA thật để xác minh phiên bản display driver qua NVAPI; không tuyên bố driver khách đã sửa.
- `logs/driver-versions-native.json`, ảnh `build/driver-versions-native-6074ca22/general-vi.png`
  và `model-vi.png`; chi tiết `39-driver-versions.md`. Chưa build EXE/ZIP.

## Source sau 0.5.4: Ollama CUDA/PTX — 2026-12-03, chưa build

- `.venv/Scripts/python.exe -X faulthandler -m pytest code/tests UngdungQuanLyKey/tests -q`:
  444 đạt (103,69 giây), `logs/ollama-toolchain-full-tests.txt`.
- 24 ca dịch/manager/dịch-giọng đạt riêng: `logs/ollama-toolchain-tests.txt`.
  HTTP local trả lỗi runner/PTX, kiểm tra không retry/đổi device, cùng chẩn đoán lúc nạp model.
- Ruff check/format code 121 file đạt. Không đổi dependency, cấu hình hoặc driver máy phát triển/khách.
- `.venv/Scripts/python.exe -X utf8 -X faulthandler build/verify_ollama_toolchain_ui.py` đạt:
  UI Windows hướng dẫn driver/lưu kết quả, VI/EN tại chỗ; ảnh lỗi mô phỏng
  `build/ollama-toolchain-ui-19fc64aa/toolchain-vi.png` đã xem, nhãn đủ chiều cao.
- Lỗi thật từ ảnh khách đối chiếu issue Ollama #19485; không gọi HTTP giả/UI giả là tái hiện CUDA thật.
  Chưa biết driver/Ollama của khách, chưa xác minh khách khắc phục và chưa build.
  Chi tiết `38-ollama-cuda-toolchain.md`, `logs/ollama-toolchain-ui.json`.

## Source sau 0.5.4: ASR chờ lâu — 2026-12-03, chưa build

- `.venv/Scripts/python.exe -X faulthandler -m pytest code/tests UngdungQuanLyKey/tests -q`:
  438 đạt (111,73 giây), `logs/asr-activity-tests.txt`. Sau chỉnh nhịp heartbeat cuối, chạy lại
  42 ca ASR/thiết bị/tiến độ đạt; ruff check/format code 121 file đạt.
- `.venv/Scripts/python.exe -X utf8 -X faulthandler build/verify_asr_activity.py`:
  Whisper base cache CPU thật, mẫu tiếng Anh tự tạo bằng Windows TTS offline. Dừng sau câu đầu
  (4,00 giây gồm nạp model), giữ checkpoint và tiếp tục cpu/int8→cpu/auto (2,41 giây gồm nạp lại),
  1→4 câu, checkpoint v2 hoàn tất. Số đo mẫu ngắn, không suy ra tốc độ large-v3/video khách.
- UI Windows: trạng thái 49% mô phỏng chờ 15 giây, số câu/mốc đã lưu, ETA trở về đang ước tính;
  VI/EN đổi tại chỗ, ảnh `build/asr-activity-native-a03b6dac/asr-wait-vi.png` đã xem.
- Báo cáo `logs/asr-activity-native.json`. CPU/GPU chuyển checkpoint và chờ SDK dùng mô phỏng có chặn
  bằng Event; không gọi đó là inference GPU thật. Chưa có NVIDIA trên máy này, chưa tái hiện treo máy khách.
  Giới hạn và hướng dẫn ở `37-asr-waiting.md`; EXE/ZIP 0.5.4 hiện chưa chứa sửa đổi này.

## Product 0.5.4 — 2026-12-03

Bản mới nhất **0.5.4**, build `rebuild-0.5.4-20261203-213308` (2026-12-03, giờ Việt Nam).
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



## Product 0.5.3 — 2026-12-03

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

Report: `logs/rebuild-0.5.3-20261203-125807-smoke.json`, `-canonical-smoke.json`, `-repeat-smoke.json`
và các report `-native.json` cùng build id. Không dùng Key/profile thật để thử kích hoạt.
Windows TTS mẫu 9 nhóm trùng chỉ tổng hợp một lần rồi ghép WAV 18 giây; không phải dịch model thật.


## Tự đọc cấu hình / đề xuất model — 2026-12-03, chưa build

- `.venv/Scripts/python.exe -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short`:
  **394 passed in 130.23s**, `logs/hardware-advice-verified-tests.txt`.
- `.venv/Scripts/python.exe -m ruff check code` và `-m ruff format --check code`: đạt, 116 file.
- 13 ca mới: phân cỡ CPU/RAM/VRAM, CUDA thiếu thư viện/type, VRAM không rõ/nhiều GPU,
  driver API chỉ đọc metadata, tự kiểm tra ở General trong worker, giữ lựa chọn và config tới khi áp dụng/lưu,
  model custom, readonly/offline và đổi VI/EN giữ widget. Không đọc hardware qua URL Ollama.
- Test theme đã cập nhật cho tính năng tự đọc: đợi worker, snapshot ổn định giữa host palette,
  dọn dialog bằng deferred delete trước khi QApplication thoát; giữ exit code/phase/faulthandler.
  Các lượt regression đầu phát hiện harness teardown lỗi; lượt cuối đầy đủ ở trên đạt, không bỏ qua test.
- `.venv/Scripts/python.exe build/validate_hardware_advice_20261203.py`: native Windows/offline,
  nhận i7-1185G7/8 luồng/31,7 GiB/Iris Xe, đề xuất cpu/int8 + base + qwen3.5:4b;
  tự kiểm tra một lần trong worker, không tự thay model, áp dụng chưa lưu không đổi config gốc.
  General/Translation/Whisper chụp VI/EN; đã xem General/Whisper VI và Translation EN.
- `logs/hardware-advice-native-20261203.json`, ảnh `build/hardware-advice-native-add925c7/`.
  **Chưa có NVIDIA để xác minh native VRAM/CUDA hoặc benchmark các đề xuất.**
  Không tải model, không đổi dependency hoặc build/publish sản phẩm; EXE/ZIP vẫn 0.5.2.
  Chi tiết `35-hardware-recommendations.md`.

## Hoàn thiện browser/CUDA — 2026-12-03, source chưa build

- `.venv/Scripts/python.exe -m pytest code/tests UngdungQuanLyKey/tests -q --tb=short`:
  **381 passed in 126.50s**, `logs/browser-cuda-full-tests.txt`.
- `.venv/Scripts/python.exe -m ruff check code`: đạt.
- `.venv/Scripts/python.exe -m ruff format --check code`: đạt, 113 file.
- `.venv/Scripts/python.exe build/validate_browser_cuda_20261203.py`: native Chrome/Edge
  khởi động bằng profile mới, cổng CDP localhost sẵn sàng, đóng phiên QA; Douyin metadata đúng ID
  trong 4,66 giây. Không kiểm tra tải MP4 trọn vẹn ở lượt này.
- UI Windows thật: kiểm tra phần cứng trong worker, hướng dẫn CUDA mở được khi readonly,
  giữ widget/đổi VI/EN tại chỗ, link khóa offline. Ảnh VI đã xem:
  `build/browser-cuda-native-6750e472/settings-vi.png`; EN cùng thư mục.
- Browser default/registry/App Paths/đường dẫn Unicode/Cốc Cốc/failover/handoff/hủy/lỗi Deno/TEMP;
  CUDA load/inference eager/lazy/missing DLL/driver/VRAM/lỗi khác được kiểm tra mô phỏng.
- **Chưa có Cốc Cốc/NVIDIA trên máy này; chưa kiểm chứng native hai nhánh đó hoặc máy khách.**
  Không đổi dependencies/config/Key, không sửa Google. EXE/ZIP vẫn 0.5.2.
  Báo cáo `logs/browser-cuda-native-20261203.json`; chi tiết `24-douyin-download.md`, `31-ai-device-runtime.md`.

## Shared trial / owner 1.2.0 — 2026-12-02

351 Python đạt trong 106,10 giây, 37 API đạt; ruff check/format code + UngdungQuanLyKey đạt 125 file.
API chạy Code.gs thật trong mock Google, test 45 máy, expiry/status/proof/paid binding và tính tương thích
client JWT hiện có. EXE quản lý 1.2.0 candidate/canonical đã smoke VI/EN 9 cột + form shared, 0 network request;
6 module + Code.gs/assets khớp source, private settings giữ nguyên byte. Ảnh editor đã xem.
`logs/shared-trial-owner-release.json`, `logs/shared-trial-full-tests.txt`, `logs/shared-trial-api-tests.txt`.
Đọc live quản trị: API v3; không ghi dữ liệu Google, cần owner deploy v4. Chi tiết `34-shared-trial-key.md`.

## Phát hành 0.5.2 — 2026-12-02

Bản mới nhất **0.5.2**, build `rebuild-0.5.2-20261202-150139` (2026-12-02, giờ Việt Nam).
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

Build dùng `build.ps1` và `code/requirements-windows.lock.txt`, không nâng dependency.
Regression 327 ca source đã đạt trước yêu cầu đóng gói, không chạy lại khi chỉ đổi phiên bản và bổ sung
diagnostics; bản đóng gói kiểm tra chính diagnostics mới bằng Windows TTS thật, profile trống và license guard.
25 API chạy lại đạt; 52 module (thêm services.translation, services.translation_speech) khớp source.
Giới hạn: Edge và model dịch dùng test kiểm soát; không gửi phụ đề thật online, không đo CUDA NVIDIA.


## Tối ưu giọng và chẩn đoán tốc độ — source 2026-12-02, chưa build

327 test Python đạt trong 181,99 giây (`logs/speech-speed-full-tests.txt`), focused 51 ca đạt;
ruff check/format 111 file. Windows Zira thật: 8 câu mẫu giống nhau từ 8 lần tổng hợp/37,93 giây
xuống 1 lần/4,83 giây. Decoder WAV 195,98 → 29,06 ms, MP3 177,35 → 16,87 ms, trung vị 8 lượt.
Đây là đo từng phần, không phải tăng tốc toàn video; không dùng nội dung khách hoặc gọi online.
`logs/speech-speed-native.json`, `logs/speech-speed-runtime-diagnosis.json`; các hạn chế waveform,
phép đo và log tác vụ tại [33-speech-speed.md](33-speech-speed.md). Không đổi dependency/config cá nhân.

## Dịch và tạo giọng song song — source 2026-12-02, chưa build

`python -m pytest code/tests`: **320 passed in 118.61s**, `logs/translation-speech-full-tests.txt`.
Ruff check/format đạt, 110 file. Có 8 ca mới về chạy chồng công việc, cache khi xuất, cắt đoạn,
chồng timestamp, tiếp tục sau lỗi, hủy khi queue đầy và giới hạn tài nguyên dùng chung.
FFmpeg/MP4 thật, provider AI/TTS kiểm thử giả; chưa đo tăng tốc trên video/model thật của khách.
Xem [32-translation-speech.md](32-translation-speech.md).

Thử offline bằng Windows SAPI/Microsoft Zira thật: 9 nhóm câu tự viết → WAV PCM 18 giây,
không gọi tổng hợp thêm khi ghép. TTS bắt đầu trước khi nhóm dịch tiếp theo hoàn tất; provider dịch
kiểm soát bằng Event, không phải inference model thật. Lượt thử 29,73 giây, không suy ra mức tăng tốc
trên video khách. Báo cáo `logs/translation-speech-native.json`, artifact
`build/translation-speech-4bce21d4/narration.wav`. Không gọi online hoặc dùng nội dung khách.

## Phát hành 0.5.1 — 2026-12-02

Bản mới nhất **0.5.1**, build `rebuild-0.5.1-20261202-122242` (2026-12-02, giờ Việt Nam).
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

Lệnh: `python -m pytest code/tests`, `node --test license-server/tests/*.test.cjs`,
`python -m ruff check code`, `python -m ruff format --check code`, `build.ps1` với lock Windows.
Lượt đầu 311 đạt/1 lỗi do API giả trả quá nhanh trước assertion trạng thái đang chờ;
nhóm mạng chạy riêng 13 đạt. Đã sửa test điều khiển phản hồi bằng Event, không đổi logic bản quyền,
rồi chạy lại toàn bộ: 312 đạt (`logs/rebuild-latest-tests.txt`). Giữ log đầu tại `logs/rebuild-051-first-tests.txt`.
Smoke bổ sung kiểm tra dialog readonly, khóa Save/thiết bị/nạp model, vẫn cho kiểm tra phần cứng.
Không gọi smoke để cấp quyền xử lý video hoặc bỏ qua bản quyền.

### Bằng chứng triển khai source trước phát hành

## Cài đặt khi tác vụ chạy và CPU/GPU — kiểm chứng source trước build

311 regression đạt trong 195,34 giây (`logs/ai-runtime-full-tests.txt`); sau hoàn thiện nhãn/Win32/VRAM,
13 focused đạt (`logs/ai-runtime-focused-tests.txt`), lint/format 108 file đạt.
Máy Iris Xe, CTranslate2 4.9.1/0 CUDA. Whisper base **auto/auto thật**, mẫu tiếng Anh tự tạo offline,
nhận dạng 2 câu, thiết bị thực **cpu/int8_float32**, đã ghi runtime vào log.
`logs/ai-acceleration-native.json`; UI readonly khi tác vụ active, phần cứng thật, widget VI/EN tại chỗ,
save/load bị chặn, screenshot đã xem `build/ai-acceleration-65690851/settings-vi.png`.
Kiểm thử CUDA chọn thiết bị/lỗi thư viện dùng giả lập, **chưa inference GPU NVIDIA thật**.
Lượt kiểm chứng source này không sửa config cá nhân; sau đó đã build product 0.5.1 như ghi ở trên. Chi tiết: [31-ai-device-runtime.md](31-ai-device-runtime.md).
## Build lại sản phẩm mới nhất — 2026-12-02

Build ID `rebuild-0.5.0-20261202-093658`, source vẫn 0.5.0; không sửa runtime/dependency.

- `.venv/Scripts/python.exe -m pytest code/tests -q`: **304 passed in 193.60s**;
  `logs/rebuild-latest-tests.txt`.
- Ruff check/format: đạt, 106 file; API JavaScript **25 pass/0 fail**,
  `logs/rebuild-latest-api-tests.txt`.
- Build qua `build.ps1` dùng lockfile, tạo candidate mới riêng:
  `dist/release-20261202-093737-591a54/VideoAIStudio`.
- 49 module PYZ khớp source, helper JS/ảnh/Deno/native runtime và license policy bật được xác minh.
  Smoke decoder/FFmpeg/Deno/Whisper base cache/giọng Windows/theme/QR và native license gate
  đều đạt ở candidate rồi bản cập nhật tại chỗ, với profile QA trống.
- EXE chính/alias cùng SHA-256
  `d71995ab5a8d0c461ae6c995516c4fea96a01c3af1b044d82852b2a28cf92b17`;
  cấu hình/output/cache/draft giữ nguyên. Không kích hoạt lại Key thật.
- ZIP `dist/Video.O.T-0.5.0-Windows-x64-20261202-093658.zip`: **519 file, 252.330.861 byte**,
  CRC/nội dung/hash EXE và loại trừ dữ liệu cá nhân đạt; SHA-256
  `af8ec2bee8e9e2d04bf7a60679d4a184331e47234a18828a7bc1e612d93c5f04`.
- Báo cáo tổng `logs/latest-product-rebuild.json`, `dist/LATEST_PRODUCT.json`;
  các log chi tiết có prefix build ID. Bản ZIP trước được giữ nguyên.
- Không chạy lại tải Internet 8 link trong đợt build này; các kiểm chứng live Douyin ở mốc
  0.5.0 bên dưới vẫn là bằng chứng lịch sử. Chưa thử máy khách sạch/Google activation thật.

## Phát hành 0.5.0 — 2026-12-02

- `pytest code/tests`: **304 passed in 88.77s**; `logs/release-tests-0.5.0.txt`.
- `node --test license-server/tests/admin.test.cjs license-server/tests/server.test.cjs`:
  **25 pass/0 fail**, `logs/release-api-tests-0.5.0.txt`. Ruff check/format đạt, 106 file.
- Provider Douyin mới: Python quản lý Edge/Chrome/profile tạm, Deno hỗ trợ CDP với quyền loopback
  duy nhất, dữ liệu theo ID → yt-dlp. Unit test identity/cache/đổi chữ ký/CDN cookie scope/cancel/worker/offline đạt.
  Đã nhận diện thêm CDN `zjcdn.com` từ phiên khách thật; không lấy nhầm clip loading/ảnh/DASH rời.
- Source UI download-only thật: video `7713999914830183906`, 14,333 giây/720×1280, đủ MP4,
  không nút cookie, VI/EN screenshot đã xem, hủy phiên trình duyệt thật đạt.
  `logs/douyin-ui-0.5.0.json`; profile QA không dùng Key/cookie cá nhân.
- Matrix sau build: **8/8 provider tích hợp tải MP4 hoàn tất**, khớp ID/duration, cả hình/tiếng
  đầu/giữa/cuối đạt. Harness chạy source provider khớp bytecode PYZ, dùng đúng Deno và JS trong
  candidate, không Node.js: `logs/douyin-release-0.5.0.json`. Đây là kiểm tra provider với tài nguyên
  đóng gói; kiểm tra UI source và EXE license gate là các ca riêng. Không suy ra đã kích hoạt/online
  toàn pipeline bản EXE bằng Key khách. Lượt chậm nhất ~205 giây do CDN, không cam kết thời gian tải.
- `build.ps1` build bằng lockfile, không đổi av18.1.1/faster-whisper1.2.1. Candidate:
  `dist/release-20261202-004250-475088/VideoAIStudio`. 49 module trong PYZ khớp source;
  helper JS/bg/logo/QR đúng byte, license policy bật, không private signing key.
- Smoke candidate và canonical đạt: theme/QR/bg, decoder/FFmpeg/Deno, Whisper base cache,
  Windows voice offline thật; native startup bằng profile trống dừng ở cửa sổ bản quyền.
  `logs/packaged-smoke-0.5.0.json`, `logs/packaged-smoke-canonical-0.5.0.json`,
  `logs/native-license-startup-0.5.0.json`, `logs/native-license-canonical-0.5.0.json`.
- EXE chính/alias đã cập nhật, hash `13855e8bbc47baee5f2d5a757c2230bbbfe27ce9d8b50114b7aee40c976b33a5`.
  Giữ cấu hình/output/cache/draft, metadata cũ chuyển sang backup. ZIP sạch 519 file/252.332.499 byte,
  hash `e2dacf95736830f57654173d5c21217df0c75b8e322c8b59bbee4454d77644a1`;
  `logs/customer-archive-0.5.0.json`.
- Chưa thử máy khách sạch, tự đăng nhập/xác minh, Key Google thật, giọng/dịch thật toàn clip khách dài.

## Tìm link Douyin trên web và thử phiên khách — 2026-12-02

8 ID mới, gồm ẩm thực/du lịch/mèo/hướng dẫn, mỗi link chạy profile Edge mới không login,
không nhập cookie cá nhân: **8/8 tải MP4**, tổng **97.995.083 byte**, 12,6–273,483 giây,
ngang/dọc/720p/1080p. Khớp metadata ID + duration + bytes, tính SHA-256 từng file.
Audit PyAV seek rồi decode tiến tới đầu/giữa/gần cuối: **8/8 cả hình và tiếng đạt**, sai số dưới 1 giây.
Report đầy đủ `logs/douyin-search-20261202.json`; lệnh runner/audit và link nguồn/artifact
trong [24-douyin-download.md](24-douyin-download.md). Các browser QA riêng đã đóng.

Không sửa runtime/dependency/EXE, không chạy lại suite hồi quy của app cho đợt QA này.
Prototype chưa tích hợp vào app, chưa đo tỷ lệ trên mọi link/mạng/máy hoặc link cần xác minh.

## Tải công khai không tài khoản — thử thực tế 2026-12-01

TikTok `7575908204576705799`: provider hiện tại tải 6.827.952 byte/141,572 giây/1024×576,
giải mã hình/tiếng được; không nhập cookie, `logs/public-download-live.json`.

Douyin `7694206162778017058`: provider hiện tại vẫn lỗi cookie. Prototype Edge profile mới,
giữ link Jingxuan/modal gốc, đọc metadata khớp ID và tải MP4 **256.556.160 byte/2221,733 giây/2518×1080**.
PyAV giải mã video/audio đầu, giữa (~1110 giây), cuối (~2219 giây) đạt, đã xem frame đầu.
`logs/douyin-guest-verified.json`; artifact `build/guest-browser-f4699c5a/douyin-guest.mp4`.
Không login, không nhập cookie/history của chủ máy, không gọi dịch vụ tải hộ.
Chỉ prototype QA, **chưa tích hợp vào app/chưa build**, không chạy lại suite cho thay đổi tài liệu;
không suy ra mọi link/IP hoặc máy khách đều chạy được. Chi tiết tại `24-douyin-download.md`.

## Lưu và tiếp tục sau khi đóng — source 2026-12-01

- `.venv/Scripts/python.exe -m pytest code/tests`: **290 passed in 88.36s**,
  `logs/resume-full-tests.txt`; gồm 12 ca checkpoint mới và một ca UI mở lịch sử của edit dở.
- Ruff check/format: đạt, **103 file**; `git diff --check` không có lỗi whitespace.
- Tiến trình Python QA riêng bị terminate sau chunk đầu và sau khi queue ghi %: khôi phục
  cùng mốc, chỉ render hai chunk còn lại, không gọi lại ASR/TTS hoàn tất, đọc được MP4 6 giây.
  Các provider ASR/dịch/TTS của ca này là giả; FFmpeg/decoder và tiến trình Qt là thật.
- `build/check_native_asr_resume.py`: Whisper base CPU/int8 thật, offline; mẫu tiếng Anh tự tạo
  32 giây, lưu câu đầu tại 1.32 giây, hủy rồi nạp model mới tiếp tục; 2 câu cuối cùng giữ nguyên
  tiền tố đã lưu. `logs/native-asr-resume.json`; không dùng video khách hoặc dịch vụ TTS online.
- `build/check_resume_ui.py`: edit khôi phục 73%, sidebar/progress/Tác vụ cùng số, Chạy tiếp
  khả dụng ở VI/EN. Đã xem screenshot `build/resume-ui-84681d65/main-vi.png`, `tasks-vi.png`;
  report `logs/resume-ui.json`.
- Không build. SHA-256 `dist/VideoAIStudio/Video.O.T.exe` vẫn
  `30b584bf55ea7654765c49836ade7879128ed32e6be58fd5a3091a2fc61955c0`.
- Chưa benchmark video khách 30 phút, mọi codec/VFR và mất điện đúng lúc filesystem commit.
  Cơ chế và ranh giới chạy lại: [30-resume-checkpoints.md](30-resume-checkpoints.md).

## Nút Tác vụ mới — source 2026-12-01

Nút cạnh Tác vụ dùng luồng reset hiện có: history/result → nguồn trống, giữ bản nháp
khi mở lại, job chạy nền tiếp tục và có thể thêm video thứ hai. Kiểm chứng trong
`test_workflow_ui.py`, `test_job_queue.py`; report `logs/new-task-button-tests.txt`.
Đổi VI/EN giữ widget và Ctrl+N; screenshot source 1240×820 ở
`build/new-task-button-qa/main-vi.png` và `main-en.png` xác minh đúng vị trí header.
Ruff check/format đạt; chưa build binary mới, product 0.4.5 giữ nguyên.

## Source ưu tiên 2–4–6 — 2026-12-01, chưa build

Full regression 277 Python test đạt (139,59 giây), ruff check/format (99 file) đạt.
Report `logs/batch-voices-clips-final-tests.txt`. Sau tinh chỉnh form cuộn/tooltip và timing
download-only đã chạy lại 20 ca ở `logs/batch-voices-clips-ui-final-tests.txt`.
FFmpeg/PyAV thật xác minh duration, pixel crop, 3 tỉ lệ cả dải phụ đề, track mềm/audio,
SRT đổi mốc, giữ source và rollback. Batch xác nhận không tự download, kiểm tra worker,
nguồn lỗi/duplicate, snapshot, cancel/offline; phân vai cache/PCM và draft/manifest cũ/mới.
Đã tạo WAV hai giọng Windows nam/nữ tiếng Anh thật, 6 giây, không request online;
`logs/batch-voices-clips-local-qa.json`, screenshot VI/EN `build/batch-voices-clips-qa/`.
Chưa benchmark nhiều video AI thật hoặc giọng Việt nhiều nhân vật; chưa build binary mới.
Xem [29-batch-voices-clips.md](29-batch-voices-clips.md).

## Product 0.4.5 — build 2026-12-01

257 Python test đạt (81,35 giây), 25 API test đạt; ruff check/format (93 file), pip check,
diff check đạt. Root `build.ps1` dùng lock hiện tại, candidate mới riêng:
`dist/release-20261201-150034-e36710/VideoAIStudio`, exit 0.
39 module PYZ khớp source, PE 0.4.5/7 icon sizes, MSVC runtime 14.51.36247.0.
Logo/bg/QR đóng gói nguyên byte từ ảnh gốc. Smoke đạt fixed_app_theme,
dialog_background_artwork, support_registration_qr và application_version=0.4.5;
Whisper base cache, giọng Windows offline, PyAV decoder, FFmpeg/Deno và wizard/queue đạt.
Native candidate/canonical mở bản quyền bằng profile mới, không mở MainWindow trước activation,
đóng exit 0. Cập nhật EXE chính/alias và `_internal`/tài liệu, giữ config/output/draft/model.
Không thử Google activation bằng Key thật, không gửi phụ đề khách lên dịch vụ tạo giọng.

Report: `logs/theme-release-tests-0.4.5.txt`, `logs/theme-release-api-tests-0.4.5.txt`,
`logs/build-0.4.5.log`, `logs/packaged-smoke-0.4.5.json`,
`logs/native-license-startup-0.4.5.json`, `logs/native-license-canonical-0.4.5.json`,
`logs/publish-0.4.5.log`, `dist/VideoAIStudio/BUILD_INFO.json`.
EXE SHA256: `30b584bf55ea7654765c49836ade7879128ed32e6be58fd5a3091a2fc61955c0`.
ZIP khách dùng whitelist program files, không lấy cache/output/config/model ở candidate;
manifest tại `logs/customer-archive-0.4.5.json`. Chưa thử trực tiếp trên máy khách hoặc ký số.

## Bổ sung 2026-12-01 — Theme và ảnh nền toàn ứng dụng, chỉ source

257 Python test đạt (159,67 giây), ruff check/format (93 file) đạt. Report
`logs/fixed-theme-local-regression.txt`. Probe palette dùng process Qt riêng,
mô phỏng sáng/tối/tương phản, kiểm tra ảnh trước/sau thay palette lúc chạy;
thêm kiểm chứng màn hình chính, cuộn xuống Whisper/voice/progress, popup combo
và byte logo/bg/QR. Đã xem screenshot Cài đặt AI, nền chính, nhập Key và QR gốc.
Probe mở rộng màn hình chính/phần cuộn chạy riêng sau regression: 4 ca đạt, 21,40 giây,
report `logs/fixed-theme-palette-probes.txt`; không đổi implementation sau regression.
`qr.png` đã có, được copy nguyên byte sang `assets/support-qr.png` (427.293 byte);
`bg.png` và asset cùng 1.555.372 byte. Không build/cập nhật binary hoặc cấu hình thật,
chưa kiểm tra trên máy khách và chưa quét Zalo bằng điện thoại.
Xem [28-fixed-theme.md](28-fixed-theme.md).

## Bổ sung 2026-12-01 — Hỗ trợ/Đăng ký, chỉ source local

`.venv/Scripts/python.exe -m pytest code/tests` đạt **253 test** (66,19 giây),
gồm 7 ca mới cho cửa sổ liên hệ, offline/chưa Key, không gọi license/ghi Key,
giữ toàn ảnh raster, đổi ngôn ngữ và phiên bản local/bundled. Ruff check đạt;
ruff format --check đạt (91 file). Report `logs/support-local-regression.txt`.
Đã xem screenshot source màn hình chính, nhập Key và cửa sổ liên hệ VI/EN trong
`build/support-local-check/`, dùng cấu hình và license service giả riêng, không ghi cấu hình thật.
Chưa có file QR gốc nên chỉ xác minh raster tổng hợp và trạng thái thiếu ảnh,
**chưa xác minh quét mã Zalo thật**. Chưa build/chạy smoke product, EXE hiện tại giữ nguyên.
Xem [27-support-registration.md](27-support-registration.md).

## Bổ sung 2026-12-01 — 0.4.4 link RedNote đầy đủ

246 test Python đạt (57,84 giây), 25 test Apps Script đạt; ruff check/format (89 file), pip check/diff check đạt.
18 ca mới kiểm tra raw query/token giả/fragment, host/cổng/userinfo, route probe/download giữ URL gốc,
network/cancel và không nạp cookie Douyin. Selector yt-dlp thật xác minh portrait 720/480, best và website khác;
HTTP Range server local chứng minh file partial của biểu diễn cũ được khởi động lại, không trộn byte.
`logs/rednote-share-final-tests-0.4.4.txt`, `logs/rednote-share-api-tests-0.4.4.txt`.

Đã tải thật link chia sẻ user có ID 6b065cbc000000002a024fb4: bản gốc 649.217.986 byte/1440×2560,
283,469002 giây, và qua normalize từ chính URL RedNote nguyên bản bản 720 là 231.724.783 byte/720×1280,
283,469206 giây. Mỗi file đọc được frame hình và frame tiếng bằng PyAV. Không đăng nhập/đọc browser cookie,
không request license/Google hoặc chạy ASR/dịch/TTS. Report bỏ query thật: `logs/rednote-share-live-20261201.json`;
file tải và token/metadata thật được ignore trong cache/.private. Không đưa token vào tests/docs/release.
Chi tiết và giới hạn: [26-rednote-share.md](26-rednote-share.md).
EXE 0.4.4 đã build bằng root `build.ps1`/lock hiện tại (exit 0), cập nhật chính và alias;
35 module PYZ khớp source, MSVC 14.51.36247.0. Smoke chuẩn hóa link giữ token giả,
bộ đếm/sắp xếp/nền/nhạc, decoder/FFmpeg/Deno, Whisper base cache và Windows voice thật đạt.
Native startup profile mới ở candidate và canonical đều vào cửa sổ bản quyền, không mở main trước activation.
Config giữ nguyên, không sửa output/draft/Key. Reports `logs/packaged-smoke-0.4.4.json`,
`logs/native-license-canonical-0.4.4.json`, `logs/validate-0.4.4.txt`, `logs/publish-0.4.4.log`.

## Bổ sung 2026-12-01 — tải RedNote/Xiaohongshu thật, không đổi mã sản phẩm

User cung cấp `https://ww.rednote.com/discovery/item/6a1ace270000000035033e2c`.
`ww.rednote.com` lỗi DNS; đổi sang `www.rednote.com` bị chuyển tới trang đăng nhập mà extractor generic
không hỗ trợ. Cùng ID tại `https://www.xiaohongshu.com/discovery/item/6a1ace270000000035033e2c`
được nhận bằng XiaoHongShu extractor của yt-dlp 2026.11.23 đang cài.

Đã dùng đúng `YtDlpDownloader.probe/download` của source 0.4.3 để tải video thật, không cookie trình duyệt,
không request bản quyền/Google hay gọi model. PyAV giải mã được frame hình và frame tiếng.
Artifact `cache/rednote-check-10b69e2f/source.mp4`: 44.821.386 byte, 1080×1920, 40,843991 giây, 1 audio stream.
Chọn quality 480 trong diagnostic nhưng nguồn có định dạng khả dụng 1080, bộ tải dùng fallback hiện có.
JSON bằng chứng: `logs/rednote-live-download-20261201.json`; script QA: `build/check_rednote_download.py`.
Không thay đổi source/dependency hoặc build lại; artifact/cache/log không đưa lên Git.
Đây là kiểm chứng một video, không bảo đảm tất cả bài RedNote (bài ảnh/riêng tư/login/token hết hạn).
Chưa tự chuẩn hóa hostname RedNote: dùng link Xiaohongshu đầy đủ, giữ nguyên query chia sẻ khi có.

## Bổ sung 2026-12-01 — 0.4.3 Tác vụ mới nhất trước

`python -m pytest code/tests -q`: **228 passed**, 123,74 giây; 3 ca mới `test_task_sort.py`.
25 test Apps Script đạt; ruff check/format (88 file), pip check và diff check đạt.
Kiểm tra thứ tự UTC độc lập FIFO/ưu tiên, ngày tạo khi restore, ngày lỗi/cùng timestamp,
khóa kéo thả ở chế độ thời gian; chọn chế độ ưu tiên vẫn kéo thả quyết định thứ tự chạy thật.
Đổi ngôn ngữ/refresh giữ selection theo ID. Bộ đếm 0.4.2 vẫn qua toàn bộ regression.
UI VI/EN/Mới nhất/Ưu tiên đã xem bằng dữ liệu giả: `logs/task-sort-*-0.4.3.png`.
Logs: `logs/task-sort-final-tests-0.4.3.txt`, `logs/task-sort-api-tests-0.4.3.txt`.
EXE chính/alias 0.4.3 đã build/cập nhật; 35 module PYZ khớp source, MSVC 14.51.36247.0.
Smoke bộ đếm và sắp xếp mặc định, FFmpeg/PyAV/Deno, Whisper base cache, Windows voice đạt.
Lượt tổng hợp đầu vượt 120 giây ở phần giọng; tách basic/speech/model đều đạt rồi chạy lại tổng hợp
với giới hạn 300 giây đạt. Native startup candidate đạt; lượt kiểm tra bản chính đầu không thấy cửa sổ
trong 20 giây (process còn chạy), thử lại với giới hạn 60 giây đạt, không mở main khi chưa kích hoạt.
Các giới hạn này là thời gian chờ của QA, chưa phải benchmark tốc độ khởi động/giọng trên máy sạch.
Reports: `logs/packaged-smoke-0.4.3.json`, `logs/split-smoke-*-0.4.3.json`,
`logs/validate-retry-0.4.3.txt`, `logs/native-license-canonical-0.4.3.json`, `logs/publish-0.4.3.log`.
Root `build.ps1` dùng lock hiện tại, exit 0 khi gọi từ helper Python thu stdout/stderr trực tiếp.
Config giữ nguyên từng byte; chỉ cập nhật EXE/alias/_internal/tài liệu portable/BUILD_INFO,
không chép cache kiểm thử sang bản chính hoặc sửa output/draft/cấu hình Key.

## Bổ sung 2026-12-01 — 0.4.2 đồng hồ/phần trăm/ETA

`python -m pytest code/tests -q`: **225 passed**, 327,36 giây; 10 ca mới trong `test_step_progress.py`.
`node --test license-server/tests/server.test.cjs license-server/tests/admin.test.cjs`: **25 passed**.
`ruff check code`, `ruff format --check code` (87 file), `pip check`, `git diff --check`: đạt.
Đã kiểm tra clock/ETA bằng đồng hồ giả, chờ tài nguyên bằng thread thật, tick Qt/chuyển job/VI–EN/pause,
giữ thời gian hoàn tất và reset đồng hồ khi re-export. FFmpeg/video tổng hợp thật có tiến độ giữa chừng,
hủy được; pipeline giả giọng + FFmpeg thật kiểm tra % gộp tăng, manifest/MP4 đã commit trước 100%.
Hai stub gây lỗi có kiểm soát trong test burn/mux được cập nhật nhận `on_progress`; các kiểm tra
giữ revision/source khi lỗi vẫn giữ nguyên và đạt. Ảnh VI/EN + 960×700 ở `logs/step-progress-*-0.4.2.png`.
Report tests `logs/step-progress-final-tests-0.4.2.txt`, `logs/step-progress-api-tests-0.4.2.txt`.
Chưa đo độ chính xác ETA với video khách dài/nhiều loại máy. Xem [25-step-progress.md](25-step-progress.md).
EXE 0.4.2 đã build/kiểm tra/cập nhật chính và alias, 35 module PYZ khớp source; MSVC 14.51.36247.0.
Smoke bộ đếm, FFmpeg/PyAV/Deno, Whisper base cache, Windows voice và native startup gate profile mới đạt.
Config/output/cache/draft được giữ. Reports `logs/packaged-smoke-0.4.2.json`, `logs/native-license-canonical-0.4.2.json`.

## Bổ sung 2026-12-01 — 0.4.1 Douyin

`python -m pytest code/tests -q`: **215 passed**, 65,02 giây; gồm 23 ca mới Douyin.
`node --test license-server/tests/server.test.cjs license-server/tests/admin.test.cjs`: **25 passed**.
`ruff check code`, `ruff format --check code` (84 file), `pip check`, `git diff --check`: đạt.
Kiểm tra UI VI/EN và lỗi cookie bằng worker thật; ảnh `logs/douyin-ui-{vi,en}-0.4.1.png`.
Probe thật link Jingxuan được chuyển sang video 7694206162778017058, trả `douyin.cookies_required`;
`logs/douyin-live-probe-0.4.1.json`. Không dùng cookie trình duyệt hoặc thông tin tài khoản thật,
chưa tải được MP4 Douyin. Cookie/test download trong unit test là dữ liệu giả;
regression server HTTP/FFmpeg dùng media local tự tạo. Chi tiết: [24-douyin-download.md](24-douyin-download.md).
EXE chính/alias 0.4.1 đã build/cập nhật, giữ config/output/cache/draft. 32 module PYZ khớp source;
MSVC 14.51.36247.0. Smoke menu Douyin, nền phụ đề/nhạc, Whisper base cache, Windows voice,
FFmpeg/PyAV/Deno và startup gate profile mới đạt; không kích hoạt Key thật.
Report: `logs/packaged-smoke-0.4.1.json`, `logs/native-license-startup-0.4.1.json`, `logs/publish-0.4.1.log`.
PyInstaller và tạo hướng dẫn portable hoàn tất; PowerShell wrapper trả mã 1 khi chuyển stderr native vào log.
Kết luận bản build dựa trên kiểm tra artifact/PYZ/metadata và chạy EXE độc lập, không dựa vào mã thoát wrapper.

## Bổ sung 2026-12-01 — 0.4.0 nền phụ đề và nhạc nền

209 test Python đạt (49,91 giây), 25 test Apps Script đạt; lint/format và pip check đạt.
15 ca mới trong `test_caption_music.py` xác minh pixels video thật và PCM/spectrum, thời lượng/trộn/loop/trim,
SRT/track mềm, manifest/draft, giữ revision/source khi lỗi và UI VI/EN/worker nghe nhạc offline.
Ảnh UI tại `logs/caption-appearance-vi-0.4.0.png`, `logs/background-music-vi-0.4.0.png` và hai bản tiếng Anh.
EXE 0.4.0 đã build/cập nhật; 31 module PYZ khớp source, native runtime MSVC 14.51.36247.0.
Smoke hai màn hình mới/Whisper base cache/giọng Windows/decoder/FFmpeg/Deno và startup gate bằng profile mới đạt;
giữ config, Key và dữ liệu cũ. `logs/packaged-smoke-0.4.0.json`, `logs/native-license-startup-0.4.0.json`.
Media kiểm thử do chương trình tự tạo; không gửi video, nhạc hoặc phụ đề khách tới dịch vụ online.
Chưa nghiệm thu mọi codec hoặc máy Windows sạch khác.

## Bổ sung 2026-12-01 — bản đóng gói 0.3.3

187 test Python đạt (106,48 giây), 25 test Apps Script đạt; ruff check/format (80 file) và pip check đạt.
Hai lỗi hàng đợi đã sửa: đóng hẳn hủy edit/export cả queued/running, resume trong lúc cleanup giữ đúng thứ tự;
3 ca regression mới qua worker Qt thật giữ manifest/revision/checkpoint, không tải lại source.
EXE chính/alias 0.3.3 đã cập nhật, dữ liệu cũ giữ nguyên. Đối chiếu 26 module PYZ với source, nền PNG và metadata;
MSVC giữ 14.51.36247.0. Smoke EXE đạt Key bắt buộc, ảnh nền/hàng đợi/catalog, decoder, Whisper base cache,
giọng Windows, FFmpeg và Deno. Khởi động thường bằng profile mới hiện Bản quyền trước MainWindow, thoát mã 0.
Báo cáo: `logs/packaged-smoke-0.3.3.json`, `logs/native-license-startup-0.3.3.json`, `dist/VideoAIStudio/BUILD_INFO.json`.
QA dùng profile tạm; không thay binding Key thật. Chưa nghiệm thu nhiều video với toàn bộ model thật hoặc Windows sạch khác.

## Bổ sung 0.3.2 — chế độ offline

`python -X utf8 -m pytest code/tests UngdungQuanLyKey/tests -q`: **114 passed**, 34,97 giây.
`node --test license-server/tests/server.test.cjs license-server/tests/admin.test.cjs`: **25 passed**.
Ruff check/format và pip check đạt. Gồm 13 test mạng mới, kiểm tra hủy tác vụ và tránh đảo thứ tự lock
giữa chính sách mạng với kết quả bản quyền; UI/provider đều chặn khi offline, nối lại phải xác thực.
Whisper base cache thật chạy decoder/VAD offline; monitor Windows + HEAD HTTPS thật xác định online.
EXE 0.3.2 chính/alias đã cập nhật, kiểm tra 16 module PYZ khớp source và runtime MSVC không bị hạ phiên bản.
Smoke decoder/model cache/Windows voice/FFmpeg/Deno và mở EXE bình thường qua cửa sổ bản quyền đều đạt.
Chưa ngắt card mạng thật, chưa kích hoạt Key Google thật hoặc thử trên Windows sạch khác.
Chi tiết và báo cáo tại [21-offline-network.md](21-offline-network.md); các số đo lịch sử bên dưới được giữ lại.

## Môi trường

Windows x64; Intel Core i7-1185G7, 4 core/8 thread; RAM khoảng 32 GB;
Intel Iris Xe, không sử dụng CUDA cho ASR/LLM. Python 3.12.4, PySide6 6.12.0.
faster-whisper 1.2.1, PyAV **18.1.1**, Ollama model **qwen3.5:4b** đã có trên máy.
Toàn bộ 55 distribution của môi trường được chốt trong `code/requirements-windows.lock.txt`.

## Test tự động

`python -X utf8 -m pytest code/tests -q`: **36 passed**.

- Parser/config, URL, finite timestamp, SRT rounding/Unicode và schema/ID dịch.
- Mode tải/phụ đề gốc/dịch; preflight lỗi không tải nội dung; cancellation không báo thành công.
- UI tự mở tùy chọn, stale probe, sidebar, đổi VI/EN giữ dữ liệu, thêm dòng và bản nháp mở lại.
- Mở history trong lúc link khác còn đang được nhận diện không bị kết quả probe cũ đẩy ngược về options.
- HTTP download, DASH video/audio tách riêng và merge, xuất MP4/mov_text, tái xuất sau sửa.
- Revision cũ được giữ nếu xuất hoặc commit manifest thất bại.
- Resume dùng lại video/transcript/translation, không gọi lại các model đã xong.
- HTTP Ollama kiểm soát: retry/schema/ID, hủy request đang chờ trong dưới 2 giây của test local.
- Decoder faster-whisper thực sự đọc WAV tổng hợp; test này không cần tải model.

## Lỗi tương thích đã tìm và sửa

Chạy model thật phát hiện faster-whisper 1.2.1 truyền `metadata_errors` vào `av.open`,
trong khi PyAV 19 đã bỏ đối số đó. Project ràng buộc `av>=14,<19`, lock phiên bản 18.1.1,
thêm regression test decoder. Không sửa trực tiếp thư viện trong `.venv`.
Tham chiếu upstream: [faster-whisper issue 1589](https://github.com/SYSTRAN/faster-whisper/issues/1589).

Preview tải media khi người dùng bấm Phát/tìm đoạn; player được dừng/nhả source khi đóng.
Fixture UI giải phóng widget trên main thread; suite và thử UI có media thật đều đạt sau thay đổi.

## Whisper và Ollama thật, không dùng provider giả

Clip 18,56 giây được tự tạo từ giọng đọc Windows SAPI và nền màu, không phải giọng người thu trực tiếp.
Nội dung bốn câu giới thiệu ứng dụng, phụ đề tiếng Việt, chỉnh nội dung và giữ video gốc.
Whisper base CPU/int8 tự nhận dạng tiếng Anh; Qwen3.5 4B dịch; FFmpeg xuất MP4.

| Lần thử | Tải/nạp | ASR | Dịch | MP4 |
| --- | ---: | ---: | ---: | ---: |
| File local, backend | 0,002 s | 6,977 s | 37,384 s | 1,449 s |
| URL HTTP local, backend | 0,579 s | 6,645 s | 33,564 s | 1,041 s |
| URL HTTP local, UI thật | 0,492 s | 6,253 s | 17,165 s | 1,155 s |

Các số đo là từng lần chạy trên máy này, khác tình trạng cache/model; không phải SLA hoặc benchmark tổng quát.
Bốn câu transcript/bản dịch được đọc đối chiếu với nội dung mẫu. Chưa đo WER trên tập giọng nói tự nhiên.

UI thật đã: paste URL → options → worker/model thật → hoàn thành → player nhận frame hợp lệ,
duration 18.560 ms → tìm đoạn 4 giây/caption đúng → sửa câu đầu → xuất lại → mở lại từ history → đổi VI/EN.
Playback kiểm tra ở chế độ offscreen và tắt tiếng để không phát âm thanh trong phiên phát triển.

Artifact trên máy (không commit):

- `cache/validation-real/ui-report.json`: số đo/frame và job đã thử.
- `cache/validation-real/editor-vi.png`, `editor-en.png`: ảnh UI với kết quả AI thật.
- `output/c2d54eadccac47e693200774bb740e68/`: job UI, video gốc, checkpoint và các revision.

## YouTube thật

Đã nhận diện video [Big Buck Bunny — Blender](https://www.youtube.com/watch?v=YE7VzlLtp-4),
tải với lựa chọn 480p và ghép luồng thành MKV: 49.155.254 byte, duration 596,544 giây,
một video stream 480p và một audio stream. Dùng yt-dlp 2026.11.23 và Deno 2.9.8.
Video trên kênh tác giả công bố Creative Commons Attribution; chỉ dùng để kiểm tra tải/ghép, không dùng làm clip ASR.

`cache/validation-real/youtube-download.json` lưu kết quả. Link test cũ `BaW_jenozKc` báo không còn sẵn có;
đã dùng nguồn đang truy cập được thay thế. Không suy ra mọi video riêng tư/giới hạn vùng/đăng nhập đều tải được.

## Bản portable

PyInstaller build thành công: `dist/VideoAIStudio/VideoAIStudio.exe`, đi kèm `_internal`.
Đã mở từ thư mục TEMP bằng `--smoke-test --smoke-model`:

```json
{"ok": true, "cached_whisper_model": true, "steps": 7, "decode": true, "ffmpeg": true, "deno": true}
```

Report bản cuối: `cache/packaged-final.json`; hash/version/smoke trong `dist/VideoAIStudio/BUILD_INFO.json`.
Model smoke chỉ dùng Whisper đã cache, không gọi mạng hoặc model Ollama.
Chưa thử trên máy Windows sạch khác; không đóng gói trọng số model AI hoặc cài Ollama cùng EXE.

## Bổ sung bản 0.1.1

46 test đạt, sửa token repetition Ollama và hoàn thành tác vụ thực 110 dòng;
quản lý model trong AI Settings đã kiểm tra với Ollama/Whisper có sẵn.
Chi tiết ở [15-ai-models-and-recovery.md](15-ai-models-and-recovery.md).
Số đo 0.1.0 ở các phần trước được giữ như bản ghi lịch sử.
