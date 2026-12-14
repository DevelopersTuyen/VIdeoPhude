# Giao diện cố định và ảnh nền toàn ứng dụng

Cập nhật 2026-12-01. **Product 0.4.5 đã build/kiểm tra/cập nhật** theo yêu cầu mới.
Giữ cấu hình, output, draft và model hiện có; EXE chính cùng alias đã được cập nhật.

## Lỗi và cách sửa

Trước đây QSS ở màn hình chính đặt mọi QWidget trong suốt nhưng chưa đặt màu cho
vùng cuộn, tab và một số control. Palette/style mặc định Windows vẫn tham gia vẽ;
nền trắng bên dưới làm bảng trong suốt trộn thành xám và chữ sáng khó đọc.

`ui/theme.py` áp dụng ngay sau khi tạo QApplication, trước màn hình nhập Key:

- Dùng Fusion và palette tối riêng cho active/inactive/disabled, chữ, nền, selection,
  tooltip và placeholder; yêu cầu color scheme tối thay vì theo Windows.
- QSS chung đặt rõ màu tab/pane, vùng cuộn, combo/popup, bảng, input, nút,
  progress, menu và các trạng thái disabled/hover/focus.
- Khi nhận ApplicationPaletteChange, guard khôi phục palette sau khi Qt xử lý sự kiện;
  timer kết thúc khi palette đã đúng, không tự repaint liên tục.
- Hộp chọn tệp/màu dùng Qt để theo cùng theme của ứng dụng.
- Không còn áp dụng nền trong suốt cho mọi QWidget. Chỉ các surface đã đánh dấu
  mới trong suốt để nhìn ảnh bên dưới; các bảng giữ nền tối đọc được.

## Ảnh nền vẫn được đóng gói và hiển thị

Màn hình chính tiếp tục dùng `CoverBackground`, không thay ảnh bằng màu phẳng.
`BrandedDialog` dùng cùng `assets/bg.png` cho Cài đặt AI, Bản quyền, Lịch sử,
Âm thanh, chỉnh giao diện phụ đề, Tác vụ, đăng video và Hỗ trợ/Đăng ký.
Ảnh giữ tỷ lệ, phủ kín cửa sổ, có lớp tối để đọc chữ; Cài đặt AI cho ảnh hiện qua
tab/viewport/content, các group box nằm trên lớp tối.

Nguồn ảnh là `code/src/video_ai_studio/assets/bg.png`, được chuẩn bị từ `bg.png`
nguyên byte và đưa vào `_internal/video_ai_studio/assets` bởi spec. Logo và QR cũng
được đưa vào package. Máy khách không cần file `bg.png` trong thư mục dự án của chủ sở hữu.
Khi phát hành portable phải giữ `_internal` cùng EXE như hướng dẫn đóng gói hiện tại.
Không đổi file nền gốc, cấu hình, output, model hay trạng thái bản quyền.

## Kiểm chứng

- Ruff check và format --check đạt (93 file); pytest code/tests đạt **257 test**,
  report `logs/fixed-theme-local-regression.txt`.
- Probe Qt riêng từng process với palette sáng, tối và màu tương phản giả lập;
  so sánh raster màn hình chính và hai vị trí cuộn của Cài đặt AI, popup combo,
  chữ/trạng thái disabled và progress. Đổi palette khi cửa sổ đang mở phải trả về
  ảnh giống ban đầu; guard không còn timer lặp sau khi ổn định.
  Probe mở rộng đạt 4 ca/21,40 giây sau regression, không đổi implementation;
  report `logs/fixed-theme-palette-probes.txt`.
- Kiểm tra byte bg/logo/QR gốc bằng assets package và kiểm tra spec có đưa đủ ảnh vào.
- Đã xem screenshot source: nền chính, nhập Key, Cài đặt AI và QR.
- Kiểm chứng source local/offscreen chưa thay thế thử trực tiếp trên máy khách đang gặp lỗi.
  Sau đó đã build 0.4.5: 39 module khớp source, ảnh/logo/QR khớp nguyên byte,
  smoke theme/bg/QR/version, Whisper/giọng offline/decoder/tool và native startup gate đạt.
  Xem `14-windows-release.md`; report trong `logs/packaged-smoke-0.4.5.json`
  và `dist/VideoAIStudio/BUILD_INFO.json`.

Tham chiếu API: [QStyleHints.setColorScheme](https://doc.qt.io/qt-6/qstylehints.html#setColorScheme),
[QApplication.setStyle](https://doc.qt.io/qt-6/qapplication.html#setStyle),
[Qt Style Sheets](https://doc.qt.io/qt-6/stylesheet.html).
