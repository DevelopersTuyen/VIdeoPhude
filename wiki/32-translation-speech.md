# Tạo giọng ngay khi nhóm dịch hoàn tất

Đã có trong EXE/ZIP **0.5.2**, ngày 2026-12-02. Kiểm chứng source bên dưới được bổ sung bằng smoke bản đóng gói; xem `14-windows-release.md`.

## Hành vi

Khi chọn dịch và bật đọc phụ đề ở bước tùy chọn trước khi bắt đầu, sau mỗi nhóm dịch đã lưu, ứng dụng đưa các nhóm giọng
đủ nội dung sang worker tạo giọng, đồng thời dịch nhóm tiếp theo. Không cần bật thêm tùy chọn.
Không bật giọng hoặc chỉ nhận dạng thì giữ luồng hiện có. Cả giọng Windows và Edge đều dùng được;
Edge vẫn yêu cầu người dùng cho phép gửi văn bản và bản quyền/kết nối hợp lệ.

Dịch vẫn theo nhóm tối đa 8 câu để giữ ngữ cảnh và giảm số request; không phát từng token của model
thành âm thanh. Nhóm câu có timestamp chồng nhau chỉ tạo giọng khi đã dịch đủ toàn nhóm, kể cả khi
nhóm nằm qua ranh giới hai lượt dịch. Phân vai giọng và cắt video dùng đúng nhóm/cache của bản xuất cuối.

Bước 05 hiển thị đang dịch và tạo giọng song song, số nhóm giọng đã sẵn sàng. Phần trăm chia đều
giữa số câu đã dịch và số nhóm giọng đã xong, không phải tỷ lệ thời gian. Chỉ đạt 100% khi cả hai hoàn tất.
Nếu dịch xong trước, báo đang hoàn tất giọng còn lại. Bước 06 ghép WAV vào timeline, gắn phụ đề và xuất MP4;
không tổng hợp lại nhóm giọng hợp lệ. Thông báo có đủ VI/EN và dùng cơ chế đổi ngôn ngữ hiện có.

## Giới hạn tài nguyên và tiếp tục

- Một worker điều phối, hàng đợi tối đa hai lô, mỗi lô tối đa 8 nhóm giọng; hàng đợi đầy thì chờ có hủy.
- Giữ giới hạn hiện có: Edge tối đa 2 nhóm cùng lúc, Windows 1 nhóm. Worker kế thừa danh tính tác vụ
  và vẫn lấy slot `narration` chung, tránh nhiều video cùng gọi dịch vụ giọng không giới hạn.
- Nhả slot `translate` khi đã dịch xong, trước khi chờ các nhóm giọng còn lại; video kế tiếp có thể
  dùng Ollama trong lúc video này vẫn tạo giọng. Phần trăm của bước 05 tính cả hai phần công việc.
- Luồng phụ đưa sự kiện vào queue; thread pipeline phát lại progress, không gọi trực tiếp UI/Qt.
  Các số đếm được cập nhật khi pipeline nhận progress dịch, gửi lô mới hoặc chờ hoàn tất giọng.
- Lưu checkpoint dịch trước khi gửi nhóm sang TTS. WAV ghi vào file tạm rồi đổi tên nguyên tử;
  vẫn dùng fingerprint theo văn bản/voice/ngôn ngữ/rate/pitch/pause của cache cũ.
- Lỗi tạo giọng không bỏ các nhóm dịch tiếp theo: lưu bản dịch đầy đủ rồi báo lỗi. Chạy tiếp dùng
  `translated.json`, chỉ tạo phần giọng còn thiếu. Lỗi dịch/hủy dừng và join worker giọng;
  nhóm dịch và WAV đã commit vẫn giữ. Bản nguồn và revision hoàn thành cũ không bị ghi đè.

Cách này giảm phần thời gian đợi giữa hai công đoạn; không loại bỏ thời gian tổng hợp giọng,
retry/lỗi dịch vụ Edge hoặc chi phí xuất video. Không cam kết tỷ lệ tăng tốc: CPU/GPU, engine giọng,
độ dài câu và mức tranh chấp tài nguyên ảnh hưởng kết quả. Nhóm chồng nhau dài phải chờ đủ bản dịch.

## Kiểm chứng

- `python -m pytest code/tests`: **320 passed in 118.61s**; log `logs/translation-speech-full-tests.txt`.
- `python -m ruff check code` và `python -m ruff format --check code`: đạt, 110 file.
- 8 ca mới: dịch/giọng chạy chồng với Windows và Edge giả lập; MP4 thật có audio, không gọi lại TTS
  khi xuất; nhóm chồng nhau qua ranh giới lượt dịch và cắt đoạn; lỗi giọng giữ bản dịch và chạy tiếp
  không gọi ASR/dịch; lỗi dịch dùng checkpoint; hủy khi hàng đợi đầy; kế thừa slot tài nguyên;
  nhả model dịch trước khi giọng hoàn tất để tác vụ tiếp theo không phải chờ.
- Các test dùng provider giọng/model giả để điều khiển thời điểm, không chứng minh chất lượng dịch
  hay tốc độ model thật và không gửi nội dung khách hàng lên mạng.
- Windows SAPI thật với Microsoft Zira, 9 câu tiếng Anh tự viết: 9 lần tổng hợp, WAV PCM 18 giây
  giải mã được; ghép timeline không tạo thêm giọng. Giọng bắt đầu trước khi nhóm dịch thứ hai kết thúc.
  Tổng lượt kiểm chứng 29,73 giây, không phải benchmark dịch AI: provider dịch được điều khiển bằng Event.
  `logs/translation-speech-native.json`; WAV `build/translation-speech-4bce21d4/narration.wav`.
  Không gọi Edge online hoặc dùng nội dung khách hàng. Lượt đo đầu dùng đồng hồ Windows độ phân giải thấp
  có thể cho hai mốc gần nhau bằng nhau; đã chuyển phép đo sang `perf_counter`, không sửa pipeline vì phép đo đó.

Mã chính: `services/translation.py`, `services/translation_speech.py`, `services/pipeline.py`,
`media/audio.py`, `services/job_queue.py`. Không đổi dependency hoặc định dạng cache đang dùng.
