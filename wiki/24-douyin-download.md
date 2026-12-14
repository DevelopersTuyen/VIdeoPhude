# Tải video Douyin

## Album có nhạc gốc và lớp khung che — nguồn local 2026-12-05

Đã mở rộng nhánh `/note/` được chẩn đoán bên dưới: tải ảnh/nhạc rồi ghép MP4 dùng trong wizard.
Ảnh hiển thị được ưu tiên trước URL download có đóng dấu; có khung trắng/chữ chỉnh được để phủ vùng
chữ còn nằm trong ảnh, và xuất thêm bộ PNG. Đúng link khách đã ghép 6 ảnh thành video 34,933 giây.
Chi tiết sử dụng/giới hạn/bằng chứng: `51-douyin-albums.md`, `52-editable-cover.md`. **Chưa build product.**

## Lịch sử chẩn đoán `/note/` — trước khi thêm tải album, 2026-12-05

Kiểm tra đúng link khách gửi `https://v.douyin.com/ic8wwApd-tw/`: HTTP 302 chuyển tới
`www.iesdouyin.com/share/note/7551027449367366946/`, sau đó tới
`www.douyin.com/note/7551027449367366946` (HTTP 200). Đây là nhánh bài ảnh/album của Douyin;
không thuộc nhánh `/video/` mà provider hiện tải. Lượt kiểm tra không lấy được đầy đủ metadata
ảnh/nhạc của bài, không tải được MP4; không suy ra mọi bài `/note/` đều không có ảnh động/nhạc.

Trước sửa, provider thật báo `douyin.guest_unavailable`. Đã sửa nguồn để nhận biết URL note trực tiếp
và chuyển hướng từ link ngắn trong browser helper, trả `douyin.photo_post` qua danh sách lỗi cho phép.
Thông báo VI/EN giải thích tác vụ tải video chưa hỗ trợ bài ảnh; nếu đã có ảnh trên máy thì có thể
dùng **Tạo video từ ảnh**. Không tự biến bài ảnh thành video, không giả báo tải thành công,
không tự xin cookie/đăng nhập khi nguyên nhân đã biết là loại bài chưa hỗ trợ.

Kiểm tra sau sửa bằng browser/Deno/provider thật: đúng link trả `douyin.photo_post` sau **7,23 giây**,
thư mục kiểm tra không có MP4. 59 ca Douyin/guest/browser đạt, gồm 6 ca mới cho URL note,
helper truyền lỗi và Deno chạy hàm phân loại JavaScript thật (có ca loại hostname giả).
`logs/douyin-note-tests.txt`, `logs/check-douyin-share.txt`, `logs/douyin-ic8wwApd-tw/result.json`.
Chỉ kiểm chứng nguồn local; **chưa build product**. Tải bộ ảnh/nhạc và ghép MP4 là nhánh chức năng riêng,
chưa thực hiện trong lượt chẩn đoán này.

## Edge/Chrome/Cốc Cốc — 0.5.3 đã build 2026-12-03

Khách có thể để Microsoft Edge, Google Chrome hoặc Cốc Cốc làm trình duyệt mặc định của Windows.
Ứng dụng ưu tiên trình duyệt HTTPS mặc định nếu thuộc ba loại trên, sau đó thử các bản tìm thấy khác
khi trình duyệt đầu không mở được cổng. Nếu mặc định là trình duyệt khác, dùng một trong ba loại đã cài.
Không yêu cầu khách tự đổi mặc định.

Discovery chỉ đọc `UserChoice/ProgId`, lệnh mở của ProgId được hỗ trợ, `App Paths` HKCU/HKLM
(cả registry view 32/64 bit) và vị trí cài đặt trong Program Files/LocalAppData, gồm
`CocCoc/Browser/Application/browser.exe`. Đọc đường dẫn EXE, không thực thi lệnh/đối số từ registry.
Kiểm tra file tồn tại, đường dẫn tuyệt đối và tên EXE; loại bản trùng và `browser.exe` không thuộc Cốc Cốc.
Nhận diện được đường dẫn Unicode/có khoảng trắng và vị trí cài riêng đã đăng ký trong Windows.

Mỗi lần thử dùng profile tạm riêng, cổng localhost tự cấp, chờ tối đa 30 giây kể cả launcher exit 0
đã chuyển sang process con. Hủy/mất mạng dừng chờ. Không thử browser khác khi browser đã sẵn sàng
nhưng website/helper trả lỗi, tránh lặp nhiều lượt truy cập khi trang yêu cầu xác minh.
Phân biệt thiếu Deno trong ZIP, không mở được Deno, không tạo được TEMP và tất cả browser khởi động lỗi.
Chẩn đoán hiển thị tên EXE/exit code/mã OS, không lấy raw stderr/đường dẫn cá nhân.
Không sửa registry/policy, không tắt sandbox, không đọc profile/cookie/tài khoản của browser cá nhân.

Kiểm chứng source:

- 381 regression Python hai ứng dụng đạt; ruff check/format code đạt, 113 file.
- Native Windows: Chrome 158 mở cổng trong 0,73 giây, Edge 158 trong 1,03 giây, profile riêng và cleanup.
  Trình duyệt mặc định trên máy được ưu tiên đúng (Chrome).
- Probe bằng Deno/provider thật với ID video đã kiểm tra trong ca hỗ trợ: thành công, đúng ID,
  4,66 giây. Chỉ metadata, không tải MP4 đầy đủ hoặc gửi video/phụ đề tới AI ở lượt này.
- Cốc Cốc/default/App Paths/fallback qua ba browser/đường dẫn riêng/handoff/lỗi thành phần/hủy
  được kiểm tra bằng file/process giả. **Máy này chưa cài Cốc Cốc, chưa xác minh chạy thật trên máy khách.**
- Báo cáo `logs/browser-cuda-native-20261203.json`, `logs/browser-cuda-full-tests.txt`;
  harness local `build/validate_browser_cuda_20261203.py`. Các thay đổi đã có trong EXE/ZIP 0.5.3; xem `14-windows-release.md`.

## Lịch sử hỗ trợ khách 0.5.2 — đã tự xử lý, 2026-12-03

Khách cập nhật lên 0.5.2, ảnh mới không còn nút Cookie và báo `douyin.browser_failed`.
Người dùng xác nhận máy có cả Edge/Chrome, sau đó báo **đã tự xử lý được lỗi trình duyệt**;
chưa cung cấp nguyên nhân/cách xử lý cụ thể, không quy nguyên nhân chắc chắn cho code hoặc policy.
Không build/publish thêm cho ca này sau khi nhận thông tin đã giải quyết.

Trong lúc kiểm tra đã sửa **source, chưa build**: thử các bản Edge/Chrome tìm thấy thay vì dừng ở bản đầu,
chờ cổng tối đa 30 giây, chấp nhận launcher exit 0 chờ process con; phân biệt lỗi browser/Deno/TEMP
bằng mã OS không chứa nội dung đường dẫn. Deno thiếu trong bundle không gọi nhầm thành lỗi browser.
Nếu launcher đã thoát, cleanup chỉ gửi Browser.close tới endpoint của profile tạm do app tạo.
Không tắt sandbox, sửa policy hoặc đọc profile trình duyệt cá nhân.

Tại thời điểm hỗ trợ ban đầu, 44 test liên quan đạt (`logs/browser-fallback-focused.txt`); 7 ca mới
mô phỏng failover, lỗi thành phần, khởi động chậm/handoff, thiếu Deno, lỗi TEMP và hủy.
Sau đó người dùng yêu cầu hoàn thiện ba browser/CUDA; regression mới nằm trong mục source ở trên.
Chưa thử failover trên máy khách hoặc build bản mới. Product hiện vẫn 0.5.2.

Ảnh phần cứng khách: GTX 1650 SUPER 4 GB. Có thể thử Whisper base/small với cuda/auto khi driver
và thư viện CUDA/cuDNN tương thích; chưa kiểm chứng inference GPU trên máy khách. Thiết bị Whisper
không điều khiển khởi động Edge/Chrome. Xem [31-ai-device-runtime.md](31-ai-device-runtime.md).

## Máy khách còn hiện Cookie Douyin — 2026-12-03

Ảnh khách có nút Cookie Douyin và lỗi yêu cầu xuất cookie Netscape: đây là giao diện/cơ chế cũ,
không khớp bản 0.5.2 đã nghiệm thu không có nút này. Chưa nhận được phiên bản/hash EXE trên máy khách,
nên chưa khẳng định chính xác khách đang chạy file nào hoặc chỉ có một nguyên nhân.

Đã đối chiếu gói trong `dist`: `VideoAIStudio.zip` là **0.4.4**, không có helper phiên khách;
`bannew.zip` chính là **0.5.2** mới nhất, hash ZIP/EXE khớp release `rebuild-0.5.2-20261202-150139`,
có Deno/helper. Tên ZIP gốc trong manifest đã bị đổi; đã khôi phục thêm bản sao đúng tên
`Video.O.T-0.5.2-Windows-x64-20261202-150139.zip` từ bannew đã xác minh, giữ nguyên bannew và các gói cũ.
Chưa sửa mã hoặc build lại trong lượt kiểm tra này.

Thử đúng ID trong ảnh `7704688232021167386` bằng provider hiện tại và Deno đóng gói:
nhận diện thành công video **183,274 giây** trong **20,25 giây**, profile trình duyệt khách mới,
không cookie tài khoản. Chỉ kiểm tra metadata trên máy phát triển, **chưa tải MP4 đầy đủ hoặc xác minh máy khách**.
Không gửi video/phụ đề tới AI. Báo cáo `logs/customer-douyin-packages-20261203.json`,
`logs/customer-douyin-probe-20261203.json`.

Hỗ trợ khách: đóng app cũ, giải nén toàn bộ ZIP 0.5.2 vào thư mục mới rồi chạy EXE ngay trong đó;
kiểm tra Product version 0.5.2, sửa shortcut nếu đang trỏ thư mục cũ, giữ thư mục cũ/dữ liệu.
Máy cần Edge hoặc Chrome cài theo vị trí được nhận diện; giữ nguyên `_internal` có Deno/helper.
Nếu đúng bản mới vẫn lỗi, cần thông báo lỗi mới và phiên bản/hash EXE/trình duyệt của máy khách;
phiên/IP/xác minh Douyin vẫn có thể khác giữa hai máy.

## Bản hiện tại 0.5.0 — 2026-12-02

Đã tích hợp phiên khách vào provider mặc định và build product. **Không còn nút Cookie/Token Douyin**.
Ứng dụng dùng Microsoft Edge hoặc Google Chrome có sẵn trên máy, với profile tạm hoàn toàn mới;
không đọc profile/cookie/tài khoản của trình duyệt cá nhân. Tệp hỗ trợ chạy bằng **Deno đóng gói sẵn**,
khách không cần cài Node.js. Không thêm framework hoặc đổi dependency processing/decoder.

Cách dùng hiện tại: dán link `/video/<id>`, `jingxuan?modal_id=<id>` hoặc link chia sẻ
`v.douyin.com` → chọn chế độ → Bắt đầu tự động. Trình duyệt khách mở nền trong worker,
đọc metadata trùng ID, dùng lại trong bộ nhớ tối đa 120 giây; yt-dlp tải/ghép/hiển thị tiến độ
và quản lý partial. URL ký/cookie khách không ghi vào config/manifest. Link tải lỗi được lấy mới một lần.

Cookie phiên khách do website tự tạo, không phải chế độ hoàn toàn không cookie. Nếu thiếu Edge/Chrome,
không mở được trình duyệt, gặp xác minh hoặc không lấy được đúng video, app báo lỗi VI/EN;
không tự giải CAPTCHA/đăng nhập. Mất mạng/hủy/bản quyền online chưa hợp lệ ngăn/dừng tác vụ.
Chỉ đóng cây tiến trình do app tạo với profile riêng. TikTok/RedNote/nguồn local giữ backend hiện có.

Đã kiểm tra UI tải thật video dọc, chuyển VI/EN và hủy phiên khách thật:
`logs/douyin-ui-0.5.0.json`, screenshot `build/douyin-ui-050-2a6f5c21/main-vi.png`.
304 test Python + 25 API, ruff 106 file; module/asset/Deno trong bundle được kiểm tra.
Không bảo đảm mọi video/phiên/IP đều tải được; chưa thử trên máy Windows sạch khác.

Sau build, chạy lại **8/8 link** ở bảng cuối bằng provider Python đã tích hợp, dùng đúng Deno và helper
JS lấy từ candidate 0.5.0, không Node.js: **8/8 MP4 hoàn tất**, có audio, giải mã đầu/giữa/cuối đạt.
Report `logs/douyin-release-0.5.0.json`; harness `build/live_douyin_release_050.py`.
49 module source trong harness đã được đối chiếu với PYZ trong EXE. Tải thật qua UI source và
native startup gate/khởi động smoke của EXE được kiểm tra riêng, không kích hoạt lại Key khách.
Một lượt tải CDN chậm mất khoảng 205 giây cho video 4:33; đây không phải cam kết tốc độ tải.

## Lịch sử bản 0.4.1 — chọn cookie thủ công

Các mô tả menu/cookie dưới đây là hành vi 0.4.1, **không còn là hướng dẫn giao diện hiện tại**.
yt-dlp 2026.11.23 vẫn giữ theo lock. Hàm đọc cookie cũ chỉ giữ để tương thích caller cũ,
không có nút chọn hoặc trạng thái cookie trên giao diện 0.5.0.

Ứng dụng chuyển link `https://www.douyin.com/jingxuan?modal_id=<ID>` sang
`https://www.douyin.com/video/<ID>` trước khi nhận diện và tải. Link trang người dùng hoặc trang chủ
có một `modal_id` hợp lệ cũng dùng đúng video được chọn. Không tải cả trang hoặc playlist.
Link gốc vẫn được giữ trong giao diện/lịch sử. Link TikTok, YouTube và file local giữ cách xử lý cũ.

## Cách dùng

1. Dán link Douyin. Nếu nhận diện thành công, chọn **Chỉ tải → Bắt đầu tự động**.
2. Nếu hiện yêu cầu cookie, mở chính video đó trong trình duyệt và kiểm tra phát được.
   Hoàn tất đăng nhập/xác minh trên Douyin nếu trang yêu cầu.
3. Xuất cookie **riêng douyin.com** ra `cookies.txt` dạng Netscape, UTF-8.
   [FAQ chính thức yt-dlp](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp)
   mô tả định dạng và cách xuất. Không gửi nội dung cookie qua chat hoặc đưa lên GitHub.
4. Trong app: **Cookie Douyin… → Chọn file cookies.txt Douyin…**, chọn file rồi nhận diện lại.
5. Chọn **Chỉ tải** để giữ video nguồn; hoặc dùng các chế độ phụ đề/dịch như video khác.
6. **Bỏ dùng cookie Douyin** để gỡ lựa chọn. Khi mở lại ứng dụng cần chọn file lại.

Chỉ chọn đường dẫn chưa có nghĩa file hợp lệ: worker đọc và kiểm tra khi nhận diện/tải Douyin.
Không đọc trình duyệt, không lưu/copy/ghi đè cookie, không đưa cookie vào job/config/draft.
Chỉ nạp cookie thuộc douyin.com; cookie website khác trong file bị bỏ qua.
Giới hạn file 2 MB, Netscape; không nhận JSON, URL hoặc đường dẫn UNC. Cookie hết hạn bị bỏ qua;
cookie phiên có hạn `0` vẫn dùng được. Thông báo lỗi không in nội dung file.
Khóa thay file khi đang probe hoặc có tác vụ đang chạy; tải vẫn cần Internet và bản quyền online hợp lệ.

## Kết quả và giới hạn thực tế

Đã thử video `7694206162778017058` không dùng cookie: bộ tải nhận đúng Douyin nhưng máy chủ trả
`Fresh cookies (not necessarily logged in) are needed`. Chưa có cookie phiên được người dùng chọn,
**chưa tải được MP4 thật của video này**. Không kết luận video đã xóa/riêng tư từ lỗi cookie.
Cookie mới cũng không bảo đảm tải được nếu Douyin tiếp tục hạn chế phiên/IP hoặc thay đổi API.
Không tự giải CAPTCHA hoặc dùng dịch vụ lấy cookie/tải hộ.

Kiểm thử local dùng cookie giả: chuẩn hóa URL, bộ nhận diện yt-dlp cài sẵn, probe/download có cookie,
giữ file gốc và danh tính URL; không nạp cookie cho website khác, bỏ cookie hết hạn,
lỗi hữu ích, hủy/mất mạng và UI VI/EN đọc file trong worker. Không thay thế cho nghiệm thu MP4 Douyin thật.

## Thử phiên khách không tài khoản — 2026-12-01

Theo yêu cầu thử thực tế của người dùng, **đã tải được MP4 thật** của video
`7694206162778017058` bằng Edge headless, profile hoàn toàn mới, không đăng nhập,
không nhập cookie từ trình duyệt cá nhân và không dùng dịch vụ tải hộ.
Website tự tạo cookie phiên khách; đây không phải cách tải hoàn toàn không cookie.

- Giữ nguyên URL `https://www.douyin.com/jingxuan?modal_id=7694206162778017058` trong trình duyệt.
  `/video/<id>` và link `iesdouyin.com/share/video/<id>/` đã bị chuyển về trang đề xuất,
  hiện hộp đăng nhập và không lấy được đúng video trong các lần thử đó.
- Đọc dữ liệu trang sau khi JavaScript chạy, chỉ nhận metadata khớp ID cần tải; đối chiếu
  duration của file thật. Bỏ clip loading `douyinstatic.com` và video đề xuất không khớp.
- MP4: **256.556.160 byte**, **2221,733 giây (37:01,7)**, **2518×1080**, có hình và tiếng.
  Khoảng 50,7 giây trong lượt thử thành công, không phải cam kết tốc độ cho mạng/máy khác.
- Đã giải mã hình/tiếng tại đầu, giữa và gần cuối; xem frame đầu. Không phải chỉ lấy được metadata
  hoặc tải một file HTML. SHA-256:
  `f8cd173a760b551a437d762b1a0390ece40d8bf97ce8643ccf051cbc8af02019`.
- Artifact local: `build/guest-browser-f4699c5a/douyin-guest.mp4`.
  Report: `logs/guest-browser-modal-live.json`, `logs/douyin-guest-verified.json`.
- TikTok cùng đợt thử: `7575908204576705799` tải trực tiếp bằng bộ tải hiện tại,
  không cookie tài khoản: **6.827.952 byte**, **141,572 giây**, **1024×576**, giải mã được hình/tiếng.
  Artifact `build/public-download-af5dfd32/tiktok/source.mp4`; `logs/public-download-live.json`.

Đây là **prototype QA riêng**, chưa nối vào nút Nhận diện/Tải của ứng dụng, chưa build product.
Bộ tải Douyin hiện tại vẫn dùng yt-dlp và vẫn báo `douyin.cookies_required` khi thử cùng link.
Prototype dùng Node/Edge có sẵn trên máy phát triển; chưa thêm dependency này vào sản phẩm.
Chạy lại local bằng `node build/try_guest_browser.mjs --original-only` rồi
`.venv/Scripts/python.exe -X utf8 build/verify_guest_download.py`.
Chỉ đóng tiến trình/profile do lần thử tạo; không đụng trình duyệt đang dùng của chủ máy.

Không suy ra mọi video/phiên/IP đều tải được. Còn cần tích hợp worker/hủy/progress, lựa chọn chất lượng,
giới hạn dung lượng, lỗi xác minh/đăng nhập và kiểm chứng trên máy khách trước khi đưa vào bản bán.
Không giải CAPTCHA hoặc đăng nhập tự động. Không đổi normalization của backend yt-dlp hiện có
chỉ dựa trên kết quả trình duyệt; fallback trình duyệt phải giữ link modal gốc.

## Mở rộng thử bằng link tìm trên mạng — 2026-12-02

Tìm công khai trên web theo các nhóm ẩm thực, du lịch, mèo và hướng dẫn chụp ảnh;
chọn **8 ID mới**, không dùng lại ID video dài của lần trước. Mỗi lượt khởi động Edge
với profile khách mới: **8 profile riêng**, không login/nhập cookie cá nhân.
Link tìm được có dạng `/video/<id>`; prototype mở `jingxuan?modal_id=<id>` để giữ video được chọn.
Chỉ chấp nhận metadata trùng ID, probe duration trước tải, tải đủ file rồi giải mã kiểm chứng.

| Link nguồn tìm trên web | Nhóm | Thời lượng | Byte tải hoàn tất | Artifact local |
| --- | --- | ---: | ---: | --- |
| [7713582311401576831](https://www.douyin.com/video/7713582311401576831) | Ẩm thực, mới | 12,600 s | 3.568.522 | [MP4](../build/guest-browser-e838a3b4/douyin-guest.mp4) |
| [7702224836134806426](https://www.douyin.com/video/7702224836134806426) | Ẩm thực, cũ hơn | 13,305 s | 2.629.204 | [MP4](../build/guest-browser-f10934ab/douyin-guest.mp4) |
| [7712253675205198281](https://www.douyin.com/video/7712253675205198281) | Du lịch, mới | 45,140 s | 9.063.182 | [MP4](../build/guest-browser-40b9b556/douyin-guest.mp4) |
| [7710484684672971426](https://www.douyin.com/video/7710484684672971426) | Du lịch, cũ hơn | 16,300 s | 2.176.128 | [MP4](../build/guest-browser-5c82ec5f/douyin-guest.mp4) |
| [7713999914830183906](https://www.douyin.com/video/7713999914830183906) | Mèo, mới | 14,333 s | 1.138.927 | [MP4](../build/guest-browser-138de3dc/douyin-guest.mp4) |
| [7613600809083260879](https://www.douyin.com/video/7613600809083260879) | Mèo, cũ hơn | 27,282 s | 4.253.930 | [MP4](../build/guest-browser-dbf47c51/douyin-guest.mp4) |
| [7714151678768893219](https://www.douyin.com/video/7714151678768893219) | Hướng dẫn chụp ảnh, mới | 63,019 s | 25.783.243 | [MP4](../build/guest-browser-ca95d404/douyin-guest.mp4) |
| [7684303524444307619](https://www.douyin.com/video/7684303524444307619) | Hướng dẫn quay, cũ hơn | 273,483 s | 49.381.947 | [MP4](../build/guest-browser-b2be79a9/douyin-guest.mp4) |

Kết quả: **8/8 tải MP4 hoàn tất**, tổng **97.995.083 byte**, cả ngang/dọc, 720p/1080p.
**8/8 giải mã cả video và audio** ở đầu/giữa/gần cuối. Audit seek rồi decode tiến tới đúng
mốc yêu cầu (sai số dưới 1 giây), không chỉ lấy keyframe xa trước mốc. Kích thước file,
SHA-256, duration và sample timestamp nằm trong `logs/douyin-search-20261202.json`.

Lệnh QA đã chạy:

```powershell
node --check build/try_guest_browser.mjs
.venv/Scripts/python.exe -X utf8 -u build/test_douyin_search_batch.py
.venv/Scripts/python.exe -X utf8 -u build/audit_douyin_search_batch.py
```

Console: `logs/douyin-search-20261202-console.txt`, audit: `logs/douyin-search-20261202-audit.txt`.
Prototype đã nhận tham số URL/ID/report riêng; metadata và media được đối chiếu theo từng ID,
không trộn với kết quả của link trước. Đã kiểm tra các browser/profile do QA tạo đều đóng xong.

Không đổi code runtime, lockfile hoặc EXE; **chưa tích hợp browser fallback vào ứng dụng chính**.
8/8 là kết quả bộ mẫu này trên máy/mạng hiện tại, không phải tỷ lệ thành công cho mọi link.
Chưa thử video riêng tư, bị xóa, giới hạn vùng, CAPTCHA, live/playlist hoặc máy Windows sạch khác.
