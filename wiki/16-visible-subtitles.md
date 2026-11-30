# Hiển thị phụ đề trực tiếp — 0.1.3

Người dùng mở video bằng trình phát không hiện track phụ đề mềm. Chỉ xác nhận có track `mov_text`
không bảo đảm nhìn thấy chữ trong hình. Bản này bổ sung hai cách render chữ trực tiếp vào video.

## Lựa chọn trong ứng dụng

**Cách gắn phụ đề** có ở bước tùy chọn và ngay dưới bảng chỉnh sửa:

| Lựa chọn | Kết quả |
| --- | --- |
| Chữ luôn hiển thị ở dưới video | Mặc định job mới; thêm dải nền dưới hình, giữ toàn bộ hình gốc và render chữ Việt trên dải đó |
| Đè lên video | Chữ trắng đậm, viền tối, nền đen bán trong suốt ở phần dưới hình; giữ kích thước nguồn chẵn |
| Phụ đề có thể bật/tắt | Track MP4 `mov_text`; trình phát phải hỗ trợ và bật track |
| Không gắn chữ vào video | Lưu SRT riêng; từ 0.2.0 vẫn tạo MP4 nếu đã chọn chỉnh audio/đọc phụ đề |

Nền của chế độ đè lên video có độ phủ đen khoảng 75%, xuất hiện theo thời gian cue.
Chữ gốc trong hình được làm tối cùng vùng nền, chữ mới sáng và có viền để dễ đọc.
Hai chế độ render trực tiếp không cần bật track phụ đề trong trình phát.

Để xuất lại video đã dịch: mở **Lịch sử**, mở tác vụ, chọn cách gắn phụ đề và bấm
**Lưu / xuất lại video**. Không tải, nhận dạng hoặc dịch lại. Sửa phụ đề rồi xuất lại vẫn tạo
revision mới, giữ video gốc và các revision trước. File `source.mp4` tiếp tục là video gốc.

Manifest cũ không có `subtitle_style` được đọc là `soft`, đúng với file đã xuất trước đây.
Job mới mặc định `burn`; thêm `overlay` cho nền bán trong suốt. Tùy chọn xuất lưu trong manifest
và được phục hồi khi mở job. Đổi ngôn ngữ VI/EN giữ nguyên widget và lựa chọn.

## Thực thi

ASS được tạo từ các segment đang chỉnh sửa, có font trắng đậm/viền tối và ngắt dòng.
Chế độ dưới hình dùng `pad`; chế độ overlay dùng lớp hình nền ASS bán trong suốt theo cue.
FFmpeg render ASS vào H.264; audio xuất AAC. Không thêm track mềm song song trong hai chế độ này
để tránh trình phát hiển thị thêm một bản chữ trùng.

File ASS/font tạm dùng tên ASCII trong working directory riêng để tránh lỗi escape đường dẫn Windows
có dấu, dấu nháy hoặc ngoặc. Font Arial có sẵn trên Windows được dùng ở máy chạy, không đóng gói font
hệ thống vào bản phân phối. Thời gian ASS có độ chính xác centisecond; SRT/segment vẫn giữ timestamp gốc.
Export dùng worker và cùng cơ chế hủy FFmpeg/commit revision an toàn.

Tài liệu engine: [FFmpeg ASS/subtitle filters](https://ffmpeg.org/ffmpeg-filters.html#ass),
[padding video](https://ffmpeg.org/ffmpeg-filters.html#pad-1).

## Kiểm chứng

```powershell
.venv/Scripts/python.exe -m ruff check code
.venv/Scripts/python.exe -m ruff format --check code
.venv/Scripts/python.exe -m pytest code/tests -q
```

**51 test đạt**. Test FFmpeg/PyAV thực xác nhận pixel chữ trắng trong ảnh, dải nền dưới hình,
overlay làm tối nền khi có cue và trả lại hình khi hết cue. Kiểm tra xuất lại text đã sửa,
không sửa source/revision cũ và không đổi manifest khi export lỗi. Đường dẫn kiểm tra chứa dấu,
khoảng trắng, ngoặc vuông và dấu nháy. UI kiểm tra đổi sang cả hai kiểu trực tiếp mà không gọi lại AI,
giữ lựa chọn khi đổi VI/EN và đọc manifest cũ đúng kiểu track mềm.

Đã xuất lại video người dùng với 110 dòng bằng phụ đề đã lưu. Hai bản bổ sung nằm riêng trong
`output/<job_id>/exports-visible/<timestamp>/`, kèm SRT/JSON và ảnh xem trước.
Các bản xuất bổ sung này không đổi manifest/draft hiện tại của người dùng; trong app có thể tự chọn
kiểu xuất để tạo revision như hướng dẫn trên. Bằng chứng local: `cache/visible-subtitles-result.json`
và `cache/caption-final-overlay.png`, `cache/caption-final-burn.png`.

Bản xuất thực dài 141,572 giây: overlay 1024×576, dưới hình 1024×688, H.264/AAC;
ảnh tại khoảng 44,2 giây xác nhận chữ Việt có dấu. Source và manifest gốc giữ nguyên.
EXE 0.1.3 đã cập nhật tại `dist/VideoAIStudio/VideoAIStudio.exe`, giữ config/output/draft;
smoke từ thư mục tạm đạt UI 7 bước, decoder, FFmpeg và Deno (`cache/packaged-0.1.3-final.json`).
Kiểm tra render pixel chạy từ source; lượt smoke EXE không chạy AI hoặc render lại toàn video.

Giới hạn: không xóa nội dung chữ đã có trong ảnh, không khôi phục hình bị chữ gốc che;
chưa có giao diện tùy chỉnh font/vị trí/độ mờ. Chưa kiểm chứng mọi video có rotation metadata,
subtitle chồng lấn dài hoặc mọi hệ thống font trên máy khác. Video nguồn có kích thước lẻ được pad
để tương thích H.264/yuv420p. Chất lượng bản dịch vẫn phụ thuộc model/ASR và chỉnh sửa người dùng.
