# Nhận diện Video.O.T — 0.2.1

Tên hiển thị đổi từ Video AI Studio sang **Video.O.T**; logo dùng đúng `logo.png` do người dùng cung cấp
ở gốc dự án. Không chỉnh sửa nội dung hoặc ghi đè PNG gốc.

## Phạm vi

- Header có logo và chữ Video.O.T; tiêu đề cửa sổ và catalog VI/EN dùng cùng tên.
- QApplication/MainWindow đặt icon từ PNG; Windows process có AppUserModelID riêng để dùng icon ứng dụng trên thanh tác vụ.
- EXE chính: `dist/VideoAIStudio/Video.O.T.exe`, có icon Windows và ProductName/FileDescription là Video.O.T.
- QSettings vẫn dùng namespace cũ để giữ lựa chọn ngôn ngữ; thư mục config/output/cache/draft và package Python không đổi tên.
- Tài liệu mở app và build script in đúng tên EXE mới. Bản EXE tên cũ có thể giữ làm alias tương thích trong bundle đã có.

## Tài nguyên và build

`code/scripts/prepare_branding.py` sao chép nguyên byte PNG vào `code/src/video_ai_studio/assets/logo.png`,
tạo `app.ico` với 16/24/32/48/64/128/256 px và `code/windows-version.txt` từ phiên bản trong pyproject.
ICO chứa PNG được thu nhỏ giữ tỉ lệ/alpha; không thêm dependency Pillow hoặc model tạo ảnh.

Spec PyInstaller gọi script chuẩn bị này trước khi build và đóng gói PNG vào package assets.
Script chuẩn bị chạy trong tiến trình con để không nạp Qt hoặc làm thay đổi lựa chọn runtime DLL của tiến trình đóng gói.
Runtime tìm ảnh tương đối theo module nên chạy source, wheel hoặc EXE từ working directory khác vẫn tìm được logo.

## Ảnh nền cửa sổ chính — `bg.png`

- Nguồn: `bg.png` ở gốc dự án (1672×941), không chỉnh sửa hay ghi đè. `prepare_branding.py` sao chép
  nguyên byte vào `code/src/video_ai_studio/assets/bg.png`; spec PyInstaller đóng gói cùng logo.
- `ui/background.py` (`CoverBackground`) vẽ ảnh trên chính cửa sổ chính (phủ cả thanh trạng thái):
  giữ tỉ lệ, phủ kín, cắt giữa, lớp tối mỏng để chữ dễ đọc; cache ảnh đã co theo kích thước cửa sổ.
  Thiếu/hỏng ảnh thì tô màu tối `#0b111b`, ứng dụng vẫn dùng được.
- Stylesheet: widget mặc định trong suốt; sidebar, thẻ, ô nhập, bảng, nhóm tùy chọn dùng nền bán trong suốt.
  Hộp thoại, QMessageBox, menu, tooltip và danh sách xổ xuống của QComboBox giữ nền đặc để không bị nhìn xuyên.
- Kiểm chứng: 6 test trong `code/tests/test_background.py` (asset khớp byte với `bg.png`, có trong spec,
  phủ kín ba tỉ lệ cửa sổ và không co lại khi cùng kích thước, fallback khi thiếu ảnh, góc dưới cửa sổ là ảnh,
  quy tắc nền đặc cho popup). Ảnh offscreen xác nhận trang nhập link, trang kết quả và hộp thoại Nền tảng.
  Chưa build lại EXE.

## Kiểm chứng

10 test workflow/UI đạt, lint/format đạt. Kiểm tra widget và ảnh VI/EN xác nhận tên/header/icon,
PNG copy khớp nguyên bản và ICO có đủ bảy kích thước. Bằng chứng local:
`cache/branding-validation.json`, `cache/branding-vi.png`, `cache/branding-en.png`.

Đã đối chiếu bảy tài nguyên icon nhúng trong PE với ICO tạo từ PNG và kiểm tra ProductName,
FileDescription, OriginalFilename, FileVersion 0.2.1. Bản đã cập nhật ở `dist/VideoAIStudio/Video.O.T.exe`;
alias tên cũ cũng đã cập nhật, config giữ nguyên và các DLL xử lý hiện có không đổi.
Smoke EXE từ thư mục tạm đạt tên/icon UI, 7 bước, decoder/FFmpeg/Deno.
Report: `cache/exe-branding-validation.json`, `cache/branding-publish.json`, `cache/packaged-0.2.1-final.json`.

Các kiểm chứng chức năng 61 test, TTS/video thực của 0.2.0 được giữ như bản ghi trước;
thay đổi này không phải một lượt nghiệm thu chất lượng AI mới.
