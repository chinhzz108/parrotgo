# Triển khai lớp hiểu hội thoại bằng model có phiên bản

Thời điểm: 16/10/2026 11:35, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Triển khai kế hoạch để model là lớp hiểu ngôn ngữ duy nhất cho mọi lượt khách hợp lệ; Python kiểm tra proposal và thực thi nghiệp vụ. Loại ảnh hưởng của các nhánh phân loại trước/sau model trong engine mới, giữ ngữ nghĩa câu nhiều ý, thực hiện 1.000 ca tích hợp và 50 ca live có hạn mức. Không mở rộng tính tổng cước, thay bản đồ/provider hoặc tự bật production khi gate chưa đạt.

## Hành vi trước và sau

Trước: Python có thể trả kết quả trước model, cắt phần nghe lại, hiểu đổi xe thành địa chỉ, coi cả câu hỏi kèm chọn xe là hỏi đáp. Parser mock thiếu nhận diện hủy làm 100 prelude không đạt; tổng baseline có 139 FAIL. Có cả heuristic sau model thay role/xóa update và voice bỏ lời đồng ý/echo theo văn bản.

Sau: thêm `NLU_ENGINE=legacy|model_v2`, pin theo phiên, mặc định **legacy** trong giai đoạn nghiệm thu. Engine v2 gửi nguyên câu tới model, không qua fast path/focused-address/suggestion/outing/vehicle rules trước model, không linguistic rewrite sau provider. Model trả intent, source, updates, câu hỏi có loại/phạm vi, điều khiển, mục sửa còn chờ, lựa chọn resume và reference. Sai schema/source/reference trả lỗi rõ, không đoán bằng parser mock. Voice đưa STT final hợp lệ qua model, giữ duplicate/lifecycle guards và tách input_event nội bộ khỏi câu khách.

Giữ reducer quyết định slots/revision/readiness, giữ xác nhận/delivery và commit guard. Không dùng confidence cấp quyền đặt xe. Nghe lại kèm đổi xe đọc lại giá trị đã cập nhật; QA thực thi task riêng thay vì tách lại câu. Đặt mới/tiếp tục kèm nội dung hiểu một lần, fencing epoch/version và revalidate proposal trước áp dụng. Deny chưa ràng buộc reference không tự bác địa chỉ hiện tại. Ứng viên phải được ghi nhận là đã trình bày, không chỉ tồn tại trong danh sách ẩn.

## File/module đã thay đổi

- `src/services/nlu/model.py`: schema và boundary `infer/understand/validate`, prompt v2, source grounding, reference và metadata validation; lỗi fixture/provider không fallback. Extractor/provider hiện có rẽ nhánh theo engine, giữ facade/transport/cooldown cũ. Provider v2 có output cap 1.200 token để chứa proposal nhiều ý; legacy giữ 500, không đổi model/key/timeout/retry.
- `src/core/state.py`, nodes init/extractor/reducer/QA: pin engine, trường turn nội bộ, pending edits từ model, reference và diagnostics. `src/cli/runner.py`: pin ở phiên, sự kiện nội bộ, resume proposal và guard kết quả muộn.
- Voice controller, QA dispatcher, response planner, outing: bỏ quyết định ngôn ngữ legacy trong nhánh v2; thực thi task/control/reference có cấu trúc. Engine của checkpoint legacy vẫn giữ; proposal từ lời mời resume v2 được thực thi một lần qua `turn_nlu_engine`, không chuyển engine lâu dài giữa phiên.
- `src/testing/robustness/model_fixtures.py`: proposal được khai báo riêng cho đúng các input tổng hợp, không đọc assertion/output bot để sinh đáp án; input khác phải mismatch. `semantic_acceptance.py`: bộ 50 ca cố định với opt-in live và ngân sách. Models/engine/CLI thêm lựa chọn engine/fixture và giữ lựa chọn khi replay.
- `tests/test_model_understanding.py`: 34 test mới về routing, nguyên câu, SDK, source/schema, câu nhiều ý, reference, mock thiếu fixture, sự kiện giả, pending edits, resume một lần/kết quả muộn, guard phủ nhận, lựa chọn ẩn và xóa slot.
- `.env.example`, [hướng dẫn mới](../MODEL_UNDERSTANDING.md), kiến trúc/bản đồ repo/hành vi hội thoại; [bàn giao](../../outputs/model-understanding-20261016/index.md), báo cáo này và các bằng chứng mới.

## Quyết định kỹ thuật và lý do

Giữ legacy cho phiên cũ và rollback; không chỉ tắt LLM_FAST_PATH_ENABLED vì nhánh phân loại khác nằm ngoài cờ này. Mock v2 là seam cung cấp proposal, không phát triển parser Python song song. Có SDK mock kiểm chứng lời gọi provider thật và bộ fixture tích hợp; cả hai không được coi là đánh giá chất lượng model.

Giữ HTTP và schema SQLite, thêm trường trong checkpoint JSON. Sự kiện timeout/resume_prompt chỉ do adapter tạo bằng đối số riêng. Chuỗi giống timeout do khách nhập vẫn đi qua model. Reuse resume không lấy dữ liệu từ HTTP; kết quả phải đúng epoch/version, được revalidate trên state sau chọn và không extraction lần hai.

Không tự chuyển pickup thành destination sau inference, không xóa passengers chỉ vì regex thấy dấu hỏi, không tự biến câu không hiểu thành địa chỉ. Dữ liệu từ model vẫn không được cung cấp tọa độ, kết quả provider hoặc metadata nội bộ. Các thay đổi này không chứng minh model không thể hiểu sai; cần oracle và đánh giá live.

Response_id trong sandbox v2 được sinh lặp lại để prompt nhiều lượt có thể replay chính xác; UUID production vẫn ngẫu nhiên. Sai request phải ERROR, không gọi mạng hoặc gán output của request khác. Corpus, oracle và baseline legacy không được sửa để làm xanh.

## Kiểm thử

Offline dùng `.venv/Scripts/python.exe -X utf8`, set trước import `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `ADDRESSBRIDGE_MODE=off`, `NLU_ENGINE=legacy`, `PERSISTENT_DB_PATH` và `ADMISSION_DB_PATH` dưới `.tmp/model-understanding/`; profile robustness tự pin engine/Bridge và DB/cache từng ca. Pytest dùng `-p no:cacheprovider`, basetemp riêng, JUnit lưu dưới reports.

| Kiểm tra thực hiện | Kết quả |
|---|---|
| Nền của workspace trong lần đối soát trước triển khai | 657 PASS; không lấy số lịch sử thay cho suite mới |
| Full đầu `pytest -q ... --basetemp=.tmp/model-understanding/full --junitxml=reports/model-understanding-full.xml` | 682 PASS, 2 warning |
| Full trung gian `...final-full...` | 690 PASS, 2 warning |
| Full bàn giao `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/model-understanding/delivery-full --junitxml=reports/model-understanding-delivery-full.xml` | **691 PASS, 0 FAIL**, 2 deprecation warning dependency, 76,16 giây |
| Nhóm mới sau kiểm tra reference/resume | 33 PASS; sau đó thêm test xóa xe, nằm trong full 691 |
| `python -m src.testing.robustness run --profile regression --nlu-engine model_v2 --model-fixtures --addressbridge on --run-id model-v2-integration-1000-final --output reports/robustness` | **998 PASS, 1 FAIL, 1 BLOCKED**, cả 1.000 prelude đạt, 0 request mạng |
| `python -m src.testing.robustness.semantic_acceptance --run-id model-v2-semantic-offline-v1` | **50 PASS**, proposal fixture, 0 request mạng |
| `semantic_acceptance --live --run-id model-v2-live-six-causes-v1` | 3 BLOCKED/47 NOT_RUN; sandbox chặn kết nối, 5 HTTP attempt đều ConnectError; không tính là model đã hiểu |
| Live lại với quyền mạng được duyệt, `--run-id model-v2-live-six-causes-v2 --max-requests 995 --max-seconds 1600` | **35 PASS/15 FAIL/50**, 152 attempt = 107 Cerebras + 45 Vietmap, không có NLU error/safety failure trong mẫu |
| Replay `correction_09_pickup_confirmed` và `correction_10_fresh` bằng CLI, trên source cuối sau phần reference | Mỗi ca PASS, **0 request mạng**; có replay nhiều lượt |

Hai ca tích hợp còn lại là `flow_10_cancel_pending` và `fault_06_cancel_pending`: kịch bản cố đi tới lưu chuyến/lỗi commit khi vẫn chờ quyết định hủy; guard giữ cancel_pending nên không book và fault persistence chưa được thực thi. Đây là hai vấn đề được thấy sau khi prelude đã đạt, giữ FAIL/BLOCKED và assertion. Không diễn giải 998 PASS fixture là model giải quyết được 998 câu.

Live có 35 ca đạt đủ prelude; 15 ca còn lại không đạt ngữ cảnh địa chỉ/chọn ứng viên nên không được tính là đã phủ trạng thái đích. Trace cho thấy NLU giữ nguyên địa chỉ nguồn tổng hợp nhưng resolver trả về phường thay cho địa điểm cụ thể, ví dụ nhóm điểm đến của fixture. Không sửa bản đồ hoặc bỏ xác nhận để cho qua. Trong 50 ca này, hủy 7/10 đạt, nghe lại kèm đổi xe 7/10, hỏi kèm đổi xe 7/10, nghe lại 7/10, xã giao 3/5, đổi giờ 4/5; các FAIL đều có prelude/candidate failure, không phải 15 nguyên nhân NLU độc lập.

Tổng cả đợt network bị chặn và đợt chạy lại: **157 HTTP attempt**, 50 ID ca tổng hợp riêng biệt; ba ca đầu được thử lại do hạ tầng. Run live dùng tối đa bốn lượt/ca, tổng thời gian thực thi các ca khoảng 87,31 giây cho đợt có kết nối; không hết ngân sách 30 phút/1.000 attempt. Backend/core có 107 mẫu, p50 557,29 ms, p95 1.685,91 ms; đây **không phải** latency từ khách nói tới nghe audio và không phải so sánh A/B đủ điều kiện phát hành.

Các lỗi test trung gian được giữ: một test mới đảo thứ tự đối số fixture VoiceController, một test mới kỳ vọng sai cụm chữ của thông báo lỗi hiện có; đã sửa setup/kỳ vọng chữ trong test mới và giữ mọi assertion nghiệp vụ. Không xóa/skip test hoặc sửa corpus/oracle cũ. Nhiều vòng full chỉ chạy lại khi thêm guard/case mới.

Bằng chứng: [JUnit bàn giao](../../reports/model-understanding-delivery-full.xml), [1.000 ca cuối](../../reports/robustness/model-v2-integration-1000-final/index.html), [50 live](../../reports/robustness/model-v2-live-six-causes-v2/index.html), [lỗi live](../../reports/robustness/model-v2-live-six-causes-v2/failures.md), [replay nhiều lượt](../../reports/robustness/20261016-113800-066e9f14/index.html), [replay câu nhiều ý](../../reports/robustness/20261016-113800-8c25a9f4/index.html).

[Tổng hợp máy đọc](../../reports/model-understanding-delivery-summary.json) đối chiếu riêng 139 ID từng lỗi: với proposal fixture, 137 PASS/1 FAIL/1 BLOCKED. Đây là số tích hợp, không được chuyển thành tỷ lệ model hiểu đúng hoặc lỗi cuộc gọi thực tế đã hết.

Chưa chạy audio thực tế một/bốn phiên: không có phiên thu/phát âm thanh trong harness; test voice/concurrency của suite là mô phỏng, không thay nghiệm thu STT/TTS/AEC. Không triển khai VPS hoặc bật engine sau các gate chưa đạt. Không chạy lại 100.000 stress vì không dùng stress mock để kết luận chất lượng model và còn lỗi live cần xử lý trước.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Giữ import facade, lệnh chạy, HTTP, schema SQLite, seed, provider/model, timeout/retry/cooldown, admission và commit guards. Chỉ output token cap v2 tăng để chứa schema nhiều ý; số request inference logic một lượt không tăng thành vòng agent. Thêm NLU_ENGINE mặc định legacy; LLM_FAST_PATH_ENABLED chỉ còn ý nghĩa trong legacy.

Không sửa `.env` vận hành, không gửi transcript khách, không chép key vào log/cassette/tài liệu. Inputs live/fixture là dữ liệu tổng hợp; DB từng ca tách biệt, không điều tài xế hoặc tạo booking production. Xác minh SHA-256 cả bảy CSV nguồn giữ nguyên. Bảo toàn thay đổi/untracked có trước, không commit/push hoặc sửa branch protection.

## Hạn chế còn lại và cách hoàn tác

Chưa đủ điều kiện mở engine mới mặc định: còn 15 prelude/candidate failure và audio một/bốn phiên chưa nghiệm thu. Không tuyên bố 139 lỗi lịch sử đã hết từ fixture hoặc 50 ca live. Cần xử lý/review ngữ cảnh địa chỉ, kiểm tra các phủ định/tham chiếu và tổ hợp ngoài 50 ca, rồi đo audio/độ trễ trước khi mở theo phiên mới.

Rollback cấu hình bằng `NLU_ENGINE=legacy` cho process/phiên mới; phiên đã pin giữ engine. Không reset engine giữa cuộc gọi hoặc chép SQLite backup cũ đè dữ liệu mới. Hoàn tác code chỉ các hunk/file của tác vụ này; bản sao trước sửa tại `.tmp/model-understanding/before/` giúp đối chiếu các file đã có thay đổi người dùng. Không revert toàn workspace và không xóa bằng chứng cũ. Giữ checkpoint/DB hiện tại, không cần migration hoàn tác.
