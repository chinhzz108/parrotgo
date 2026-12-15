# Sửa xác nhận địa chỉ một lần và câu nhiều ý

Thời điểm: 18/10/2026 20:50, giờ Việt Nam (UTC+7). Tên file: `2026-10-18-2050-sua-xac-nhan-dia-chi-nhieu-y.md`.

## Yêu cầu và mục tiêu

Hoàn thiện bản sửa xác nhận địa chỉ: nhận lời đồng ý tự nhiên có đuôi xưng hô; giữ xác nhận địa chỉ đang hỏi khi khách đồng thời cung cấp slot khác; hỗ trợ ứng viên AddressBridge. Chỉ sửa và kiểm thử repo, không triển khai production, commit hoặc push. Dữ liệu kiểm thử là tổng hợp, không lưu transcript hoặc mã booking khách thật.

## Hành vi trước và sau

- Trước: “chuẩn rồi em ơi” không được polarity nhận diện; câu đồng ý kèm điểm đón có thể mất xác nhận điểm đến vì reducer coi addressed_slots là đối tượng xác nhận. Câu nhiều ý không tạo lựa chọn ứng viên Bridge như câu đồng ý đơn.
- Sau: polarity dùng chung nhận đuôi xưng hô, dấu câu và khoảng trắng; câu hỏi/câu nhiều ý không khớp đồng ý toàn câu. Legacy gắn mệnh đề đồng ý rõ ràng đầu câu với câu hỏi đã trình bày sau extraction nguyên lượt, độc lập với slot mới. Bridge nhận lựa chọn top-1 cùng lượt có cập nhật khác; reducer chỉ chốt sau map hợp lệ và câu hỏi/revision hiện hành.
- Model_v2 giữ hợp đồng question/candidate references; reference hợp lệ không bị mất vì slot khác cập nhật. Chọn ứng viên có đủ hai reference và map hợp lệ được chốt một lần. Reference cũ, sai target hoặc thiếu bị từ chối.
- Sửa cùng địa chỉ ưu tiên hơn lời đồng ý; địa chỉ thay thế vẫn cần xác nhận. Địa chỉ thiếu thành phần/chi tiết vẫn cần làm rõ. Giữ xác nhận toàn chuyến và chỉ thông báo thành công sau commit.

## File/module đã thay đổi

- `src/services/reply_polarity.py`, `address_dialogue.py`, `fast_extract.py`, `nlu/mock.py`: dùng chung polarity, bỏ mẫu đồng ý/phủ định trùng; tạo binding địa chỉ và lựa chọn Bridge sau extraction.
- `src/services/nlu/extractor.py`, `nlu/prompt.py`: giữ một lượt provider cho nguyên câu, hướng dẫn trả cả confirm và cập nhật slot khác; gắn nguồn voice cho cả lựa chọn được tạo nội bộ.
- `src/core/state.py`, `core/nodes/session_init.py`, `extractor.py`, `state_reducer.py`: metadata theo lượt, reset trước extraction, kiểm tra revision/response/reference và kết quả map; reducer tiếp tục sở hữu status/readiness.
- `tests/test_address_confirmation_once.py`: 35 ca hồi quy tổng hợp, gồm hành trình đặt xe, Bridge bật/tắt, lựa chọn Bridge thật qua runner cho hai engine, SDK mock, sửa địa chỉ, thiếu chi tiết, guard và lỗi provider.
- `docs/CONVERSATION_BEHAVIOR.md`, `docs/ARCHITECTURE.md`: hành vi, metadata nội bộ, tương thích checkpoint và checklist phát hành.

## Quyết định kỹ thuật và lý do

`turn_address_confirmation` chỉ là metadata nội bộ theo lượt, gồm target, booking_revision và response_id, tách khỏi danh sách slot được cập nhật. Legacy chỉ tạo binding khi extraction đã nhận confirm và mệnh đề đầu khớp polarity rõ ràng; không suy diễn xác nhận từ dữ liệu địa chỉ mới. Provider live vẫn nhận nguyên câu một lần, không có parser mock dự phòng khi lỗi. Model_v2 tiếp tục dựa trên reference đã xác thực, không đi qua parser legacy.

Lựa chọn Bridge phải thuộc câu hỏi hiện hành, ứng viên còn đúng revision và map đã giải được địa chỉ đầy đủ/hợp lệ, không còn candidates treo. Guard deny/cancel và delivery/revision vẫn giữ. Không thay SessionRunner, voice controller hoặc persistence để bỏ kiểm tra an toàn.

## Kiểm thử

Python dùng `.venv/Scripts/python.exe`. `tests/conftest.py` đặt môi trường trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, tắt dotenv, SQLite/Chroma/catalog riêng dưới `.tmp/pytest-env/`; test runner dùng DB riêng dưới basetemp. Provider chỉ dùng SDK mock, không gọi live.

- RED ban đầu: `python -m pytest tests/test_address_confirmation_once.py -q --basetemp=.tmp/confirmation-red`: **5 failed, 7 passed**, tái hiện ba biến thể đồng ý, mất xác nhận khi thêm điểm đón và thiếu lựa chọn Bridge trong câu nhiều ý. Có cảnh báo cache pytest; các lần sau chuyển cache vào `.tmp/`.
- Nhóm code cuối: `python -m pytest tests/test_address_confirmation_once.py tests/test_addressbridge_booking.py tests/test_bot_conversation_fixes.py tests/test_prod03_journeys.py tests/test_model_understanding.py tests/test_voice_controller.py tests/test_voice_streaming.py tests/test_conversation_experience.py tests/test_booking_suggestions.py tests/test_nlu_recovery.py tests/test_cerebras_nlu.py tests/test_web_contract.py -q -o cache_dir=.tmp/pytest-cache-final --basetemp=.tmp/confirmation-safety-final`: **316 passed**, 32,92 giây. [Log](../../reports/address-confirmation-safety.txt).
- Lần toàn suite đầu: **1620 passed, 32 failed, 3 warnings**, 324,38 giây. Sau hoàn thiện guard/reference và bổ sung hai ca model_v2, chạy lại toàn suite trên code cuối: `python -m pytest -q -o cache_dir=.tmp/pytest-cache-full-final --basetemp=.tmp/confirmation-full-final`: **1622 passed, 32 failed, 2 warnings**, 258,24 giây. [Log cuối](../../reports/address-confirmation-full-final.txt).
- Đối chiếu nền `3e7f4bfa97e9e4ad05eba1de89f5284d1d06b6fd`: xuất snapshot HEAD vào `.tmp/confirmation-baseline`, chạy từ root repo `python -m pytest .tmp/confirmation-baseline/tests/test_live_safety_gate.py .tmp/confirmation-baseline/tests/test_vietmap_auth.py .tmp/confirmation-baseline/tests/test_wrapper_key_sources.py -q --rootdir=.tmp/confirmation-baseline -o cache_dir=E:/ParrotGo/.tmp/pytest-cache-baseline --basetemp=E:/ParrotGo/.tmp/baseline-shell`: **22 passed, 32 failed**. Các lần thử chạy từ cwd snapshot bị PermissionError khi tạo thư mục tạm nên đã chạy lại từ root repo. [Log nền](../../reports/address-confirmation-baseline.txt).
- Toàn bộ 32 tên test lỗi ở lần cuối trùng nền, không có tên lỗi mới; thuộc ba nhóm wrapper Bash trên Windows/thiếu `/bin/bash`. Không sửa hoặc skip assertion. [So sánh](../../reports/address-confirmation-baseline-comparison.json).
- `git diff --check`: đạt. Kiểm tra liên kết mới và báo cáo: trỏ đúng file; `validate_report` được chạy trực tiếp cho báo cáo chưa commit. Kiểm tra liên kết toàn hai tài liệu phát hiện `../rag.md` trong ARCHITECTURE đã hỏng ở HEAD; giữ ngoài phạm vi tác vụ.
- Chưa chạy STT/TTS/NLU live, cuộc gọi LiveKit thật hoặc deploy, theo phạm vi người dùng chọn. Chưa khẳng định lỗi đã hết ở production.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, schema SQLite, seed, cấu hình provider, engine mặc định hoặc lệnh chạy. Checkpoint JSON có thêm metadata tùy chọn nội bộ; checkpoint cũ thiếu trường đọc như không có binding, session init/extractor xóa metadata mỗi lượt. Không thêm session/cache toàn cục. Bảo toàn thay đổi và file chưa theo dõi có sẵn của người dùng.

## Hạn chế còn lại và cách hoàn tác

Legacy chỉ ràng buộc xác nhận nhiều ý khi mệnh đề đầu là đồng ý rõ ràng và NLU đã trả confirm. Câu diễn đạt khác vẫn qua NLU/ngữ cảnh hiện có; test mock không chứng minh độ chính xác model hoặc âm thanh live. 32 lỗi Bash môi trường và liên kết rag.md cũ chưa sửa.

Trước phát hành, đối chiếu SHA/digest của cả Web và worker; mở phiên mới, thử câu đồng ý có “em ơi” và câu vừa đồng ý vừa bổ sung địa chỉ khác. Mỗi địa chỉ đầy đủ hỏi xác nhận một lần, không fallback; trước xác nhận toàn chuyến chưa có booking, sau xác nhận chỉ có một booking. Thử thêm câu hỏi phát dở/ngắt lời và kiểm tra không chốt nhầm. Checklist cũng nằm trong tài liệu hành vi.

Hoàn tác riêng diff các module và tài liệu của tác vụ, bỏ trường metadata tùy chọn nếu cần; không cần migration hoặc khôi phục database. Không hoàn tác thay đổi có sẵn của người dùng, không xóa bằng chứng kiểm thử cũ.
