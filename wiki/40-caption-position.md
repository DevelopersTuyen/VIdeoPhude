# Di chuyển vị trí phụ đề

Đã có trong product **0.5.5**, build và kiểm tra ngày 2026-12-04.

## Cách sử dụng

Ở bước tùy chọn hoặc dưới bảng chỉnh sửa, mở **Tùy chỉnh nền & chữ phụ đề**.
Trong cửa sổ này chọn **Đè lên video**, giữ chuột trái trên vùng phụ đề có viền nét đứt
và kéo lên/xuống. Chữ và nền di chuyển cùng nhau. Có thanh trượt, ô **Vị trí dọc** và
các nút **Trên / Giữa / Dưới** để chọn nhanh hoặc nhập chính xác.

- 0%: vùng phụ đề sát trên; 50%: giữa; 100%: sát dưới.
- Giới hạn vùng phụ đề nằm trong khung, kể cả khi kéo chuột vượt mép.
- Áp dụng cùng vị trí cho mọi câu trong video, không phải hoạt ảnh hoặc vị trí riêng từng câu.
- Kiểu **Dưới video** giữ dải chữ riêng phía dưới hình, khóa vị trí dọc. Có thể chuyển sang
  **Đè lên video** ngay trong cửa sổ này; lựa chọn chỉ chuyển sang màn hình chính khi bấm Áp dụng.
- Bấm **Áp dụng**, sau đó **Bắt đầu tự động** hoặc **Lưu / xuất lại video**. Đóng/Hủy bỏ thay đổi.

Viền nét đứt chỉ hỗ trợ kéo trong preview, không xuất vào video. Nền 0% vẫn có vùng kéo;
vị trí chữ vẫn được áp dụng. Phụ đề mềm/SRT không có thiết lập vị trí này.
Chỉnh vị trí và xuất lại không nhận dạng/dịch lại; chỉ tạo revision video mới.

## Preview và xuất video

Preview dùng frame local từ mốc bắt đầu đoạn đang chọn, giải mã trong worker, không gửi dữ liệu
hoặc tải video để xem thử. Khi chưa có video dùng bố cục minh họa. Khung preview có tính aspect/crop/fit
và điểm căn crop hiện tại; kéo quy đổi từ tọa độ widget qua vùng ảnh thực, loại phần trống letterbox.
Đổi VI/EN giữ widget và vị trí. Form cuộn riêng, preview và nút Áp dụng/Đóng luôn có chỗ hiển thị.

`SubtitleAppearance.vertical_position_percent` là số nguyên 0–100, mặc định 100 cho job/draft cũ.
Vị trí là tỉ lệ của khoảng trống **chiều cao canvas trừ chiều cao vùng phụ đề**, không phải tọa độ
pixel của chữ. `caption_geometry` dùng chung preview/renderer; vị trí ở overlay không làm đổi kích thước video.
ASS đặt nền tại top/bottom của box, dùng MarginV để đưa chữ theo box và giữ cách xử lý cue chồng lấn trước đây.
Burn mặc định không đổi vị trí; trường dọc được giữ để có thể đổi lại overlay.

Mỗi tác vụ/manifest/draft/pending export giữ appearance như các thiết lập màu/rộng/cao trước đó.
Xuất theo chunk dùng chiều cao vùng chung, giữ vị trí ổn định khi câu các đoạn dài/ngắn khác nhau.
Không sửa nguồn hoặc revision đã xuất; lỗi/hủy giữ cơ chế xuất và checkpoint hiện có.

Preview là minh họa bố cục câu mẫu, không phải render ASS realtime. Chiều cao thực có thể khác nếu
câu khác trong video dài hơn; font/render Qt và libass không cam kết trùng pixel tuyệt đối.
Vị trí theo tỉ lệ vẫn được dùng cho khung output cuối. Không thêm kéo ngang, keyframe hay vị trí từng câu trong đợt này.

## Kiểm chứng

20 ca riêng trong `code/tests/test_caption_position.py` đạt: pixel video xuất thật ở trên/giữa/dưới,
nền chỉ hiện theo cue, chữ di chuyển khi nền trong suốt, khung crop 9:16 và minimum band dùng cho chunk,
input sai bị chặn, options cũ mặc định dưới, đọc/ghi schema mới, kéo và giới hạn ở ảnh ngang/dọc/crop/fit,
slider/preset, đổi ngôn ngữ tại chỗ, đổi mode/hủy, worker đọc clip bắt đầu, lưu draft và xuất lại không gọi ASR thêm.

Hai ca bổ sung tạo checkpoint schema cũ và schema preview trước phát hành: vị trí mặc định vẫn dùng lại
đoạn xuất đã có, đổi vị trí thật thì không dùng nhầm. Ca schema cũ đã thất bại trước khi sửa và đạt sau sửa.
Đối chiếu ASS mặc định từ EXE 0.5.4 với renderer mới ở 18 trường hợp (3 kích thước × 2 mode × 3 alpha)
trùng từng byte; `logs/legacy-caption-layout-0.5.5.json`. Điều này cho phép giữ đoạn xuất cũ khi nâng cấp
mà không thay bố cục. Một candidate 0.5.5 trước sửa này được giữ lịch sử nhưng không phải gói chốt gửi khách.

Kiểm chứng Windows native: kéo chuột Qt thật tới 30%, giữ dữ liệu khi đổi VI/EN, xuất FFmpeg thật
video tổng hợp và xem ảnh frame xuất đối chiếu preview. Không dùng video khách làm test asset.
JSON config root/portable giữ SHA trước–sau. Báo cáo `logs/caption-position-native.json`,
ảnh `build/caption-position-native-b2c5eb7a/position-vi.png`, `position-en.png`, `export-frame.png`.
Suite tổng và lint/format xem `13-validation.md`.

Tham chiếu định vị/căn chữ: [ASS override tags — Aegisub](https://aegisub.org/docs/latest/ass_tags/).
