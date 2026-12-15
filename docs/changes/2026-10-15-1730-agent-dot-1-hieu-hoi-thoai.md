# Agent đợt 1: hiểu địa danh và quyết định đang chờ

Thời điểm: 15/10/2026, Việt Nam UTC+7. Báo cáo theo đợt triển khai kế hoạch đã được người dùng yêu cầu.

## Yêu cầu và mục tiêu

Sửa hiểu địa danh, chọn đón/đến, lời phản bác, số hành khách và giữ quyết định chưa giải quyết trước xác nhận chuyến.

## Hành vi trước và sau

Phần dẫn đính chính được bỏ, qualifier giữ nguyên. Câu sửa truy vấn địa điểm đang thất bại tiếp tục QA. Các biến thể đó/đấy và dấu câu chọn đúng vai trò; địa danh mới chưa rõ vai trò chặn xác nhận cũ. Phản bác không phụ thuộc dấu hỏi. Bộ lọc live giữ số người thực; validator đối chiếu số người/xe với nguồn. Câu trả lời đầu theo focus điểm đón; local chưa verified được xác minh lại.

## File/module đã thay đổi

Nhóm address inputs/refinement, NLU extractor/providers, state/reducer/policy, QA, templates, runner, map resolver và validators. Thêm hồi quy trong tests/test_agent_resilience.py; cập nhật roundtrip test_voice_upgrade theo focus lời chào mới.

## Quyết định kỹ thuật và lý do

Giữ reducer, source provenance và commit guard. Không coi query QA sửa nội bộ là câu hỏi provider tự tạo. Không thay provider, alias hay mặc định song song. Assertion đầu roundtrip cũ yêu cầu hỏi lại vai trò dù đã hỏi điểm đón được đổi đúng hành vi đã chốt; các assertion outing/xác nhận còn giữ.

## Kiểm thử

Python .venv, LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, dashboard/auth tắt và SQLite riêng .tmp/agent-implementation trước import. Lệnh: python -m pytest tests/test_agent_resilience.py tests/test_bot_conversation_fixes.py tests/test_voice_upgrade.py tests/test_conversation_experience.py tests/test_nlu_recovery.py -q -p no:cacheprovider --basetemp=.tmp/agent-implementation/phase1-final. Kết quả **121 passed**, 10,21 giây. Vòng đầu 120 passed/1 lỗi kỳ vọng focus cũ; không skip. Bằng chứng tại reports/agent-implementation-20261015/phase1-final.txt. Chưa gọi provider/audio live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Thêm state nội bộ có mặc định; không thay HTTP, database vận hành, seed hoặc cấu hình provider. Báo cáo/bằng chứng có sẵn được giữ. Chưa commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Tiếp tục các đợt STT/audio/resume theo kế hoạch; không coi test offline là nghiệm thu giọng thật. Hoàn tác theo hunk nhóm hội thoại và test tương ứng; không reset repo hoặc sửa báo cáo lịch sử. Không có migration của đợt này.
