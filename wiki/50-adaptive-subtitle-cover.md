# Nền phụ đề tự co giãn theo chữ gốc

Đã đóng gói trong **0.5.11**; kiểm tra EXE và ZIP giải nén mới đạt. Xem [bản phát hành](14-windows-release.md) để biết gói gửi khách và giới hạn kiểm chứng.

## Sử dụng

Trong **Tùy chọn nền, chữ phụ đề**, chọn **Đè lên video**, bật **Tự co giãn nền che theo chữ gốc từng câu**.
Khung vàng là vùng tìm chữ, dùng vị trí dọc và chiều cao vùng dò để giới hạn vùng này.
Bấm **Dò chữ trong ảnh xem trước** để kiểm tra khung hiện tại. Cửa sổ từ bảng phụ đề lấy ảnh
ở giữa câu được chọn; cửa sổ từ Edit video dùng khung hình đang dừng.

Nền tự đổi chiều rộng/chiều cao theo vùng chữ gốc đã nhận và câu dịch. Độ rộng thủ công trở thành
giới hạn xuống dòng của câu dịch; nền có thể vượt giới hạn đó để chứa chữ gốc. Chiều cao nền
thủ công được bỏ qua khi bật tự động. Có khoảng đệm, màu, độ đậm nền, màu/cỡ chữ và chỉnh vị trí dọc.
Để che kín chữ cũ, chọn độ đậm nền 100%; độ đậm thấp hơn vẫn có thể nhìn thấy chữ cũ.
Tắt tự động để dùng bố cục thủ công như trước. Các giá trị lưu trong job, draft, revision và queue.

## Thực hiện

- `media/caption_cover.py` dùng bộ phát hiện chữ PP-OCRv4 đi kèm `rapidocr-onnxruntime==1.4.4`.
  Chỉ nạp detector, chạy ONNX Runtime CPU với hai luồng; không cần Ollama, CUDA, tài khoản
  hoặc mạng, không gửi frame đi đâu và không tải model lúc chạy. Giới hạn kích thước suy luận
  theo cạnh dài để tránh phóng lớn quá mức vùng dò mỏng/video toàn cảnh.
- Khi xuất, lấy mẫu trong mỗi câu, gồm gần hai biên; các mẫu cách tối đa 0,75 giây.
  Gộp vùng chữ phát hiện trong các mẫu của câu để nền ổn định trong câu. Khung lấy tại/trước
  thời điểm mẫu, tránh vô tình lấy chữ của câu kế tiếp. Tái dùng kết quả khi trùng frame.
- Tính tọa độ sau trim/crop/fit; renderer dùng ASS vector và chữ căn giữa theo từng cue.
  Kích thước video không đổi trong chế độ đè lên. Không áp dụng cho soft subtitles hoặc dải dưới ảnh.
- Dò và xuất chạy trong worker, có kiểm tra hủy giữa frame/lần suy luận, tiến độ dò chiếm
  25% đầu của bước gắn phụ đề. Thời gian một lần suy luận ONNX không ngắt giữa chừng.
- Đường xuất ngắn và xuất theo chunk đều gọi cùng renderer. Chunk hoàn thành tiếp tục được
  đối chiếu hash và dùng lại; bật tự động/đổi cấu hình làm thay đổi chữ ký xuất. Khi tắt, chấp nhận
  cả chữ ký từ trước nâng cấp và chữ ký có giá trị mặc định tường minh, giữ phần xuất đã lưu.
- Thêm pins OCR/OpenCV/pyclipper/Shapely/six vào lock và dữ liệu package vào PyInstaller spec.
  Giữ nguyên faster-whisper 1.2.1, PyAV 18.1.1 và các pin cũ; notices khi build ghi rõ có OCR đi kèm.

## Giới hạn

Đây là phát hiện vùng chữ, không xóa/inpaint nội dung hình ảnh. Bộ dò có thể bỏ sót chữ mờ,
chữ quá nhỏ/chạy rất nhanh, hoặc gộp cả nhãn khác nếu nhãn nằm trong vùng dò. Khi không nhận
được chữ, nền co theo câu dịch và vị trí thủ công. Không có cue thì không vẽ nền; vùng chữ xuất
hiện ngoài thời gian phụ đề hoặc giữa hai mẫu có thể cần chỉnh tay. Xem trước chỉ phân tích
khung đang hiển thị, không thay cho phép dò nhiều mẫu khi xuất. Chưa đo toàn bộ video dài/máy khách.

## Kiểm chứng

- `code/tests/test_adaptive_cover.py`: kiểm tra tùy chọn/migration, OCR và MP4 thật với câu
  gốc dài/câu dịch ngắn, thu nền ở câu sau, nhiều dòng, khoảng không cue, giữ logo phía trên,
  trim/fit/crop, chặn tọa độ tại mép, hủy, worker Qt/VI/EN và giữ chunk khi tiếp tục xuất.
- `logs/adaptive-cover-native/`: xuất thử hai câu đầu của video nguồn chữ Trung sẵn trên máy,
  MP4 7,7 giây, so sánh khung nguồn/kết quả và ảnh cửa sổ VI/EN 800×600. Đây là bằng chứng
  riêng trên clip mẫu, không phải cam kết nhận đúng mọi video. Không đưa video/ảnh thật vào repo.
- `.venv/Scripts/python.exe -X utf8 -u -m pytest code/tests UngdungQuanLyKey/tests -vv -o faulthandler_timeout=60 --junitxml=logs/adaptive-cover-regression.xml`:
  **736 đạt**, không lỗi/bỏ qua, 168,52 giây. Chốt đổi ngôn ngữ trạng thái và vòng đời cửa sổ:
  `pytest code/tests/test_adaptive_cover.py code/tests/test_caption_position.py code/tests/test_video_editor.py -q`
  **53 đạt**, 30,77 giây.
- Ruff check/format 169 file, pip check và git diff --check đạt (Git nhắc chuẩn hóa CRLF).
  Kiểm tra `collect_data_files` có YAML và model detector ONNX trong dữ liệu build; chưa build/chạy
  EXE mới trên máy sạch. Các package nặng cũ, PyAV/faster-whisper decoder được giữ pin và chạy hồi quy.

Tham chiếu upstream: [RapidOCR](https://github.com/RapidAI/RapidOCR),
[package 1.4.4](https://pypi.org/project/rapidocr-onnxruntime/1.4.4/).
