# Lưu tiến độ và tiếp tục sau khi đóng ứng dụng

Source 2026-12-03 sau 0.5.4: ASR checkpoint v2 cho phép đổi CPU/GPU/compute rồi tiếp tục,
đọc được checkpoint v1 cùng nguồn/model/ngôn ngữ. Đổi model hoặc ngôn ngữ nguồn vẫn nhận dạng lại.
Đã kiểm chứng CPU int8→auto thật; chuyển CUDA dùng mô phỏng, đã build product 0.5.5. Xem `37-asr-waiting.md`.

Source sau 0.5.1 đã tạo cache giọng ngay từ bước dịch; WAV hoàn tất được dùng khi tiếp tục/xuất,
không cần đợi xong toàn bộ bản dịch mới bắt đầu. Đã có trong EXE/ZIP 0.5.2; xem `32-translation-speech.md`.

Cập nhật 2026-12-02. Đã có trong EXE/ZIP **0.5.0**, suite phát hành 304 test Python + 25 API đạt.
Các ca kiểm chứng checkpoint và Whisper bên dưới giữ mốc source 2026-12-01; xem bản build ở `14-windows-release.md`.

## Cách sử dụng

Mở ứng dụng → **Tác vụ** → chọn video đang **Tạm dừng • từ lần mở trước** → **Chạy tiếp**.
Nút **Xem** mở bước đang dở cùng phần trăm, thời gian đã chạy và **Tiếp tục từ bước đã lưu**.
Không tự chạy khi mở lại. Cả quá trình ban đầu lẫn chỉnh sửa/xuất lại đều được giữ.
Lịch sử của video đang xuất lại mở tiến độ lần xuất dở, thay vì hiển thị bản hoàn thành cũ.

## Điểm lưu theo bước

| Bước | Kết quả được giữ | Khi tiếp tục |
| --- | --- | --- |
| 01–02: nguồn và cấu hình | Nguồn/cấu hình trong manifest ngay khi thêm tác vụ | Không phải nhập lại |
| 03: tải video | File nguồn tải hoàn tất; partial do bộ tải quản lý | Dùng lại nguồn hoàn tất. Tải nối partial phụ thuộc website/bộ tải |
| 04: nhận dạng | `transcript-progress.json` được ghi nguyên tử sau mỗi câu Whisper trả về; transcript hoàn chỉnh vẫn lưu riêng | Giữ câu đã lưu, giải mã âm thanh rồi chạy model trên phần sau mốc kết thúc cuối |
| 05: dịch | `translation-progress.json`, nhóm tối đa 8 câu theo cơ chế hiện có | Dịch nhóm còn thiếu; nhóm đang yêu cầu mà chưa lưu có thể chạy lại |
| 06: giọng đọc | Cache WAV theo nhóm, văn bản, giọng, tốc độ…; bản narration hoàn chỉnh trong workspace | Dùng nhóm giọng đã có, tạo nhóm thiếu; WAV ghép hoàn tất được dùng lại |
| 06: gắn phụ đề/xuất | Video dài hơn 120 giây xuất thành các đoạn khoảng 60 giây video, mỗi đoạn có biên nhận kích thước/SHA-256 | Giữ đoạn đã xong, làm lại đoạn chưa hoàn tất/hỏng, nối video không encode lại hình |
| 06: video ngắn | Giữ từng pha cắt khung, narration, hình có phụ đề và MP4 hoàn chỉnh | Pha hoàn tất dùng lại; pha đang encode chưa có MP4 hoàn chỉnh phải làm lại |
| 07: hoàn thành | Revision và manifest chỉ cập nhật khi artifact đã có | Không sửa đè nguồn hoặc revision cũ |

Nhạc nền được đổi sang PCM local, lấy đúng mốc theo từng đoạn và lặp theo toàn timeline,
không khởi động lại bài nhạc ở mỗi đoạn. Giọng đọc được ghép trên timeline chung trước khi cắt
cho từng đoạn xuất. Dải nền phụ đề giữ cùng chiều cao ở mọi đoạn, kể cả đoạn không có câu.
Track phụ đề mềm được gắn một lần sau khi nối; bản gắn cứng/đè chữ render từng đoạn.

## Phần trăm và thời gian

`cache/queue.json` giữ loại tác vụ, bước, trạng thái, phần trăm và đồng hồ từng bước.
Các cập nhật progress được ghi gom sau khoảng 1 giây trên Qt main thread; Đóng hẳn/tạm dừng
ghi ngay trạng thái hiện tại. Ghi JSON qua file tạm rồi đổi tên. Thời gian ứng dụng đóng và chờ
tài nguyên không tính là thời gian xử lý. ETA tính lại từ tiến độ mới sau khi tiếp tục.

Sau khi mở lại, phần trăm hiển thị giữ mốc đã lưu. Điểm lưu kết quả thực có thể ở trước
phần trăm hiển thị nếu đang encode một đoạn: xử lý lại đoạn đó, rồi phần trăm tăng tiếp.
Không thể nối trực tiếp bộ nhớ encoder/luồng model bị mất khi tắt tiến trình. Khoảng 60 giây
ở trên là độ dài video mỗi đoạn, không phải cam kết thời gian tính toán tối đa một phút.

Queue cũ chỉ chứa đường dẫn vẫn đọc được. Nếu bản cũ chưa ghi phần trăm/ASR từng câu thì
không thể phục hồi số liệu hoặc kết quả trung gian chưa từng lưu; vẫn dùng transcript/dịch/giọng đã có.
Nhận dạng tiếp vẫn cần nạp model; kết quả nhận dạng tại ranh giới có thể khác một lần chạy liền mạch.

## Dữ liệu và an toàn kết quả

`pending-edit.json` giữ nội dung sửa và cấu hình lần xuất đang chờ. Khôi phục kiểm tra revision gốc,
tránh áp ý định cũ lên bản đã thay đổi. Nếu manifest đã commit ngay trước khi tín hiệu hoàn tất bị ngắt,
Chạy tiếp nhận ra kết quả đã có. Manifest hoàn thành là nguồn xác nhận chính khi mở lại.

`<job>/.export-work/<hash>/` giữ các pha/đoạn hoàn thành đến khi commit manifest thành công.
Fingerprint gồm file nguồn, cấu hình, câu phụ đề, nhạc và phiên bản thuật toán; thay thông số render
sẽ dùng workspace khác. Artifact thiếu/hỏng không được coi là đã xong. Workspace của lần thành công
được dọn; các workspace của cấu hình đã bỏ có thể còn chiếm đĩa. Không xóa bản nguồn/revision.
Vẫn kiểm tra bản quyền và chính sách mạng; dữ liệu cache không thay thế quyền sử dụng.

## Kiểm chứng

- `test_resume_checkpoints.py`: giữ %/đồng hồ, ASR từng câu, ý định sửa, lỗi pha mix, tái sử dụng
  hình/giọng, kích thước/timing burn/overlay/soft, nhạc liên tục/lặp/hết bài, fingerprint/SHA-256.
- Tiến trình QA riêng bị terminate sau khi đoạn đầu đã commit: mở lại giữ %, không gọi ASR/TTS đã xong,
  FFmpeg chỉ render hai đoạn còn thiếu; MP4 6 giây giải mã được. Test giảm đoạn xuống 2 giây để chạy nhanh.
  Chỉ terminate tiến trình do chính test tạo, không đụng ứng dụng hoặc dữ liệu người dùng.
- Whisper **base CPU/int8 thật**, offline, mẫu tiếng Anh tự tạo 32 giây: hủy sau câu đầu, model mới
  tiếp tục và giữ nguyên câu đã lưu. Report `logs/native-asr-resume.json`.
- UI VI/EN khôi phục xuất lại 73%, sidebar/progress/Tác vụ cùng mốc, nút Chạy tiếp khả dụng;
  screenshot/report `logs/resume-ui.json`.
- Regression toàn bộ và ruff: xem [13-validation.md](13-validation.md).
- Chưa đo video khách 30 phút, hiệu năng/độ tự nhiên dịch và giọng thật trên toàn clip dài,
  mọi codec/VFR hoặc mất điện đúng thời điểm filesystem commit. Không suy ra các điều này từ test mẫu.
