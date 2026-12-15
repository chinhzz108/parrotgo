# Sửa lỗi hiểu nhiều ý và tối ưu trải nghiệm hội thoại

Thời điểm: 13/10/2026 16:44 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Triển khai kế hoạch từ rà soát trải nghiệm: hiểu đủ lời khách, trả đủ câu hỏi, mỗi lượt bot hỏi một quyết định, hoãn gợi ý/đáp án dài, nghe lại đúng phần, nói chậm, bảo vệ xác nhận theo câu hỏi đã phát. Giữ reducer, version/turn guard, SQLite commit và admission hiện có; không thay provider/model hoặc mặc định VAD/endpoint.

## Hành vi trước và sau

Trước đây synthesizer nối QA + câu hỏi đặt xe + gợi ý; đồng ý ngắn phải hỏi rõ vì bot hỏi hai việc. QA trả kết quả đầu tiên, yêu cầu địa chỉ có “được không” bị bỏ khỏi extraction, “Nói lại giúp tôi” có thể thành địa chỉ, câu dài có destination/time lẫn nội dung khác. Adapter cũ bỏ tên POI nếu không có trường name; lỗi nền Hồ Gươm được tái hiện ở baseline.

Sau sửa, NLU giữ nguyên lượt live, parser mock phân tích các mệnh đề có ranh giới rõ; kết quả có danh sách câu hỏi và điều khiển hội thoại. QA trả từng câu hỏi. Response planner trả đáp án và tối đa một quyết định; proposal khác slot hoãn riêng, proposal chưa được hỏi không nhận “vâng”. Đáp án dài hơn ba câu/80 đơn vị được chia đoạn và hoãn câu hỏi; một tín hiệu tiếp tục riêng không tăng fallback.

Nghe lại không sửa địa chỉ; có thể chọn phần địa chỉ/giá/sức chứa/tuyến/chính sách. Nói chậm dùng 0.85 theo phiên, nói bình thường 1.0; SDK Azure có ProsodyConfig, web dùng prosody và cache theo tốc độ. LiveKit/Web Speech phát đoạn và kiểm tra câu hỏi đã nghe; web kiểm tra response_id, lời bot bị hủy hoặc loa tắt không coi là đã nghe. Commit lỗi thay cả response_plan/câu hỏi thử lại bằng mã mới, không phát lời thành công cũ. Hồ Gươm giữ tên provider trả, xác nhận tên rồi hỏi phường thiếu, không tự điền thành phần hành chính.

## File/module đã thay đổi

- NLU: `src/services/utterance.py`, package `nlu` (extractor/mock/rules/prompt), validators và node extractor; hợp đồng toàn lượt/câu hỏi/control, kiểm tra source, phủ định và sửa lựa chọn.
- Hội thoại: state, session init, reducer, policy, QA node/service, `response_planner.py`, synthesizer, booking suggestions, templates; tách công việc đang chờ khỏi câu hỏi được trình bày.
- Địa chỉ: address dialogue và driver address; giữ tên POI thiếu name, thêm bước confirm_place rồi need_ward.
- Adapter/commit: runner, persistence, voice controller, web schemas/routes sessions/routes TTS và static app.js; tốc độ/đoạn phát/delivery guard/ticket/cache/retry.
- Test: thêm `test_conversation_experience.py`; cập nhật test suggestions, NLU recovery, voice controller/streaming, admission và web contract. Guard checkpoint cũ vẫn có test riêng; không bỏ/skip assertion để che lỗi.
- Tài liệu: [hành vi hội thoại](../CONVERSATION_BEHAVIOR.md), kiến trúc, repo guide, booking advice và voice interruption. Bằng chứng tại `reports/conversation-implementation-20261013/`; các script probe/so sánh/mô phỏng trình duyệt nằm trong `.tmp/conversation-implementation/` và `.tmp/conversation-audit/`.

## Quyết định kỹ thuật và lý do

Giữ nguyên một request extraction toàn lượt ở nhánh live, không gọi LLM cho mỗi mệnh đề; rules chỉ xử lý trường hợp chắc chắn. Các service trả đề xuất, reducer quyết định slots/revision/readiness. `presented_question` gắn action/revision/response_id khác với `last_bot_action`; `pending_suggestion` khác `deferred_suggestion`. Xác nhận không có câu hỏi hợp lệ bị loại, kể cả khi khách đồng thời sửa slot khác.

QA có danh sách answers riêng, scope xe độc lập và cache trong lượt; một tool lỗi vẫn giữ các đáp án khác. TTS chia theo câu hoàn chỉnh, không cắt bỏ nội dung; không dùng độ dài chữ làm giây audio. PCM tĩnh tốc độ thường được bỏ qua ở 0.85; cache web có tốc độ trong key. Không speculative generation, không đổi SDK/provider, không ghi booking trước commit, không thêm session/cache toàn cục.

Working tree có nhiều refactor/thay đổi sẵn; tác vụ bổ sung lên các module đang có, không reset hoặc thay facade bằng bản cũ. Probe cũ có đường dẫn cố định đã bị chạy nhầm vào bằng chứng phân tích trước; đã phục hồi đầu vào/đáp án/slot của chín lượt từ output tool gốc. Metadata QA/action gốc không còn bản sao để phục hồi; không dựng metadata giả. Xem [chi tiết phục hồi](../../reports/conversation-implementation-20261013/evidence-restoration.md). Bằng chứng mới nằm riêng, bản ghi nhầm được giữ để đối chiếu.

## Kiểm thử

Mọi lệnh Python dùng `.\.venv\Scripts\python.exe`; trước import đặt `PYTHONUTF8=1`, `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH`/`ADMISSION_DB_PATH` riêng dưới `.tmp/conversation-implementation/`. Pytest dùng `-p no:cacheprovider` và basetemp riêng mỗi lượt. Test RAG dùng Chroma riêng/cache embedding, không gọi provider live.

- Baseline `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/conversation-implementation/baseline`: 238 đạt, một lỗi Hồ Gươm; [log](../../reports/conversation-implementation-20261013/baseline.txt).
- Các vòng core/adapter có lỗi trung gian được giữ trong core-1 đến core-4 và full-1; đã sửa thay vì skip. Vòng target-5: 49 đạt; voice-6: 64 đạt; control-7: 35 đạt.
- Toàn suite sau core/adapter: 273 đạt ở full-2; thêm control phối hợp: 275 đạt ở final; thêm kiểm tra commit retry: 276 đạt ở final-commit.
- Sau kiểm tra cuối về phủ định xe, lệnh `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/conversation-implementation/final-review`: **278 đạt, 0 lỗi**, 55,91 giây; [kết quả cuối](../../reports/conversation-implementation-20261013/final-review.txt). Lỗi Hồ Gươm của baseline đã đạt, không skip/xóa assertion.
- `node --check src/web/static/js/app.js`: đạt. `node .tmp/conversation-implementation/web_speech_check.cjs`: ba kịch bản mô phỏng đạt (phát từng đoạn, hủy, loa tắt); không đo audio live.
- Probe tổng hợp: bảy kịch bản/chín lượt, [kết quả mới](../../reports/conversation-implementation-20261013/probes.json). [So sánh văn bản](../../reports/conversation-implementation-20261013/comparison.json) chỉ ghi câu hỏi/số đơn vị chữ; các chỉ số audio live để null.

Chưa gọi LLM/Vietmap/STT/TTS live, chưa thu audio tại loa, chưa nghiệm thu tải live 1/4 phiên hoặc giọng vùng miền/AEC. Chưa có bộ audio gán nhãn và bản ghi baseline đối chiếu trên cùng thiết bị/mạng trong tác vụ này. Không tuyên bố đạt giảm median audio 20% hoặc p95 tăng không quá 10% bằng test offline. Hai warning deprecation của dependency xuất hiện ở toàn suite, không phải assertion lỗi.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi endpoint, SQLite schema, dữ liệu seed, admission, provider/model hoặc lệnh chạy. Facade/import cũ giữ nguyên. State nội bộ có các trường bổ sung với mặc định và đường tương thích checkpoint cũ.

HTTP turns thêm response_plan/speech_rate/resume_after_answer/question_response_id; TurnRequest thêm heard_response_id/question_delivered tùy chọn. TTSRequest thêm speech_rate mặc định 1.0, giới hạn 0.5–2.0. Client văn bản cũ không gửi delivery vẫn hoạt động. OpenAPI test xác minh đúng các bổ sung được phép và toàn bộ hợp đồng cũ còn nguyên. Tốc độ phiên không ghi schema SQLite; tên/địa chỉ không vào cache PCM tĩnh hoặc URL ticket. Bằng chứng dùng dữ liệu tổng hợp, không chứa key/transcript khách thật.

## Hạn chế còn lại và cách hoàn tác

Nghiệm thu live còn mở; ma trận và tiêu chí tại tài liệu hành vi. Parser mock dựa quy tắc, không chứng minh provider live hiểu mọi biến thể; một câu dài không có ranh giới rõ vẫn giữ nguyên khi phát. Cắt phần đáp án đã nghe chỉ áp dụng khi synchronized transcript khớp prefix; nếu không khớp thì giữ cả đoạn để tránh mất ý. Web Speech vẫn nghe/nói luân phiên. Handoff/điều phối tài xế vẫn có giới hạn MVP hiện có.

Hoàn tác theo hunk của tác vụ: nhóm core/state/NLU/QA/planner/địa chỉ/test và nhóm runner/persistence/voice/web/test/tài liệu. Các nhóm cần cùng phiên bản trường state; không reset working tree hoặc xóa thay đổi/bằng chứng cũ. Không có migration cần đảo. Không commit/push/deploy trong tác vụ này.
