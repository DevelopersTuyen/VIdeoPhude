# Nền phụ đề và nhạc nền — 0.4.0

Source 2026-12-04 sau 0.5.4: đã thêm kéo vùng phụ đề lên/xuống, thanh trượt/ô vị trí %, nút
Trên/Giữa/Dưới và đổi chế độ ngay trong cửa sổ tùy chỉnh. Áp dụng cho overlay, di chuyển cả nền và chữ;
kiểu dưới hình giữ dải riêng. Vị trí lưu trong tác vụ/draft và dùng khi xuất lại, không chạy lại AI.
Preview tính cả khung crop/fit và đoạn bắt đầu đã chọn. Đã có trong product 0.5.5; xem `40-caption-position.md`.

## Tùy chỉnh phụ đề

Chọn **Đè lên video** hoặc **Chữ luôn hiển thị ở dưới video**, mở **Tùy chỉnh nền & chữ phụ đề**
ở bước tùy chọn hoặc cạnh kiểu xuất dưới editor. Điều chỉnh rộng 10–100%, cao tối thiểu 0–60%,
màu nền, độ đậm 0–100%, màu chữ và cỡ chữ 50–200%. Chiều cao 0 là tự động; nền có thể mở rộng
để không cắt chữ. Nếu nội dung quá cao so với overlay, tăng rộng/giảm cỡ/rút gọn câu trước khi xuất.
Tỉ lệ dựa trên khung hình gốc. Trong suốt = 0%, đặc = 100%; overlay cho thấy hình phía sau nền.
Kiểu dưới hình thêm dải đen nên không tạo video trong suốt. Nền chỉ hiện khi cue hoạt động.

Cửa sổ xem bố cục bằng frame đầu từ file local hoặc nền minh họa khi chưa có video.
Giải mã trong worker, không tải video/gọi AI để xem thử. Chọn **Áp dụng**, rồi **Bắt đầu tự động**
hoặc **Lưu / xuất lại video**. Kích thước/màu/alpha chỉ áp dụng burn/overlay, không áp dụng SRT/track mềm.
`SubtitleAppearance` lưu trong options với mặc định tương thích manifest cũ; `caption_geometry` dùng chung
cho preview và renderer ASS. Preview minh họa bố cục, không khẳng định trùng pixel tuyệt đối.
Chữ được escape để không thành lệnh ASS. Player dùng bản xuất để phản ánh nền/chữ đã áp dụng.

## Nhạc nền

Mở **Âm thanh, giọng đọc & nhạc nền → Nhạc nền**, chọn file local, chỉnh âm lượng và tùy chọn lặp.
**Nghe thử nhạc** kiểm tra/giải mã frame audio đầu trong worker rồi phát Qt; dùng Dừng nghe để dừng.
Có thể chỉ giữ nhạc khi mute tiếng gốc, hoặc trộn cả tiếng gốc + giọng đọc + nhạc. Dùng offline theo Key còn hạn.

Nhạc dài cắt theo video; nhạc ngắn không lặp kết thúc tự nhiên rồi bù im lặng, không làm video ngắn đi.
Mix stereo 48 kHz/AAC, limiter để hạn chế vỡ tiếng; giữ track `mov_text` khi dùng phụ đề mềm.
File nhạc không bị sửa hoặc gửi tới dịch vụ online. Cần giữ file tại đường dẫn đã chọn để xuất lại sau này.
Thiếu file/audio không hợp lệ báo trước download/AI; đầu vào giới hạn giao thức file/pipe/crypto,
không nhận URL hoặc playlist tự lấy tài nguyên mạng.

`AudioOptions.music_path/music_volume/music_loop` mặc định tắt nhạc cho job cũ.
Audio, appearance và kiểu xuất lưu trong draft cùng các dòng editor. Chỉ commit manifest sau khi revision mới
hoàn thành; lỗi giữ nguyên source và bản xuất trước. Đổi nền/nhạc ở editor không chạy lại ASR/dịch.

## Kiểm chứng

`code/tests/test_caption_music.py` dùng media tổng hợp: pixel màu nền/chữ, kích thước/alpha, cue bật/tắt;
spectrum ba nguồn âm, mute/lặp/không lặp/nhạc dài, thời lượng, track mềm, manifest/draft, rollback và preflight.
UI kiểm tra Việt/Anh, đổi màu/giải mã frame nền, giữ lựa chọn và nghe nhạc offline.
Ảnh và báo cáo: `logs/caption-appearance-vi-0.4.0.png`, `logs/background-music-vi-0.4.0.png`,
hai bản tiếng Anh tương ứng, `logs/caption-music-ui-0.4.0.json`.
209 test Python + 25 test Apps Script đạt, lint/format/pip check đạt. EXE 0.4.0 chính và alias đã cập nhật.
31 module PYZ khớp source; smoke hai màn hình mới, decoder, Whisper cache, giọng Windows, FFmpeg/Deno
và kiểm tra startup bản quyền đều đạt bằng profile QA mới. Báo cáo `logs/packaged-smoke-0.4.0.json`;
cấu hình, Key và dữ liệu portable cũ được giữ nguyên. Chưa thử mọi codec/thiết bị âm thanh hoặc Windows sạch khác.

Tham chiếu: [FFmpeg amix](https://ffmpeg.org/ffmpeg-filters.html#amix),
[apad](https://ffmpeg.org/ffmpeg-filters.html#apad), [input looping](https://ffmpeg.org/ffmpeg-doc.html).
