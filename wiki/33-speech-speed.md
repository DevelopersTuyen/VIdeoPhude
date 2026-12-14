# Giảm xử lý thừa và xác định bước đang chậm

Đã có trong EXE/ZIP **0.5.2**, ngày 2026-12-02. Bổ sung cho luồng
[dịch và tạo giọng song song](32-translation-speech.md), không đổi dependency hoặc tự thay model.

## Hai tối ưu đã làm

1. Trong một lô tạo giọng, các nhóm có cùng fingerprint chỉ tổng hợp một lần. Fingerprint vẫn gồm
   engine, voice, ngôn ngữ, văn bản, rate/pitch/pause. Các câu giữ timestamp riêng khi ghép.
   Đổi giọng hoặc thông số vẫn tạo WAV khác. Kiểm tra cache một lần mỗi key; cache hỏng được tạo lại.
   Số đếm tiến độ tính theo nhóm phụ đề, không phải số request: 8 câu trùng vẫn hoàn tất 8/8.
2. Khi rate và pitch đều 0, PyAV đã có trong ứng dụng trực tiếp giải mã và resample WAV/MP3 thành
   PCM16 mono 24 kHz, bỏ việc khởi động một tiến trình FFmpeg cho từng phần câu.
   Nếu thay tốc độ/cao độ, giữ nguyên nhánh filter FFmpeg hiện có. Khoảng nghỉ Windows/Edge,
   metadata câu, cache, hủy và ghép timeline vẫn được kiểm tra. Chỉ mở đầu vào local với whitelist protocol.

Không tăng giới hạn gọi Edge; vẫn 2 nhóm song song, Windows 1. Không gửi văn bản sang dịch vụ khác.
Không sửa cấu hình cá nhân, Key, dữ liệu output hoặc tác vụ đang chạy.

## Đo trên mẫu local

`build/check_speech_speed.py`, báo cáo `logs/speech-speed-native.json`:

| Phép đo | Trước | Sau |
| --- | ---: | ---: |
| 8 câu giống nhau, giọng Windows Zira thật | 8 lần tổng hợp, 37,93 giây | 1 lần, 4,83 giây |
| Giải mã WAV ngắn, trung vị 8 lượt | 195,98 ms | 29,06 ms |
| Giải mã MP3 ngắn, trung vị 8 lượt | 177,35 ms | 16,87 ms |

Phép đo câu lặp dùng cùng decoder cho cả hai nhánh để tách riêng hiệu quả giảm số lần tổng hợp.
Mẫu tự viết, không đọc/gửi nội dung khách hoặc gọi giọng online. Artifact ở
`build/speech-speed-c84f5f5f/`. Không suy ra toàn video nhanh gấp 8 lần: mức lặp và tỷ lệ thời gian
của từng bước quyết định lợi ích. Các số đo có thể đổi khi tác vụ khác đang dùng CPU.

So sánh PCM: chênh thời lượng 21,33 ms trên hai mẫu, phần đuôi WAV thêm là im lặng.
Filter `atempo=1` cũ vẫn gây dịch mẫu nhỏ; sau căn chỉnh 83/94 mẫu, tương quan waveform
0,978/0,966. Lượt so sánh đầu dùng tương quan tại cùng chỉ số nên không đạt; đã sửa **phép đo**
để căn delay trước khi so sánh, không che lỗi bằng cách đổi giọng hoặc resynthesize.
Không khẳng định PCM giống từng byte hay đã đánh giá chất lượng bằng người nghe.

## Kết quả kiểm thử

- `python -m pytest code/tests`: **327 passed in 181.99s**; `logs/speech-speed-full-tests.txt`.
- Focused 51 ca đạt, `logs/speech-speed-focused.txt`; ruff check/format đạt, 111 file.
- 7 ca mới: lặp câu chỉ tổng hợp một lần, tiến độ đủ 8/8, tái tạo cache hỏng/đổi tham số;
  decode WAV/MP3 stereo 22,05 kHz thành mono 24 kHz và hủy; Windows/Edge không spawn FFmpeg
  khi không chỉnh giọng nhưng giữ pause; rate/pitch tùy chỉnh tiếp tục qua FFmpeg và kiểm tra audio thật.
- Regression gồm decoder faster-whisper/PyAV đang pin, checkpoint, clip, phân vai, ghép/xuất và hàng đợi.
  Không nâng PyAV/faster-whisper hoặc thay requirements Windows.

## Điểm cần ưu tiên trên máy hiện tại

Đọc chỉ metadata/cấu hình, `logs/speech-speed-runtime-diagnosis.json`:

- Local đang chọn `large-v3`, `cpu / int8`, dịch `qwen3.5:4b`; product chọn `base`, `cpu / int8`.
- Tác vụ 32,95 phút: ASR 3.292,71 giây (~55 phút), dịch 2.014,60 giây (~34 phút).
- Tác vụ 22,4 phút: ASR 5.245,56 giây (~87 phút), dịch 3.596,65 giây (~60 phút).
- Hai tác vụ trên có trạng thái hủy ở bước phụ đề, nên không có số đo toàn bộ xuất/giọng để so sánh.
  Tác vụ mới nhất còn ở bước nhận dạng, không can thiệp hay dừng tiến trình đó.

Nhận định từ log: giảm chi phí giọng hữu ích, nhưng ASR và dịch đang tốn nhiều thời gian.
Với tác vụ mới nên thử `base` hoặc `small` trên CPU/int8 và đánh giá lại độ đúng trên mẫu cùng ngôn ngữ;
đây là lựa chọn đánh đổi tốc độ/độ chính xác, không tự ép cấu hình hoặc cam kết hệ số tăng tốc.
Không lấy số đo A100 của upstream áp vào máy Intel này.

Nguồn chính thức: [Whisper — kích thước model và đánh đổi tốc độ/chất lượng](https://github.com/openai/whisper#available-models-and-languages),
[faster-whisper — CPU int8 và benchmark](https://github.com/SYSTRAN/faster-whisper#benchmark).
