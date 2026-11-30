# Chạy nền nhiều video và hàng đợi — F24

Cập nhật 2026-11-30. Mã: `services/job_queue.py` (không Qt), `ui/job_manager.py`, `ui/tasks_dialog.py`,
nối vào `ui/main_window.py`, `services/pipeline.py`, `app.py`.

## Cách dùng

- Dán link → **Bắt đầu tự động**: video được thêm vào hàng đợi và chạy nền. Trong lúc chạy bấm
  **Thêm video khác** (trang tiến độ) hoặc **Video mới** (trang kết quả) để dán video tiếp theo.
- Nút **Tác vụ (n)** ở thanh tiêu đề mở danh sách: trạng thái, bước, % của từng video. **Kéo thả** để đổi
  thứ tự; **Lên đầu**, **Tạm dừng**, **Chạy tiếp**, **Xóa khỏi danh sách** (thư mục vẫn còn trong Lịch sử),
  **Chạy tiếp tất cả**, **Xóa tác vụ đã xong**. Nhấp đúp hoặc **Xem** để mở tiến độ trực tiếp.
- **Lịch sử** dùng được khi đang chạy; mở một tác vụ đang chạy sẽ hiện đúng bước và log trực tiếp.
- Sửa phụ đề và **Lưu / xuất lại** cũng đi qua hàng đợi (dùng chung chỗ giọng đọc/xuất).

## Chia tài nguyên theo bước

| Bước | Tài nguyên | Số video cùng lúc |
| --- | --- | --- |
| Tải video | Mạng | 2 |
| Nhận dạng lời nói | Whisper/CPU | 1 |
| Dịch | Ollama (1 model) | 1 |
| Giọng đọc | Edge (đã 2 luồng/video) | 1 |
| Gắn phụ đề, trộn âm thanh | FFmpeg/CPU | 1 |

Tối đa 3 video giữ luồng xử lý cùng lúc (`MAX_ACTIVE_JOBS`); video khác "Đang chờ (vị trí n)".
Khi một bước rảnh, video đứng trên trong danh sách được ưu tiên (`ResourceGate`). Video đang chờ một bước
hiện "Đang chờ tới lượt …". Giới hạn được áp ở pipeline qua ngữ cảnh luồng (`stage_slot`), không đổi chữ ký
`Pipeline.run/save_edits`; chạy pipeline ngoài hàng đợi (test, script) không bị giới hạn.

## Đóng cửa sổ và tiếp tục lần sau

- Khi còn tác vụ, đóng cửa sổ hỏi: **Thu nhỏ xuống khay** (chạy tiếp; biểu tượng khay có menu Mở/Tác vụ/Thoát,
  thông báo khi xong) — **Đóng hẳn** — **Hủy**. Không có khay hệ thống thì thu nhỏ cửa sổ.
- Đóng hẳn: dừng các tác vụ, chờ luồng kết thúc rồi mới đóng (không hủy cưỡng bức). Video chưa xong và thứ tự
  được ghi `cache/queue.json`; job mới có `job.json` trạng thái `queued` ngay khi thêm.
- Lần mở sau: các tác vụ hiện **Tạm dừng • từ lần mở trước**, nút "Tác vụ • n tạm dừng" và thông báo ở thanh
  trạng thái. Không tự chạy lại; bấm **Chạy tiếp** / **Chạy tiếp tất cả** để tiếp tục từ checkpoint
  (không tải/nhận dạng/dịch lại phần đã xong). App bị tắt đột ngột cũng khôi phục như vậy.
- Khi còn tác vụ nền: Cài đặt AI và Bản quyền tạm khóa (tác vụ cần cấu hình/bản quyền lúc bắt đầu);
  bản quyền mất hiệu lực sẽ tạm dừng mọi tác vụ.

## Kiểm chứng

- Rà soát bổ sung 2026-12-01: suite tổng 184 Python + 25 JavaScript đạt; xác minh riêng ngoài suite phát hiện
  `shutdown` bỏ qua hủy tác vụ `edit` đang chạy, và `resume` trước khi thread cũ cleanup làm trạng thái bị đổi thành failed.
  Báo cáo `logs/upgrade-review-queue.json`; cần sửa và thêm regression test trước build. Đợt rà soát chỉ đọc mã sản phẩm.
- Sửa sau rà soát: `shutdown` hủy cả edit/export; resume trước cleanup được giữ queued cho scheduler chạy sau
  khi luồng cũ kết thúc. Thêm 3 regression test với worker Qt thật, cả edit đang chờ và đang chạy; manifest/revision
  đã lưu được giữ nguyên. 16 test hàng đợi và tổng 187 test Python đạt; EXE 0.3.3 đã build/kiểm tra và cập nhật.
- `code/tests/test_job_queue.py`: 12 test — cổng tài nguyên giới hạn và cấp theo thứ tự kéo thả, hủy khi đang chờ,
  quy tắc log, lưu/đọc hàng đợi (cả file hỏng), đủ khóa VI/EN; hai job chạy song song nhưng chỉ 1 nhận dạng
  (đỉnh = 1), tải chạy song song; kéo thả trong hộp Tác vụ đổi thứ tự bắt đầu; tạm dừng → chạy tiếp không tải lại;
  thoát giữ 2 job theo thứ tự, lần mở sau khôi phục tạm dừng và chạy xong; cửa sổ chính thêm video thứ hai khi video
  đầu đang chạy, mở lại tác vụ đang chạy thấy tiến độ trực tiếp; hộp đóng: Hủy/Thu nhỏ/Đóng hẳn rồi mở lại và chạy tiếp;
  hộp Tác vụ đổi ngôn ngữ tại chỗ.
- Toàn bộ `code/tests`: 166 test đạt (chạy lặp riêng test hàng đợi + workflow UI 5 lần đều đạt); ruff check/format đạt.
- Smoke `launcher.py --smoke-test` đạt (UI 7 bước, decoder, FFmpeg, Deno). Ảnh offscreen: nút Tác vụ (2), Thêm video
  khác, danh sách màu theo trạng thái, hộp đóng 3 lựa chọn.
- Chưa đo: chạy song song với Whisper/Ollama/Edge thật trên video dài, khay hệ thống Windows thật (môi trường
  test offscreen không có khay), dung lượng đĩa khi nhiều video cùng lúc. Chưa build lại EXE.
