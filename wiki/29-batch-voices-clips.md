# Ưu tiên 2–4–6: hàng loạt, giọng theo nhân vật, cắt/đổi khung

Cập nhật 2026-12-02. Đã triển khai/kiểm tra source và có trong **product/ZIP 0.5.0**.
304 test Python + 25 API đạt; smoke/native startup gate và source modules đạt.
Giữ config/model/Key/output/draft của bản portable cũ. Các số đo/test 277 bên dưới là mốc triển khai ban đầu.

## 2. Xử lý hàng loạt

Mở **Xử lý hàng loạt** bên dưới ô nguồn video trên màn hình chính. Có thể dán link,
đường dẫn tệp, chọn nhiều video hoặc chọn một thư mục. Mỗi nguồn một dòng; thư mục
chỉ lấy video ở cấp hiện tại, không đi vào thư mục con. Loại nguồn trùng, tối đa 200
nguồn trong một đợt; không tự tải cả kênh hoặc playlist.

Chọn chung chế độ, ngôn ngữ, model, chất lượng tải, kiểu phụ đề, âm thanh và cấu hình
cắt/khung. **Kiểm tra danh sách** chỉ nhận dạng nguồn trong worker, chưa tải video hay
chạy AI. Mỗi nguồn có kết quả riêng. Đổi danh sách hoặc tùy chọn sẽ yêu cầu kiểm tra lại.
Sau đó bấm **Đưa video hợp lệ vào hàng đợi** để bắt đầu. Nguồn lỗi được giữ lại để sửa,
các video đã vào hàng đợi không bị thêm lặp khi kiểm tra lại phần còn lại.

Hàng đợi cũ tiếp tục quản lý tiến độ, tạm dừng/chạy tiếp và checkpoint: tối đa 3 job
hoạt động, tải 2, các pha AI/giọng/xuất dùng giới hạn tài nguyên hiện có. Mỗi video có
thư mục và bản options riêng, cùng một snapshot cấu hình lúc xác nhận. Tệp local có
thể kiểm tra offline; URL và giọng Edge vẫn bị chặn khi không có quyền Internet.

## 4. Giọng theo nhân vật

Ở bước hoàn thành, mở **Giọng theo nhân vật**. Tạo/tên nhân vật, chọn nam/nữ, tốc độ,
cao độ và khoảng nghỉ, rồi gán từng câu bằng dropdown. Đây là **phân vai thủ công**;
chưa có tự nhận diện người nói, nhân bản giọng hay lip-sync.

Các nhân vật dùng chung engine/ngôn ngữ/consent ở **Âm thanh & giọng đọc**. Câu chưa
gán dùng giọng mặc định. Việc gán không tự bật TTS hoặc tự gửi văn bản online; cần bật
**Tạo giọng đọc**, cho phép online nếu dùng Edge, rồi **Lưu / xuất lại video**.
Mỗi ngôn ngữ/engine cung cấp những giọng đã có; không tự tạo thêm voice model.

Tên có thể sửa mà không mất phân vai vì cue tham chiếu ID ổn định. Hồ sơ tối đa 32
nhân vật, lưu trong options; ID nhân vật theo cue được lưu trong segments và draft.
Cache giọng phụ thuộc nội dung/voice/rate/pitch/pause: sửa một hồ sơ chỉ tạo lại các
nhóm liên quan, không mất cache giọng khác. Chọn voice và tạo WAV đều chạy trong worker.
Giọng vẫn được căn đúng khoảng thời gian của nhóm; các câu chồng thời gian với nhân
vật khác được báo lỗi để chỉnh lại, chưa trộn hội thoại đồng thời.

## 6. Cắt video và đổi khung

Mở **Cắt video & khung hình** ở tùy chọn hoặc bên dưới editor. Đặt bắt đầu/kết thúc
bằng giây trên timeline gốc; có tùy chọn đến cuối. Chọn giữ gốc, 9:16, 1:1, 16:9;
cạnh ngắn 480/720/1080 khi đổi khung. Chọn giữ đủ hình có viền đen hoặc phủ kín/cắt
phần thừa, điều chỉnh vị trí ngang/dọc 0–100%. Preview dùng frame đầu local được đọc
trong worker, minh họa bố cục; chưa có frame thì hiển thị khung màu và lời giải thích.
Form có vùng cuộn, nút Áp dụng/Đóng nằm ngoài vùng cuộn.

Tác động ở **bước xuất**: ASR/dịch vẫn dùng nguồn gốc để giữ khả năng chỉnh lại đoạn
khác sau này. Source giữ nguyên; FFmpeg tạo media tạm và revision mới. Editor/segments
JSON dùng thời gian gốc; SRT và giọng đọc xuất được cắt/đổi mốc về 0 của đoạn xuất.
Player phát file xuất thực tế, tìm câu sẽ trừ offset bắt đầu. Đổi lựa chọn rồi Lưu /
xuất lại không chạy lại ASR/dịch. Cắt sát giữa câu giữ nguyên nội dung cue giao với
đoạn cắt, chưa có căn từ để cắt bỏ riêng từng từ.

Khung đầu ra tính cả dải phụ đề bên dưới, tránh làm sai kích thước 9:16/1:1/16:9.
Kiểu dải dưới có thể thêm viền để giữ toàn bộ hình/chữ trong khung. Đoạn xuất không
có câu phụ đề sẽ báo không có phụ đề khi ở chế độ tạo/dịch; có thể dùng **Chỉ tải
video** để cắt/xuất đoạn không lời, không cần model. Download-only cũng có nút xuất lại
và có thể khôi phục đoạn/khung gốc từ nguồn giữ lại.

## Kiểm chứng và giới hạn

- Full regression **277 Python test đạt** (139,59 giây); ruff check và format đạt
  (99 file). Report `logs/batch-voices-clips-final-tests.txt`.
- Sau điều chỉnh form cuộn/tooltip và ghi timing download-only, chạy lại 20 ca chức năng
  ở `code/tests/test_batch_voices_clips.py`: report `logs/batch-voices-clips-ui-final-tests.txt`.
- FFmpeg/PyAV thật: thời lượng cắt, kích thước 3 tỉ lệ, audio, pixel crop trái/phải,
  SRT/track mềm và dải phụ đề, giữ hash nguồn và rollback revision khi lỗi.
- PCM tần số giả lập phân biệt hai nhân vật đúng đoạn, đổi một hồ sơ chỉ tạo lại cache
  của hồ sơ đó, round-trip manifest/draft cũ/mới, hủy batch và không tự tải trước xác nhận.
- Đã tạo WAV **6 giây bằng hai giọng Windows nam/nữ tiếng Anh thật**, không gọi mạng;
  report `logs/batch-voices-clips-local-qa.json`. Không suy ra chất lượng nhiều nhân vật
  tiếng Việt hoặc độ tự nhiên từ mẫu tiếng Anh này.
- Đã xem screenshot source VI/EN của cả ba màn hình tại `build/batch-voices-clips-qa/`;
  QA dùng dữ liệu mẫu và cấu hình riêng, không ghi dữ liệu khách/Google.
- Chưa đo hiệu năng 20 video thật với model cùng lúc, chưa nghiệm thu Edge tiếng Việt
  nhiều nhân vật và chưa build EXE mới. Native product 0.4.5 vẫn là bản trước thay đổi.
