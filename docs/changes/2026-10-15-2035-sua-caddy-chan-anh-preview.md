# Sửa Caddy chặn ảnh preview và favicon

Thời điểm: 2026-10-15 20:35, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng báo link chia sẻ không có ảnh, cần thẻ có ảnh lớn như mẫu. Chẩn đoán và sửa đường dẫn ảnh trên website thực.

## Hành vi trước và sau

HTML live đã có metadata PNG mới nhưng Caddy trả 404 cho ảnh cùng ICO/Apple icon. Sau sửa allowlist, ba asset trả 200 công khai; PNG có Content-Type image/png, 41613 byte. Không thay bố cục thẻ do ứng dụng chia sẻ quyết định.

## File/module đã thay đổi

Hai `deploy/Caddyfile*` thêm ba đường dẫn asset chính xác; `tests/test_public_ui.py` kiểm tra asset trong metadata nằm trong allowlist; `docs/REPO_GUIDE.md` nhắc cập nhật proxy host. Trên VPS sửa đúng dòng @assets tại `/opt/parrotgo/Caddyfile`, không sửa domain khác.

## Quyết định kỹ thuật và lý do

Giữ allowlist giới hạn landing, không mở toàn bộ static/API. Cấu hình host không nằm trong image nên sửa trực tiếp và đồng bộ mẫu repo. Backup host `/opt/parrotgo/Caddyfile.before-share-20261015-133626`. Ghi tại inode hiện có để giữ bind mount; validate rồi reload, có nhánh phục hồi nếu lỗi. Dùng deploy.lock tránh đụng poller; lần đầu lock bận chưa sửa gì, sau đó tạm stop timer, áp dụng thành công và start timer lại. Không dừng ứng dụng/DB.

## Kiểm thử

Live trước sửa: HTML 200 có og:image mới; PNG/ICO/Apple PNG đều 404. Sau sửa: Caddy validate đạt, reload thành công; curl HTTPS trả PNG 200 image/png 41613 byte, hai icon 200. Poller state đọc trước sửa phase ready. Kiểm thử offline public UI được chạy riêng với mock provider/RAG tắt và DB trong `.tmp/share-branding/`; kết quả ghi khi hoàn tất phía dưới.

Lệnh `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/share-branding/pytest-proxy --junitxml=reports/share-branding-proxy-20261015.xml`: 4 đạt, 0 lỗi, 3.98 giây. Diff whitespace và validator báo cáo đạt.

Chưa nghiệm thu thẻ Zalo trực tiếp. Gợi ý gửi URL query mới để thử fetch lại; không bảo đảm cache của ứng dụng đã được xóa. Không chạy toàn suite vì thay proxy allowlist, không thay nghiệp vụ.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, DB, provider hoặc image đang chạy. Caddy trên VPS đã cập nhật trực tiếp. Repo cần lưu mẫu cấu hình mới để không tái diễn khi thiết lập lại. Giữ outputs có sẵn của người dùng.

## Hạn chế còn lại và cách hoàn tác

Ứng dụng chia sẻ có thể giữ cache; HTTP 200 không chứng minh giao diện preview đã cập nhật. Hoàn tác đúng dòng allowlist trong repo; trên host ghi nội dung backup trở lại file hiện có, validate/reload, không copy đổi inode bind mount. Không cần rollback DB.
