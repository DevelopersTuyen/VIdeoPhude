# Link chia sẻ RedNote đầy đủ — 0.4.4

Đã build/kiểm tra/cập nhật EXE chính và alias 0.4.4, giữ cấu hình/dữ liệu; 246 Python + 25 JavaScript đạt.

Dán nguyên link `https://www.rednote.com/discovery/item/<ID>?…` vào ứng dụng, chọn chế độ và bấm Bắt đầu tự động.
Giữ nguyên phần đuôi được nền tảng cấp, nhất là `xsec_token`, `xsec_source` và tham số chia sẻ.
App không tự tạo token; link hết hạn hoặc bài yêu cầu xác minh riêng có thể cần link chia sẻ mới.

`providers/downloader.py` chuẩn hóa đúng hostname `rednote.com`, `www.rednote.com`, `ww.rednote.com`
cho `/discovery/item/<24 ký tự hex>` hoặc `/explore/<ID>` sang `https://www.xiaohongshu.com`.
Chấp nhận cổng mặc định HTTP/HTTPS; không đổi hostname giả mạo, URL có userinfo, cổng khác hoặc trang đăng nhập.
Query/fragment giữ nguyên, không `parse_qs/urlencode`, không bỏ tham số, không giải mã rồi mã hóa lại dấu `+/%/=`.
Link gốc được giữ trong VideoInfo/UI/job; cả probe và download đều dùng URL chuẩn hóa.
Không đọc cookie trình duyệt; file cookie Douyin không được nạp cho RedNote.

Với XiaoHongShu và chất lượng giới hạn: ưu tiên điều kiện chiều cao hiện có, sau đó chiều rộng
(video dọc 720×1280 có cạnh ngắn 720), rồi luồng có kích thước đã biết, cuối cùng mới bản gốc không rõ kích thước.
`best` và các website khác giữ cách chọn cũ. Không chuyển mã để tạo chất lượng không có trên nguồn.
File `.part` cũ có thể thuộc bản gốc khác bản nén nên chế độ giới hạn của RedNote khởi động lại file tải dở;
không nối byte của hai biểu diễn. Download đã hoàn tất/checkpoint video của pipeline vẫn được giữ.

Kiểm chứng 2026-12-01: link user có ID `6b065cbc000000002a024fb4` và query đầy đủ tải được không đăng nhập,
giữ nguyên query. Bản gốc 649.217.986 byte, 1440×2560, 283,469002 giây; bản 720 có 231.724.783 byte,
720×1280, 283,469206 giây. PyAV đọc được frame hình và tiếng từ cả hai; không nghiệm thu mọi frame/model/phụ đề.
Artifact `cache/rednote-share-e78380e8/source.mp4` (gốc), `cache/rednote-share-4fc50f24/source.mp4` (720).
Report đã bỏ query thật: `logs/rednote-share-live-20261201.json`, `logs/rednote-share-cdn-20261201.json`.
Token thật/metadata đầy đủ chỉ để trong `.private`, không commit hoặc đóng gói; media/cache/log/build QA được ignore.

Test dùng token giả: giữ query/fragment byte-for-byte, query lặp/encoded/base64 padding,
hostname/cổng hợp lệ/giả mạo, URL gốc/route probe/download và network/cancel; selector yt-dlp thật xác minh
720/480 portrait, best, website khác. Server HTTP local hỗ trợ Range xác minh partial từ bản cũ không bị nối
vào bản mới, file nhận được bằng toàn bộ media fixture. Không suy ra hỗ trợ mọi bài/link hết hạn/album ảnh.
