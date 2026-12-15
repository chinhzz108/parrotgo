# Cập nhật README theo hiện trạng ứng dụng

Thời điểm: 15/10/2026 22:11, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Cập nhật README để người nhận code có thể cài đặt, chạy local và tra cứu dịch vụ thật theo phiên bản hiện tại.

## Hành vi trước và sau

README cũ mô tả bán kính 100 km và chưa có đăng nhập. Bản mới nêu đúng bảy tỉnh/thành, ô tô bốn/bảy chỗ, đăng nhập Google hoặc tên/số điện thoại và dashboard tùy chọn. Bổ sung cài thủ công, cấu hình mock, demo dashboard, LiveKit, production và kiểm thử với SQLite riêng.

## File/module đã thay đổi

README.md và báo cáo này. Không sửa code ứng dụng hoặc thay đổi .env.example trong tác vụ này; giữ nguyên thay đổi cấu hình mẫu và các file untracked từ các tác vụ trước.

## Quyết định kỹ thuật và lý do

Dùng docs/REPO_GUIDE.md, docs/ARCHITECTURE.md, docs/DASHBOARD.md, src/config.py, pyproject.toml và setup_env.ps1 làm nguồn hiện trạng. Trỏ tới runbook production thay vì sao chép cấu hình host cụ thể. Phân biệt mock LLM/maps với giọng nói còn cần dịch vụ mạng. Giữ cách viết tiếng Việt của tài liệu; không có nguồn văn phong cá nhân phù hợp từ connector nên không suy đoán tác giả.

## Kiểm thử

Chạy Python .venv kiểm tra 19 liên kết nội bộ README: tất cả tồn tại; các khối code đóng/mở cân bằng. git diff --check đạt. Đối chiếu lệnh cài đặt/chạy với script và tài liệu hiện có, không thực thi cài dependency, khởi động dịch vụ hoặc suite test vì chỉ sửa Markdown. Không gọi provider live, không ghi SQLite và không dùng số test lịch sử để khẳng định phiên bản hiện tại đã đạt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, seed, cấu hình provider hoặc lệnh chạy. README hướng dẫn cấu hình môi trường hiện có và liên kết tới tài liệu chuyên đề. Không thêm key, .env thật hoặc transcript khách hàng vào tài liệu.

## Hạn chế còn lại và cách hoàn tác

Lệnh setup cần dependency/mạng phù hợp và chưa được chạy lại trong tác vụ tài liệu. Chưa nghiệm thu production hoặc audio thật. Hoàn tác riêng diff README.md và báo cáo này; giữ thay đổi từ tác vụ trước. Chưa commit/push thay đổi README.
