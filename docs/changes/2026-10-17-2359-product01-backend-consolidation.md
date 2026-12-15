# PRODUCT-01 Backend Consolidation

## Yêu cầu và mục tiêu

Tích hợp có chọn lọc các cải tiến LOC-01 và INT-02 vào main `96438ad4b440b747f82a162a3bef9af75d81d4fd` trong worktree cô lập, không commit và không thực hiện hành động bên ngoài.

## Hành vi trước và sau

- Main không chứa LOC-01 và INT-02 dưới dạng ancestor.
- Candidate bổ sung hội thoại song ngữ text-level, bằng chứng địa chỉ, cost guard theo phiên và phục hồi AUTH-01 guest contact capture.
- Giữ xác minh địa chỉ: kết quả map chưa xác minh không được coi là địa chỉ chính xác; chi tiết tower/entrance vẫn được giữ như chỉ dẫn chưa xác minh.
- Guest call không thể chuyển sang bước xác nhận booking cuối nếu chưa có số liên hệ.

## File/module đã thay đổi

Các thay đổi nằm trong `product01`, gồm module config/state/NLU/voice/location, SQLite guest isolation, cost guard, frontend voice behavior, tests LOC-01/INT-02 và các báo cáo/tài liệu tương ứng. File mới đáng chú ý là `src/services/contact_capture.py`.

## Quyết định kỹ thuật và lý do

Đây là selected-patch integration, không phải một Git merge thật giữa các lịch sử. Các conflict được giải quyết theo hành vi: giữ phrase list và voice fencing của main, thêm language/location behavior của LOC-01, và giữ reservation/budget guard của INT-02. Không dùng provider live.

## Kiểm thử

- LOC-01 + INT-02 targeted: `69 passed`.
- Booking/voice/cancellation/idempotency/handoff targeted: `150 passed`.
- Node CJS: `9 passed`.
- Full Python 3.13 offline: `1200 passed, 15 failed, 22 errors`.
- Full Python 3.11/3.12: chưa chạy trong worktree này; `.venv` chưa được tạo và Python 3.12 pytest không khả dụng.
- Full-suite blockers gồm thiếu `chromadb`, wrapper trỏ tới `.venv/bin/python`, một OpenAPI fixture mismatch và các test latency/RAG/safety cần môi trường phụ thuộc đầy đủ.
- `git diff --check` đã chạy không báo lỗi trước các chỉnh sửa cuối; cần chạy lại trước bàn giao.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thêm provider call mới. Chế độ mock dùng `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`; không dùng credential. Guest storage dùng khóa phiên riêng và chỉ ghi contact phone sau khi khách cung cấp trong câu hỏi contact.

## Hạn chế còn lại và cách hoàn tác

Chưa đủ điều kiện release hoặc staging: full suite chưa xanh, Python 3.11/3.12 chưa được xác nhận, và chưa có live-audio/provider evidence. Có thể loại bỏ candidate worktree hoặc bỏ các thay đổi local trước khi commit; không hoàn tác các worktree khác.
