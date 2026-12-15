# Cài hook AI-log gửi Phoenix

Thời điểm: 16/10/2026 19:00 (Việt Nam, UTC+7). Tên file: `2026-10-16-1900-cai-hook-ai-log-phoenix.md`.

## Yêu cầu và mục tiêu

Cấu hình AI-log API key an toàn và cài hook để tự động gửi hàng đợi AI-log lên collector Phoenix-compatible khi push Git.

## Hành vi trước và sau

Trước thay đổi, repo chưa có hook AI-log, script submit hoặc biến cấu hình Phoenix. Sau thay đổi, hook `pre-push` gọi submitter theo kiểu best-effort; thiếu endpoint/key hoặc lỗi HTTP không chặn push và không xóa queue cục bộ.

## File/module đã thay đổi

- `.env.example`: thêm các biến endpoint, API key và kích thước batch.
- `scripts/submit_ai_log.py`: gửi JSON events bằng Bearer token, archive queue sau 2xx.
- `scripts/setup_ai_log_hook.sh`, `.githooks/pre-push`: cài và chạy hook theo repo-local `core.hooksPath`.
- `.gitignore`: loại queue và archive cục bộ khỏi Git.

## Quyết định kỹ thuật và lý do

Không ghi key thật vào file theo dõi Git. Submitter ưu tiên `AI_LOG_SERVER`/`AI_LOG_API_KEY`, sau đó dùng `PHOENIX_ENDPOINT`/`PHOENIX_API_KEY`; URL không được đoán vì repo hiện không có endpoint Phoenix. Hook không làm hỏng thao tác push khi collector chưa cấu hình hoặc tạm thời lỗi.

## Kiểm thử

- `bash scripts/setup_ai_log_hook.sh`: đạt; `core.hooksPath` là `.githooks`.
- `python -m py_compile scripts/submit_ai_log.py`: đạt.
- Chạy submitter với queue rỗng: đạt, không gọi mạng.
- `git diff --check`: đạt.
- Chưa kiểm tra HTTP 2xx/401 thực tế vì chưa có endpoint Phoenix trong `.env`; chưa chạy toàn bộ pytest vì thay đổi chỉ ở tooling hook/cấu hình.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API ứng dụng, schema SQLite, provider runtime hoặc lệnh chạy hiện có. Key thật chỉ được đọc từ môi trường/`.env` bị ignore. Queue `.ai-log/session.jsonl` và archive không được commit.

## Hạn chế còn lại và cách hoàn tác

Push thật lên Phoenix cần điền endpoint collector và key hợp lệ vào `.env`; không thể xác nhận delivery hiện tại khi thiếu endpoint. Hoàn tác bằng cách bỏ `core.hooksPath` hoặc đặt lại hook path, rồi xóa các script/cấu hình của tác vụ nếu cần; không xóa queue/archive đang chờ gửi.
