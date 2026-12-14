# Tên tác vụ và phiên đăng nhập Khám phá

Product **0.5.9**, build `rebuild-0.5.9-20261205-000327`, đã kiểm tra EXE/ZIP ngày 2026-12-05. Xem `14-windows-release.md`.

## Tên tác vụ

Tác vụ mới nhận tên như `Video • 04/12/2026 22:41:07 • 02:22 • Tiêu đề video`.
Ngày giờ lấy lúc tạo tác vụ, hiển thị theo múi giờ máy người dùng; thời lượng là độ dài video nếu đã biết.
Nguồn chỉ có ID số/chuỗi hash sẽ được bỏ khỏi nhãn. Tiêu đề có nghĩa vẫn được giữ sau ngày giờ/thời lượng.

`task_name` lưu trong `job.json`, dùng trong Tác vụ, Lịch sử và thông báo Telegram. Tiếp tục,
mở lại hay xuất bản sửa giữ tên và ngày tạo ban đầu. Manifest cũ thiếu trường này có nhãn tương thích
từ thời điểm tạo/metadata, không đổi ID, thư mục output, URL, tiêu đề nguồn hoặc checkpoint.

## Kiểm tra đăng nhập

Trong Khám phá, chọn Douyin hoặc Rednote sẽ hiện từng hàng với:

- **Kiểm tra đăng nhập**: kiểm tra trang nền tảng trong phiên đã lưu, chạy worker.
- **Mở trình duyệt đăng nhập**: mở cửa sổ Edge/Chrome/Cốc Cốc riêng của Video.O.T để người dùng tự đăng nhập
  hoặc hoàn tất xác minh trên nền tảng. Không đọc mật khẩu hay tự điền OTP.
- Trạng thái: chưa kiểm tra, đã nhận diện đăng nhập, cần đăng nhập, cần xác minh, bị hạn chế hoặc chưa xác định.
  Khi cần đăng nhập, nhãn hướng dẫn bấm nút mở trình duyệt. Không coi việc có trang hay có cookie là đã đăng nhập.

Kiểm tra mở màn hình không tự gọi mạng; nút Kiểm tra/Mở là thao tác chủ động. Mất mạng/bận/đang đóng
thì các nút bị vô hiệu hóa. VI/EN cập nhật tại chỗ. Tìm công khai/chỉ mục vẫn được phép khi chưa kiểm tra;
đăng nhập không đảm bảo nền tảng sẽ trả kết quả.

Phiên Chromium lưu tại `.private/research-browser/profile`. Trình duyệt đã chọn được giữ lại trong
`browser-path.txt`, dùng chung cho kiểm tra, đăng nhập và cả Tìm video/Tìm ngầm của cửa sổ Khám phá.
Trình duyệt cá nhân ngoài ứng dụng có phiên riêng. Hồ sơ có khóa OS để không mở trùng/đính vào phiên khác,
CDP chỉ trên localhost; đóng bằng Browser.close để lưu phiên trước khi dọn process app sở hữu.
Không xóa profile khi hoàn tất hoặc hủy. Nếu trình duyệt cũ không còn cài, yêu cầu cài lại thay vì âm thầm
dùng trình duyệt khác với phiên không đọc được. Không xuất cookie vào log hay đưa `.private` vào Git/gói khách.

Cửa sổ đăng nhập kiểm tra tối đa 10 phút, tự đóng khi nhận diện đăng nhập; có thể bấm Dừng/đóng cửa sổ.
Đóng trước khi xác nhận sẽ báo chưa xác định, cho phép mở/kiểm tra lại. CAPTCHA/xác minh hoặc
hạn chế IP vẫn cần người dùng giải quyết trên nền tảng; không tự vượt qua.

## Kiểm chứng

- `.venv/Scripts/python.exe -m pytest code/tests UngdungQuanLyKey/tests -q`: **646 đạt**, 117,61 giây;
  log `logs/discovery-login-regression.txt`, metadata `.json`. Kiểm thử cũ yêu cầu tên nguyên tiêu đề đã
  cập nhật sang tên mới và kiểm tra giữ nguyên khi đổi ngôn ngữ.
- `test_job_names.py`: tạo/lưu/load/Lịch sử/restore/xuất bản sửa, nguồn số, duration, ngày địa phương,
  manifest cũ. `test_platform_sessions.py`: trạng thái, hủy, offline, khóa phiên, worker UI và VI/EN.
- Sau chốt kích thước cửa sổ profile, chạy lại `test_job_names.py`, `test_platform_sessions.py`,
  `test_browser_startup.py`, `test_platform_search.py`, `test_content_research.py`: **90 đạt**, 3,35 giây.
- `logs/discovery-login-native.json`: Windows/Chromium thật với 8 DOM fixture được đánh dấu riêng,
  cookie thử nghiệm lưu qua đóng/mở profile; giao diện VI/EN tại chỗ, ảnh trong folder của report.
- Trang công khai thật với **profile mới, không có tài khoản cá nhân**: Douyin yêu cầu xác minh;
  Rednote nhận diện chưa đăng nhập. Không coi hai phép này là đăng nhập thành công bằng tài khoản thật.
- `logs/task-names-native.json`: bảng Tác vụ/Lịch sử Windows thật với nhãn ngày giờ/thời lượng,
  khớp manifest; ảnh trong folder của report.
- Ruff check/format 152 file và pip check đạt, lockfile không đổi.

Chưa dùng tài khoản cá nhân để kiểm chứng đăng nhập thành công rồi tìm video live trên hai nền tảng.
Dấu hiệu đăng nhập dựa trên DOM có thể thay đổi; thiếu bằng chứng sẽ báo chưa xác định.
Lượt kiểm tra tập trung từng phát hiện timeout gửi lại Telegram (tác vụ đã hoàn tất); kiểm tra riêng
và hai lượt 56 ca có thêm theo dõi exception đều đạt. Chưa xác định được nguyên nhân timeout này;
không coi các lượt chạy lại là chứng minh đã sửa một lỗi Telegram riêng.
EXE/ZIP mới nhất 0.5.9 ở `14-windows-release.md` đã chứa hai thay đổi này.


## Chốt đóng gói 0.5.9 — 2026-12-05

Đã chạy lại **648 Python + 37 API**, Ruff 153 file, source diagnostics và kiểm tra EXE/ZIP giải nén.
Log `logs/release-059-regression.txt` và `.json`, `logs/release-059-api-tests.txt`.
Lần chuẩn bị build tái hiện thêm Windows từ chối rename khi một reader mở tệp JSON không cho phép xóa.
`write_json` thử lại rename có giới hạn tối đa khoảng 300 ms cho lỗi Windows 5/32/33, không chạy lại
pipeline hoặc gửi video. Hai ca Windows thật xác minh khóa ngắn rồi lưu thành công và khóa lâu thì báo lỗi,
giữ nguyên JSON cũ, không để file tạm. 58 ca liên quan đạt sau sửa.
Đây là lỗi file-sharing đã tái hiện được; chưa kết luận nó giải thích mọi timeout Telegram lịch sử.
