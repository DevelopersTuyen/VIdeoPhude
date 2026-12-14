# Edit video — cắt, tách và ghép timeline

Đã đóng gói trong **0.5.11**; kiểm tra EXE và ZIP giải nén mới đạt. Xem [bản phát hành](14-windows-release.md) để biết gói gửi khách và giới hạn kiểm chứng.

## Thao tác

Ở bước **Hoàn thành & chỉnh sửa**, nút **Edit video** nằm cạnh **Video mới**.

1. Bấm timeline hoặc kéo thanh thời gian để xem vị trí cần sửa.
2. Bấm **Tách tại con trỏ** để chia clip tại vị trí đang xem.
3. Chọn đoạn trong danh sách hoặc trên timeline. Dùng **Dịch trái / Dịch phải** để đổi
   thứ tự, **Bỏ đoạn** để bỏ phần không cần. Các đoạn còn lại nối thành một video.
4. Chỉnh **Vào nguồn / Ra nguồn** rồi **Cắt ngắn đoạn đã chọn** để giữ một phần của đoạn.
   Hai mốc này tính theo giây trên video nguồn; bảng phụ đề tính theo timeline sau ghép.
5. Sửa nội dung, thời gian câu trong bảng; bấm đúp để xem câu. Có thêm/xóa dòng.
   Khi tách/bỏ/đổi thứ tự/cắt ngắn, câu phụ đề chuyển theo đoạn, giữ nhân vật và có ID riêng.
6. Chọn **Đè lên video** rồi kéo khung phụ đề lên/xuống hoặc chỉnh vị trí %.
   **Tùy chỉnh nền, chữ phụ đề** mở màu, độ mờ, cỡ chữ và kích thước nền hiện có.
7. **Lưu chỉnh sửa** lưu bản nháp để mở lại qua Lịch sử; **Lưu và xuất video** đưa vào
   hàng đợi xuất. Âm thanh lúc xem trước là tiếng nguồn. Bản xuất áp dụng giọng đọc/nhạc đã chọn.

**Hoàn tác / Làm lại** áp dụng các thao tác timeline và sửa câu trong phiên editor.
Đóng hộp thoại bằng Đóng/X bỏ thay đổi chưa lưu; bản nháp đã lưu vẫn giữ.
Sau khi lưu timeline chưa xuất, khung phát cũ ở trang kết quả được ẩn để tránh phát
nhầm bản cũ với thời gian mới. Mở lại Edit video để xem, hoặc xuất để có bản MP4 mới.

## Phạm vi hiện tại

Timeline xử lý các đoạn của **một video nguồn của tác vụ hiện tại**, tối đa 100 đoạn,
mỗi đoạn ít nhất 0,06 giây. Các đoạn nối tiếp nhau; sửa vị trí phụ đề áp dụng toàn video.
Đổi thứ tự bằng nút trái/phải; khôi phục phần đã cắt bằng Hoàn tác trong phiên.
Tác vụ chỉ tải video cũng có thể thêm phụ đề thủ công trong editor rồi xuất, không gọi ASR.
Thời gian hình bị lượng tử hóa theo khung hình nguồn; không khẳng định chính xác dưới một frame.
Câu vắt qua điểm cắt được chia thời gian và giữ nguyên chữ ở mỗi phần. Nên tách giữa hai câu;
nếu cắt giữa lời nói, cần rà lại chữ và giọng đọc để tránh đọc lặp cả câu ở hai phần.

## Lưu và xuất

- `domain/timeline.py`: thứ tự các khoảng nguồn, cắt/ghép thời gian câu, tách ID khi câu vắt qua hai đoạn.
- `ui/video_editor.py`: Qt Multimedia phát nguồn qua QVideoSink; hình và chữ vẽ chung canvas,
  dùng geometry xuất thật. Cache geometry để không đo lại toàn bộ câu ở mỗi frame.
- Chờ media sẵn sàng trước khi seek/phát; dùng timestamp của khung hình để chuyển đoạn,
  tránh tín hiệu position/EndOfMedia cũ làm bỏ qua đoạn sau khi quay từ cuối về đầu nguồn.
- `services/timeline_export.py`: worker cắt nguồn và ghép MP4; tên nội bộ an toàn,
  argv Unicode, FFmpeg không chạy trên Qt main thread. Danh sách concat có thời lượng từng đoạn
  và tái lấy mẫu audio để đệm AAC không cộng dồn qua nhiều đoạn.
- Nguồn tải về và revision trước được giữ. Bản ghép nguồn nằm trong
  `output/<job>/edits/<fingerprint>/source.mp4`, recipe và proof đi kèm.
  Manifest chỉ đổi nguồn sau khi pipeline xuất revision mới thành công.
- Cut đã xong có proof/hash để dùng lại khi hủy/tiếp tục. `pending-edit.json` ghi timeline,
  câu đã sửa và base revision; hàng đợi đọc lại sau restart, không chạy lại nhận dạng/dịch.
- `cache/drafts/<job>.json` lưu thêm `timeline_parts`, câu, appearance và clip. Khi xuất thành công,
  draft cũ được xóa. Tác vụ cũ không có timeline vẫn dùng đường xuất cũ.
- Cổng bản quyền và cổng mạng của giọng online vẫn được kiểm tra qua hàng đợi/pipeline.

## Kiểm chứng local

Lệnh: Ruff check/format và pytest `code/tests` + `UngdungQuanLyKey/tests`.
Lượt chốt 2026-12-05: **682 đạt**, không lỗi/bỏ qua, 379,57 giây; 17 ca riêng của editor.
Ruff check/format 159 file đạt. Báo cáo `logs/video-editor-final-regression.txt` / `.xml`.
Ca riêng `code/tests/test_video_editor.py`: tính thời gian/câu/nhân vật; MP4 nhiều màu và audio thật;
đảo thứ tự; nhiều đoạn ngắn không dồn AAC; nguồn không tiếng; hủy/resume; khôi phục hàng đợi;
UI VI/EN tại chỗ; draft; sửa từ tác vụ download; giữ revision cũ; Qt phát qua cuối nguồn về đầu.

Windows native mở đúng nguồn 720×960 trong báo cáo của người dùng: 22 dòng phụ đề,
khung hình thật và không có QMediaPlayer error. Ảnh và kết quả đọc local ở
`logs/video-editor-native-{vi,en}.png`, `logs/video-editor-native.json`;
thử phát hai đoạn cuối/đầu ở `logs/video-editor-playback.json`.

Trong lần kiểm tra đó, Qt vẫn in `av1_mf ... could not create MFT` khi dò codec Windows,
nhưng video H.264 phát được. Không dùng log dò codec này để kết luận tác vụ thất bại;
lỗi thực của player vẫn hiện qua `errorOccurred`. Chưa đóng gói product cho phần editor này.
