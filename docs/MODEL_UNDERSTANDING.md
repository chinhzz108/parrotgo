# Hiểu toàn lượt bằng model, phiên bản 2

## Trạng thái và ranh giới

`NLU_ENGINE=legacy|model_v2`, mặc định **legacy**, cố định khi bắt đầu phiên. Checkpoint cũ thiếu trường engine tiếp tục legacy. Có thể thử model_v2 trong process mới nhưng chưa đạt điều kiện mở production: đợt live vẫn có 15/50 ca không đạt prelude địa chỉ và chưa nghiệm thu audio một/bốn phiên. Tác vụ này không sửa `.env` vận hành hoặc triển khai VPS.

Trong model_v2, mỗi lượt khách hợp lệ qua một yêu cầu NLU logic với nguyên câu và ngữ cảnh, kể cả số ngắn, đồng ý, phủ nhận, nghe lại, nhiễu và chào hỏi. SDK retry/cooldown/deadline giữ cấu hình hiện có. Không cắt mệnh đề trước model, không dùng fast path, không đổi vai trò slot hoặc xóa phần sửa bằng regex sau model. Khi provider lỗi, giữ slot/câu hỏi và trả lỗi có thể thử lại; không tự chuyển sang parser mock.

Model chỉ đề xuất; không được ghi state, chọn endpoint công cụ, đặt tọa độ, gán nhân viên hay xác nhận commit. Reducer vẫn sở hữu state/revision/readiness; SQLite commit và guards chống lượt cũ giữ nguyên. Địa chỉ, giá và chính sách vẫn phải được xác minh qua công cụ/dữ liệu được duyệt.

## Hợp đồng nội bộ

`src/services/nlu/model.py` chứa schema `Meaning` và boundary `understand/infer/validate`.

- Bắt buộc `intents`, `intent_sources` và `extracted_slots`; source của từng intent/update phải là đoạn nguyên văn trong câu khách. Giá trị chuẩn hóa được kiểm tra kiểu và miền, không dùng regex để phân loại lại ý nghĩa.
- `question_tasks` có đoạn nguồn, kind state/capacity/fare/policy/route/place/other, target và phạm vi xe tùy câu. QA thực thi từng task, không tách lại toàn câu. Câu vừa hỏi vừa sửa giữ cả task và slot update.
- `conversation_control` có command repeat/slow/normal/explain/resume/stop và source; `session_choice` new/continue chỉ hợp lệ khi có lời mời khôi phục. `pending_changes` giữ mục địa chỉ khách muốn sửa nhưng chưa cung cấp được giá trị.
- `references` ràng buộc response_id/revision và lựa chọn được trình bày. Hidden candidate/deferred suggestion không đủ điều kiện được chọn. Một deny không có reference không tự bác địa chỉ/câu xác nhận đang chờ. Một confirm không có reference bị từ chối rõ bằng lỗi validation.
- `unsupported_vehicle`, `address_dispute`, `address_role_needed`, `outing_event`, `suggestion_resolution` đi từ kết quả model. Metadata không được chèn coordinate/provider result hoặc cấu hình nội bộ.
- Kết quả sai schema/source/reference là `invalid_response`, không ép sang địa chỉ hoặc tự sửa sang intent khác. `confidence` không quyết định quyền booking.

`input_event=user|timeout|resume_prompt` được adapter nội bộ truyền bằng đối số riêng. HTTP không nhận trường này. Khách nhập nguyên chuỗi timeout cũ vẫn là lượt ngôn ngữ và đi tới model. `preunderstood` là kết quả từ thao tác resume đã kiểm tra epoch/version; được revalidate sau khi chọn phiên để áp dụng nội dung một lần, không extraction lần hai. Khi tiếp tục checkpoint legacy, engine lưu của phiên vẫn legacy; riêng proposal đã hiểu ở lời mời khôi phục được thực thi qua boundary v2 một lần.

Voice không bỏ STT final hợp lệ bằng danh sách ACK/approval hoặc so trùng lời bot. Duplicate segment và lifecycle/ownership guard vẫn được giữ. Code điều phối tạm ngừng âm thanh; model xác định stop/repeat/confirm. Không gửi STT interim thành dữ liệu booking. AEC và chất lượng STT cần nghiệm thu riêng.

## Chạy kiểm thử

Suite cũ pin `NLU_ENGINE=legacy`, mock/mock/RAG false, DB và pytest basetemp riêng trong `.tmp/`. `tests/test_model_understanding.py` dùng proposal tổng hợp và SDK mock để kiểm tra nguyên câu, số lần inference, không rewrite, reference/delivery, thiếu fixture, lỗi provider và fencing resume.

Engine model_v2 với `LLM_MODE=mock` mặc định trả `model_fixture_missing`. Chỉ test sandbox được chủ động cài adapter fixture có cấu trúc. Adapter tra **đúng input tổng hợp đã khai báo**, không đọc assertion/output bot để suy ra đáp án; input lạ trả `fixture_request_mismatch`. Nó không được import vào runtime sản phẩm.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness run --profile regression --nlu-engine model_v2 --model-fixtures --addressbridge on --run-id model-v2-moi
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness.semantic_acceptance --run-id model-v2-50-offline-moi
```

Fixture/replay PASS chứng minh tích hợp/state thực hiện đúng proposal đã cung cấp, **không chứng minh model hiểu đúng**. Corpus/oracle và baseline legacy được giữ nguyên, gồm FAIL. Không coi lỗi prelude là đã phủ trạng thái mục tiêu. Hai ca `flow_10_cancel_pending` và `fault_06_cancel_pending` hiện không đi tới commit vì vẫn chờ quyết định hủy; giữ bằng chứng thay vì bỏ guard/assertion.

Live là opt-in và dùng mode/provider/model hiện có, DB riêng từng ca; không có booking production:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness.semantic_acceptance --live --run-id model-v2-50-live-moi
```

Bộ cố định có hủy 10, nghe lại kèm đổi xe 10, câu hỏi kèm chọn xe 10, nghe lại thông tin 10, xã giao 5, đổi giờ 5. Giới hạn 50 ca, 15 lượt/ca, 1.000 HTTP attempt và 30 phút. Chỉ chạy sau khi được cho phép dùng API. Nếu phải thử lại sau lỗi hạ tầng, giảm `--max-requests` và `--max-seconds` theo ngân sách đã dùng, không đặt lại toàn bộ hạn mức.

Replay dùng `replay --run RUN --case CASE`, giữ engine/mode fixture của run nguồn; request phải khớp thứ tự/hash. Trong sandbox v2, response_id được sinh lặp lại để nhiều lượt có thể replay; production vẫn dùng UUID ngẫu nhiên. Sai request phải ERROR, không gọi mạng bù hoặc lấy output của request khác.

## Phát hành và hoàn tác

Chưa tự bật engine mới hoặc đổi provider để làm test xanh. Gate phát hành gồm không có lỗi safety/validation chưa xử lý, review ca live FAIL, kiểm tra audio thật với một/bốn phiên và đo độ trễ trong deadline hiện có. Test mô phỏng concurrency/delivery không thay audio acceptance.

Sau khi gate đạt: đặt `NLU_ENGINE=model_v2` cho process mới và mở theo phiên mới; theo dõi `nlu_diagnostics`, nlu_error, slot/revision, lặp không tiến triển và thời gian từng chặng. Không ghi nguyên câu/địa chỉ/key vào log mới. `model_requested` là lần gọi adapter inference, không đồng nghĩa HTTP attempt; cooldown và retry được thống kê riêng qua transport. Proposal resume dùng lại ghi `model_reused=true`.

Rollback bằng `NLU_ENGINE=legacy` cho phiên mới và restart theo runbook triển khai; phiên đang chạy giữ engine đã pin. Giữ checkpoint/DB hiện tại, không chép backup cũ đè đơn mới. Không migration HTTP/SQLite và không đổi admission.
