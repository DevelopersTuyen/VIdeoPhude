# Đăng tự động lên Fanpage và YouTube Shorts

> Luồng API/OAuth này đã được thay bằng OpenClaw trong nguồn local ngày 2026-12-06.
> Dùng [54 — Đăng bài bằng OpenClaw](54-openclaw-publishing.md) cho triển khai hiện tại.
> Nội dung dưới đây giữ làm tham chiếu lịch sử; UI và spec mới không dùng mẫu Apps Script này.

Nguồn local, 2026-12-06. Chưa build product; ZIP 0.5.11 đã phát hành chưa có chức năng này.
Chạy được khi chưa điền cấu hình: giao diện/lịch hoạt động, nút kết nối báo cần cấu hình;
không giả trạng thái đã đăng nhập hay tự gửi video. Chưa dùng tài khoản thật để đăng bài.

## Khách sử dụng

Trong cửa sổ đăng tự động, bấm **Hướng dẫn sử dụng** ở góc trên phải để đọc ngay trong ứng dụng.
Hộp thoại có ba tab **Khách sử dụng**, **Chủ sản phẩm · Fanpage**, **Chủ sản phẩm · YouTube**;
nội dung Việt/Anh xem được khi offline, không phụ thuộc file wiki bên ngoài. Dưới các ô developer có
**Hướng dẫn lấy cấu hình** mở thẳng phần chủ sản phẩm. Tab Fanpage có **Sao chép mã Apps Script**,
lấy mẫu Code.gs đi kèm để dán vào một dự án riêng, không sao chép cấu hình/secret thật.
Liên kết tài liệu/developer chỉ mở khi người dùng bấm và có Internet. Các hướng dẫn không tự tạo
app developer, không tự triển khai và không tự cấp quyền thay chủ tài khoản.

Trong cửa sổ **Nền tảng**, nút **Mở nền tảng** ngay cạnh ô chọn mở trang chủ/trang quản lý
của nền tảng trong trình duyệt mặc định, kể cả khi chưa có video. Nút **Mở trang đăng** phía dưới
dùng khi đã có video để sao chép/lưu caption và mở thư mục video cùng trang đăng thủ công.
Cả hai nút bị khóa khi không có mạng.
Trong tab **Kết nối tài khoản**, hai nút **Mở YouTube / Mở Facebook** cũng mở trang thông thường mà
không cần cấu hình developer. Đây không phải cấp quyền đăng tự động. Nếu chưa có cấu hình, nút
**Kết nối** báo rõ tại chỗ và mở vùng cấu hình; không mở một phiên OAuth chưa hợp lệ.
Sau khi sửa mã local cần thoát hẳn và chạy lại ứng dụng để nạp các nút/thông báo mới.

1. Mở **Nền tảng → Đăng tự động · Fanpage / YouTube → Kết nối tài khoản**.
2. Bấm **Kết nối YouTube** hoặc **Kết nối Fanpage**. Trình duyệt mặc định mở trang cấp quyền chính thức.
   Với YouTube, chọn đúng kênh hoặc Brand Account. Với Facebook, cấp quyền tạo nội dung cho các Page muốn dùng.
   Không cần copy token hay cung cấp mật khẩu cho Video.O.T.
3. Trong **Soạn & lên lịch**, chọn video đã xuất (được điền từ tác vụ hiện tại) hoặc **Chọn video** từ máy.
   Đánh dấu một/nhiều nơi đăng. Nhập tiêu đề/mô tả/hashtag; chọn nội dung dành cho trẻ em hay không.
   Các khai báo trẻ em, AI và hiển thị áp dụng cho YouTube; Fanpage đăng công khai.
4. Muốn hẹn giờ, bật lịch và chọn ngày/giờ theo máy. Không bật lịch nghĩa là đăng ngay sau khi xác nhận.
   Đánh dấu đồng ý gửi video/nội dung và bấm **Xác nhận & đưa vào lịch đăng**.
5. Tab **Lịch & kết quả đăng** có tiến độ tải lên, xử lý phía nền tảng, lỗi và link bài.
   Có thể đóng hộp thoại để tiếp tục công việc khác. Ứng dụng chính phải còn mở và có mạng.

Đây là lịch chạy trên máy khách; không phải lịch máy chủ. Khi thoát hẳn, lịch dừng.
Mở lại trước giờ hẹn: tiếp tục chờ đúng giờ. Mở lại sau giờ hẹn: tạm dừng, cần bấm **Tiếp tục**.
Nếu ứng dụng vẫn mở nhưng mất mạng qua giờ hẹn, lịch đã đồng ý sẽ chạy khi mạng/bản quyền online hợp lệ trở lại.
Không tự bật đăng cho mọi tác vụ video hoặc gửi lại các kết quả lịch sử.

**Đang tải lên** tối đa 94%, **nền tảng xử lý** 95%, chỉ 100% sau xác nhận xử lý xong.
Quyền riêng tư được chọn vẫn được giữ: YouTube riêng tư không có nghĩa là video công khai.

## Cấu hình YouTube của chủ sản phẩm

Bạn đã có ứng dụng developer; phần này là danh sách cấu hình cần đối chiếu.

- Bật YouTube Data API v3 trong Google Cloud project.
- Dùng OAuth client loại **Desktop app**; lấy Client ID và desktop client secret từ JSON của client đó.
- Cấu hình màn hình cấp quyền, thông tin sản phẩm, chính sách riêng tư và tài khoản thử nghiệm khi app còn Testing.
  Để cung cấp cho nhiều khách cần hoàn tất các bước xác minh/quyền mà Google yêu cầu cho dự án.
- Ứng dụng yêu cầu `youtube.upload` để tải lên và `youtube.readonly` để đọc kênh/kết quả xử lý.
  Chỉ có API key là chưa đủ. Không dùng service account thay cho chủ kênh.
- Điền hai trường YouTube trong **Kết nối tài khoản → Cấu hình ứng dụng developer** rồi Lưu.

Luồng sử dụng system browser, PKCE SHA-256, state ngẫu nhiên và callback IPv4 loopback cổng ngẫu nhiên.
Listener chỉ sống trong lúc đăng nhập, chỉ nhận đúng host/path/state; đóng khi xong/hủy/quá 4 phút.
Refresh token lưu bằng Windows DPAPI. Client secret của Google Desktop là cấu hình public client theo mô hình
OAuth ứng dụng cài đặt; không sử dụng một client secret web/confidential trong bộ cài.

YouTube tải theo phiên resumable, từng phần 4 MiB; hỏi offset phía Google trước khi tiếp tục.
Mã hiện kiểm tra video vuông/dọc tối đa 180 giây trước khi nhận lịch Shorts. Không chỉ thêm `#Shorts`
để coi một video ngang/dài là Shorts. Phân loại và xử lý cuối cùng do YouTube quyết định.

Tham khảo: [Google Desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app),
[resumable upload](https://developers.google.com/youtube/data/guides/using_resumable_upload_protocol),
[điều kiện Shorts](https://support.google.com/youtube/answer/15424877?hl=en).

## Cấu hình Fanpage — Apps Script riêng

Không dán mã này vào Apps Script quản lý license đang chạy. Tạo **một dự án Apps Script riêng**
và copy [Code.gs](../social-auth/Code.gs). Đây là dịch vụ đổi mã OAuth, không lưu cơ sở dữ liệu khách
và không truyền video qua Apps Script. Video được máy khách gửi trực tiếp tới Meta.

1. Trong Script Properties, điền `FACEBOOK_APP_ID` và `FACEBOOK_APP_SECRET` từ ứng dụng Meta của bạn.
   **App Secret chỉ đặt ở đây**; không dán vào cấu hình desktop, Git hay cuộc trò chuyện.
2. Chạy `setupSocialBroker` một lần để tạo `BROKER_STATE_SECRET` và phiên bản Graph mặc định.
   Hàm không in/trả bí mật. Không đổi state secret trong lúc khách đang đăng nhập.
3. Triển khai Web App: thực thi bằng tài khoản chủ script, cho phép truy cập **Anyone**.
   Xác thực quản trị Apps Script nếu Google yêu cầu. Sao chép URL deployment kết thúc `/exec`.
4. Thêm Script Property `PUBLIC_URL` bằng chính URL `/exec` đó.
   `GRAPH_VERSION` mặc định `v27.0`; có thể cập nhật sau khi đối chiếu API và kiểm chứng bản sửa.
5. Trong Facebook Login của app Meta, thêm đúng URL trên vào **Valid OAuth Redirect URIs**.
   Cấu hình các quyền `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`.
   Chế độ Development chỉ dùng các tài khoản/role thử nghiệm được app cho phép. Để bán cho khách,
   hoàn tất App Review/Advanced Access, thông tin ứng dụng/doanh nghiệp và yêu cầu Meta hiển thị cho app.
6. Điền URL `/exec` vào trường Apps Script ở desktop. Khách bấm Kết nối và cấp quyền bằng Facebook.
7. Mỗi khi sửa `Code.gs`, cập nhật **deployment hiện có → New version**, giữ URL cũ.

Desktop không nhận App Secret hay state signing secret. Một yêu cầu đăng nhập có ID ngẫu nhiên và
challenge SHA-256; callback có chữ ký/expiry, chỉ được đổi mã một lần. Máy khách giữ verifier để nhận
kết quả; ACK xóa cache sau khi đã lưu DPAPI. Kết quả tự hết hạn sau 5 phút. Có giới hạn lượt bắt đầu;
Apps Script vẫn có quota, cần theo dõi khi tăng số khách, không cam kết sức tải chưa đo.

Meta cấp user token dài hạn để tạo phiên tải file, Page token để đăng lên Page đã chọn.
Cả hai chỉ dùng trong tài khoản được cấp quyền, lưu DPAPI. Phiên Facebook hết hạn/bị thu hồi cần kết nối lại.
Hỗ trợ tối đa 25 nơi đăng trên máy; phiên cấp quyền Meta lấy tối đa 25 Page có quyền tạo nội dung.

Lượt này dùng **Video API của Page**, gồm tạo file handle → tải file → publish lên Page,
không có nút đăng tài khoản cá nhân, nhóm, Instagram hay TikTok tự động. Không ép mọi video thành Reel.
Tham khảo: [Meta Video Publishing](https://developers.facebook.com/documentation/video-api/guides/publishing),
[token dài hạn](https://developers.facebook.com/documentation/facebook-login/guides/access-tokens/get-long-lived).

## Đưa cấu hình vào bộ cài thương mại

Khi chưa có giá trị thật, giữ trống [config.example.json](../social-auth/config.example.json).
Không thay bằng key thử hoặc giả vờ kết nối thành công.

Lưu bản điền thật thành `.private/social/social-app.json` với đúng ba trường:
`youtube_client_id`, `youtube_client_secret` (chỉ client Desktop), `facebook_broker`.
Không thêm Meta App Secret, signing secret, token hay tài khoản khách vào file này.

Khi build bằng lock hiện có, đặt biến môi trường `VOT_SOCIAL_CONFIG` tới đường dẫn tuyệt đối của file.
PyInstaller kiểm tra schema rồi đóng file công khai vào `video_ai_studio/assets/social-app.json`.
Máy khách chỉ bấm Kết nối. Không cần dựng thêm framework, web frontend hay dịch vụ upload trung gian.
Nếu đang chạy local, có thể nhập cấu hình trực tiếp trong tab developer; nó lưu ở `config/social-app.json`.
Cấu hình local ưu tiên hơn bản đi kèm bộ cài. Sửa cấu hình không tự đổi tài khoản đã cấp quyền;
khi đổi dự án OAuth cần kết nối lại tài khoản với dự án mới.

## Mất mạng, đóng app và tránh trùng bài

- Lịch được ghi nguyên tử vào `cache/social/state.json`, xếp mới nhất trước.
  Video riêng tại `cache/social/media/<id>.mp4`; SHA-256/kích thước được kiểm tra trước khi gửi.
  Xuất sửa video gốc không thay nội dung của lịch đã đồng ý. Bản hiện tại chưa có nút dọn cache lịch.
- Token/tài khoản ở `.private/social.bin`, session URL/file handle ở `.private/social-sessions.bin`, đều DPAPI.
  Không có token/session trong JSON lịch, log lỗi hay URL mở bài. Không chuyển các file này sang máy khác.
- Chặn lịch trùng video theo SHA-256 và cùng tài khoản, kể cả lịch đã hoàn thành.
  Chọn lịch cũ để tiếp tục thay vì tạo lại. Hủy lịch chưa gửi hoặc xác nhận chưa có bài cho phép tạo mới.
- Gửi lệnh đăng đã được ghi checkpoint **trước** request cuối. Mất phản hồi lúc đó chuyển **Cần kiểm tra kết quả**,
  không tự POST publish lần nữa. YouTube có thể hỏi lại phiên để lấy ID; Fanpage mất ID cần mở Page kiểm tra.
  Nếu đã kiểm tra không có bài, nút **Đã kiểm tra: chưa có bài** có xác nhận riêng để hủy bản không rõ kết quả.
- Đã có remote ID: tiếp tục chỉ kiểm tra xử lý, không tải lại. Bị nền tảng từ chối/xóa không tự đăng lại.
- Ngắt tài khoản xóa thông tin trên máy, tạm dừng lịch chưa chạy. Không xóa bài đã đăng hay âm thầm thu hồi
  toàn bộ quyền của các Page khác. Muốn thu hồi hoàn toàn, dùng trang cài đặt tài khoản Google/Facebook.
- Một lần chỉ tải một tác vụ; UI, xử lý video khác và Telegram dùng cơ chế riêng. Mất mạng/bản quyền online
  không hợp lệ bị chặn cả UI và backend. Tác vụ chạy dở cần bấm Tiếp tục/kiểm tra khi có mạng trở lại.

## Kiểm chứng

API dùng `httpx.MockTransport`: kiểm tra packet OAuth/PKCE, refresh token, resumable offset,
file handle Meta, lost receipt, checkpoint trước publish, chống trùng, bảo vệ endpoint và không rò token.
Listener loopback/Windows DPAPI, Qt và video tạo tại chỗ bằng PyAV được chạy thật.
Apps Script chạy qua Node VM với dịch vụ Google/Meta giả lập để kiểm tra chữ ký, expiry, replay và ACK.

Chưa có cấu hình developer thật từ chủ sản phẩm nên chưa xác minh đăng thật, xét duyệt app, quyền kênh/Page,
link công khai hay giới hạn tải thực tế. Những việc này phải chạy lại sau khi cấu hình và trên tài khoản thử
được chủ tài khoản cho phép. Không dùng tài khoản/Token khách để tự kiểm tra.
