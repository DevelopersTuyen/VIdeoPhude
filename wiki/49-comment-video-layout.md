# Mẫu bình luận đọc — theo video tham chiếu

Đã đóng gói trong **0.5.11**; kiểm tra EXE và ZIP giải nén mới đạt. Xem [bản phát hành](14-windows-release.md) để biết gói gửi khách và giới hạn kiểm chứng.

Video người dùng gửi: [YouTube Shorts](https://www.youtube.com/shorts/rSvAGiLaoic).
Đã đối chiếu hình và âm thanh: ảnh nhân vật/nền giữ toàn khung dọc, các ảnh bài viết/bình luận
đặt đè ở giữa, thẻ ngắn/thẻ dài giữ tỉ lệ, chuyển theo phần lời đọc tương ứng.

## Dùng trong ứng dụng

Trong **Tạo video từ ảnh**, bấm **Mẫu bình luận đọc** ở đầu bảng căn chỉnh bên phải.
Dự án mới dùng mẫu này sẵn; dự án/bản nháp cũ giữ bố cục đã lưu cho tới khi người dùng áp dụng mẫu.

- 9:16, ảnh gốc phủ kín khung. Có lựa chọn Giữ trọn ảnh nếu muốn giữ cả viền ảnh nguồn.
- Vùng chung ảnh đọc: ngang 8%, dọc 10%, rộng 84%, cao 80%. Ảnh ngắn trở thành thẻ thấp
  ở giữa, ảnh dài hiện cao hơn; ảnh đọc không bị kéo méo/cắt chữ để lấp đầy vùng.
- Mở đầu chỉ hiện ảnh gốc 0,5 giây, chỉnh được 0–10 giây. Sau đó bắt đầu ảnh/giọng đầu tiên.
- Chọn ảnh trong danh sách, bật **Căn riêng ảnh đang chọn** để đặt vị trí/rộng/cao riêng.
  Kéo khung hoặc dùng số %. Bỏ chọn để trở về vùng chung. Bố cục riêng đi theo ảnh khi đổi thứ tự.
- Áp dụng lại mẫu đặt lại vùng chung và bỏ các vùng riêng, giữ ảnh/chữ/giọng đã nhập.
- **Phần chữ OCR** chọn **Nội dung bài / bình luận** hoặc **Tất cả chữ trong ảnh**.
  Sau khi đổi lựa chọn/mẫu, bấm Đọc chữ tất cả (hoặc ảnh chọn) để nhận lại nội dung.
  Tên tài khoản/lượt thích vẫn nằm trong ảnh hiển thị; phần giọng chỉ đọc ô Lời đọc.
- Chọn nguyên văn/dịch, ngôn ngữ và giọng như trước; luôn rà lại ô Lời đọc trước khi xuất.

## Nhận nội dung bình luận

Chế độ body chạy hai bước trên model vision local: nhận chữ, rồi chọn ID các dòng thuộc nội dung
bài/bình luận chính. Bộ chọn loại tên/tài khoản, thời gian đăng, nút/lượt tương tác và chữ trong ảnh
đính kèm không thuộc bình luận chính. Tái dựng từ các dòng OCR có thật theo thứ tự gốc;
ID trùng/ngoài phạm vi/không phải số nguyên bị từ chối. Các số thuộc câu nội dung được giữ.

Đây vẫn là suy luận của model: không bảo đảm lọc đúng mọi bố cục hoặc chữ nhỏ/mờ.
Có thể chọn tất cả chữ hoặc sửa nội dung bằng tay. Không tự thêm lời bình/viết lại theo phong cách
của người làm video mẫu; ô Lời đọc cho phép chủ động chỉnh câu.

Cache OCR phân biệt all/body; body có phiên bản 2 cho bước chọn dòng, tránh dùng lại chữ chưa lọc.
Không gửi ảnh ra dịch vụ online; giọng online vẫn cần Internet và thao tác cho phép hiện có.

## Dữ liệu và xuất

- `ImageScene.rect` tùy chọn: None dùng vùng chung; có Rect thì dùng riêng cho ảnh.
- Project thêm `intro`, `base_fit`, `text_scope`; JSON v1 cũ thiếu các trường dùng 0/contain/all.
- Giữ nguyên fingerprint checkpoint cũ nếu các trường mới ở giá trị cũ và mọi rect riêng là None.
- Preview/export dùng cùng phép contain/cover và vùng %. Intro có cả nền/ảnh gốc, không có ảnh đọc/giọng.
- Mốc scene/SRT tính sau intro và các khoảng nghỉ, theo PCM/khung hình như phần video từ ảnh hiện có.
- Lưu/restoresnapshot/project/draft giữ vùng riêng; xuất thành revision mới, không sửa nguồn/revision trước.

## Kiểm chứng

- 18 ca mới trong `code/tests/test_comment_layout.py`: tương thích dữ liệu/checkpoint, preset,
  tỉ lệ thẻ ngắn/dài, hero phủ khung, intro/timing MP4 thật, từng vùng riêng, OCR cache tách biệt,
  chọn dòng đúng thứ tự/giữ số trong câu/từ chối ID không hợp lệ và UI/draft/đổi thứ tự.
- Model `qwen3.5:4b` thật đã chọn đúng nội dung của hai thẻ bình luận tự viết, bỏ tài khoản,
  thời gian, lượt thích và chữ ảnh đính kèm. Windows TTS nữ tiếng Anh tạo clip 7,243 giây.
- Một thẻ tiếng Việt tự viết cũng giữ đúng câu có số "2 ngày", bỏ tên/thời gian/lượt thích;
  `logs/comment-layout-native/body-vi.json`. Đây là ba mẫu rõ để kiểm tra chức năng, không phải
  đánh giá OCR/khả năng lọc trên toàn bộ các nền tảng và kiểu chữ.
- `logs/comment-layout-native/result.json`, `logs/comment-layout-native-run.txt`, MP4 trong
  `logs/comment-layout-native/job/revisions/`, ảnh đối chiếu `contact.png`.
- Native Qt: `ui-short-vi.png`, `ui-tall-vi.png`, `ui-tall-en.png`, `ui-small.png`, `ui-result.json`;
  có vùng riêng, đổi ngôn ngữ tại chỗ, 800×600, không task error.
- Hồi quy **720 đạt**, 0 lỗi/bỏ qua, 146,86 giây; Ruff check/format 167 file và pip check đạt.
  Báo cáo `logs/comment-layout-regression.txt` / `.xml`. Chưa build product.

Ảnh nhân vật trích từ clip tham chiếu chỉ nằm trong logs để đối chiếu local; không đưa vào assets
hoặc bản phân phối. Người dùng chọn ảnh gốc/nền của mình trong ứng dụng.
