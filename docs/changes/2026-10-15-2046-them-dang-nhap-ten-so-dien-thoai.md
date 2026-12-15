# Thêm đăng nhập tên, số điện thoại và bỏ giới hạn hồ sơ

Thời điểm: 15/10/2026 20:46, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Thêm cách đăng nhập tại giao diện gọi điện bằng tên và số điện thoại bên cạnh Google, bỏ giới hạn 100 tài khoản trong ứng dụng.

## Hành vi trước và sau

Trước đây khách production cần Google, bổ sung số điện thoại và bị chặn nhận hồ sơ mới sau 100 hồ sơ hoàn tất. Nay khách có thể nhập tên/số và đăng nhập ngay, không mật khẩu/OTP; Google vẫn hoạt động. Không còn đếm hay chặn tổng hồ sơ. Giới hạn admission cuộc gọi đồng thời giữ nguyên.

## File/module đã thay đổi

- `src/services/customer_auth.py`: tạo identity liên hệ và phiên trong cùng giao dịch, dùng chung kiểm tra số, bỏ kiểm tra quota.
- `src/web/routes/customer_auth.py`: thêm POST `/api/customer-auth/contact`, kiểm tra Origin/header, ghi DB qua threadpool và cấp cookie phiên.
- `src/web/static/index.html`, `css/ui-refresh.css`, `js/customer_account.js`, `js/app.js`: ô tên/số, thao tác đăng nhập, thông báo phiên chung và phiên bản cache asset.
- `src/config.py`, `.env.example`: giữ biến quota cũ để tương thích, mặc định 0, không áp dụng giới hạn.
- `tests/test_production_features.py`, `tests/test_customer_account.cjs`: kiểm tra quota vượt 100, đăng nhập liên hệ, validation, cookie và quyền sở hữu.
- `docs/ARCHITECTURE.md`, `docs/DASHBOARD.md`, `docs/DEPLOYMENT_VPS.md`: cập nhật luồng đăng nhập và giới hạn.

## Quyết định kỹ thuật và lý do

Số tự khai chưa chứng minh quyền sở hữu nên không tra cứu/gộp tài khoản bằng tên hay số. Mỗi lần đăng nhập liên hệ cấp UUID riêng, lưu `contact:<uuid>` vào cột tương thích `google_sub`; không cần migration schema. Phiên giữ 12 giờ với cookie HttpOnly, host-only, SameSite và Secure theo HTTPS; thao tác tiếp theo dùng CSRF hiện có. Không dùng số trùng để mở lịch sử Google hoặc khách khác. Khách đã có cookie tiếp tục dùng cùng identity đến đăng xuất/hết hạn.

## Kiểm thử

Đặt biến trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH=.tmp/contact-login/bookings.sqlite3`, `ADMISSION_DB_PATH=.tmp/contact-login/admission.sqlite3`. Dùng Python `.venv`, không gọi provider live.

- `.\.venv\Scripts\python.exe -m pytest tests/test_production_features.py tests/test_public_ui.py tests/test_web_contract.py -q -p no:cacheprovider --basetemp=.tmp/contact-login/targeted2 --junitxml=reports/contact-login-targeted.xml`: **27 đạt, 0 lỗi**; [JUnit](../../reports/contact-login-targeted.xml).
- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/contact-login/full --junitxml=reports/contact-login-full.xml`: **584 đạt, 0 lỗi, 2 cảnh báo deprecation dependency**, 138,53 giây; [JUnit](../../reports/contact-login-full.xml).
- `node tests/test_customer_account.cjs`: **10 nhóm đạt**, bổ sung kiểm tra submit tên/số và mở nút đặt xe.
- `node --check src/web/static/js/customer_account.js` và `node --check src/web/static/js/app.js`: đạt. `git diff --check`: đạt.

Lần chạy nhóm đầu có 10 đạt/17 lỗi setup vì thư mục cha basetemp chưa tồn tại. Đã tạo `.tmp/contact-login` và chạy lại thành công, không sửa hay bỏ assertion để né lỗi.

Chưa kiểm thử trực quan trên browser/mobile, Google thật, âm thanh LiveKit hoặc VPS: tác vụ được xác minh offline trong repo, chưa triển khai.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không sửa schema, seed, provider, reducer hay lệnh chạy. API mới bổ sung, API cũ giữ nguyên. `CUSTOMER_ACCOUNT_LIMIT=100` trong môi trường cũ vẫn đọc được nhưng không còn chặn hồ sơ. Dashboard operator vẫn dùng Google và allowlist cũ. Không thay trạng thái Google Cloud Console. Không commit/push/deploy; bảo toàn thư mục outputs chưa được theo dõi có sẵn.

## Hạn chế còn lại và cách hoàn tác

Đăng nhập liên hệ không xác minh OTP. Đăng xuất/hết cookie rồi nhập lại cùng số tạo identity mới, không khôi phục lịch sử trước. Cần nghiệm thu giao diện mobile và cuộc gọi thật sau phát hành. Hoàn tác các hunk của tác vụ, giữ dữ liệu account hiện có; không xóa bảng hoặc dữ liệu khách. Khi quay lại code giới hạn cũ, hồ sơ đã hoàn tất vẫn đăng nhập được nhưng hồ sơ mới có thể bị chặn nếu vượt quota.
