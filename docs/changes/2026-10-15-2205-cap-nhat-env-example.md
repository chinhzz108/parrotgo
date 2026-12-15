# Cập nhật cấu hình môi trường mẫu

Thời điểm: 15/10/2026 22:05, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Cập nhật .env.example để phản ánh cấu hình hiện tại và hỗ trợ người nhận code thiết lập môi trường local.

## Hành vi trước và sau

Model Groq trong mẫu khác mặc định code; RAG bật ngay khi sao chép mẫu. Nay model khớp Settings, RAG mặc định tắt đến khi chuẩn bị dữ liệu/cache. Thêm hướng dẫn local, production, đăng nhập và cấu hình HOST/PORT.

## File/module đã thay đổi

.env.example: cập nhật giá trị mẫu và chú thích. Báo cáo này ghi phạm vi và kiểm chứng. Không sửa src/config.py hoặc file .env thực tế.

## Quyết định kỹ thuật và lý do

Đối chiếu trực tiếp với Settings và src.web.run, không đổi cấu hình provider trong code. LLM_MODEL và GEMINI_THINKING_BUDGET để comment vì là tùy chọn; các model provider đã đặt trong mẫu có ưu tiên hơn LLM_MODEL. Giữ thông tin quota cũ chỉ để tương thích. Bổ sung điều kiện production theo validator và tài liệu dashboard.

## Kiểm thử

Dùng .venv/Scripts/python.exe, đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false và hai đường dẫn SQLite riêng trong .tmp/env-example trước import. Sau import xóa các biến Settings khỏi môi trường của tiến trình kiểm tra và nạp riêng mẫu bằng dotenv_values + Settings(_env_file=None, **values), không đọc .env thật cho đối tượng kiểm tra. Kết quả: mẫu parse đạt, không khóa trùng, bao phủ toàn bộ Settings trừ hai tùy chọn đã comment, mode mock/RAG tắt và model Groq khớp mặc định. git diff --check đạt. Không chạy suite ứng dụng vì chỉ thay cấu hình mẫu/chú thích; không gọi provider live hoặc tạo database.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay runtime đang chạy, API, schema, seed hoặc secret. Bản sao mẫu mới tắt RAG mặc định; người dùng bật RAG_ENABLED=true sau chuẩn bị theo docs/RAG_SERVICE.md. HOST/PORT chỉ được launcher src.web.run sử dụng. Tài liệu tham chiếu: docs/DEPLOYMENT_VPS.md, docs/DASHBOARD.md, docs/RAG_SERVICE.md đều hiện có.

## Hạn chế còn lại và cách hoàn tác

Chưa nghiệm thu production/Google/LiveKit/Azure thật. Cần tự điền thông tin nhà cung cấp trong .env riêng. Hoàn tác riêng diff .env.example và báo cáo của tác vụ; giữ nguyên các file untracked có sẵn. Chưa commit hoặc push các thay đổi của tác vụ này.
