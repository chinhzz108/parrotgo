# Tối ưu thoại, phục hồi địa danh và phạm vi đặt xe

Thời điểm: 15/10/2026 14:04 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Triển khai kế hoạch đã chốt: toàn bộ Hà Nội, Bắc Ninh, Phú Thọ, Ninh Bình, Hưng Yên, Hải Phòng và Quảng Ninh, không còn bán kính 100 km; chỉ đặt ô tô bốn/bảy chỗ. Giảm ngắt nhầm bằng STT final, phục hồi tên theo alias có kiểm soát, giữ logic chọn/xác nhận địa chỉ, cải thiện câu ngắn/mô tả và lời thoại, tư vấn vui chơi, executor bản đồ và singleflight. Chuẩn bị nghiệm thu live, chưa gọi provider tính phí trước khi người dùng chốt ngân sách; không tích hợp lọc giọng chuyên dụng ở đợt này.

## Hành vi trước và sau

- Phạm vi trước là các tỉnh miền Bắc kết hợp khoảng cách Nhà Quốc hội. Hiện kiểm tra đúng bảy tỉnh sau chuẩn hóa tên cũ và tọa độ hợp lệ, bỏ giới hạn khoảng cách. Lời thông báo ngắn là Hà Nội, Hải Phòng và các tỉnh thành giáp ranh; QA liệt kê đủ khi khách hỏi, trả có/không cho tỉnh cụ thể. API/CLI/landing được đồng bộ.
- Trước cho phép xe máy. Hiện từ chối yêu cầu phương tiện không hỗ trợ, không tự chuyển thành ô tô, giữ địa chỉ rõ khách nói kèm. Tư vấn chặn câu hỏi loại xe không hỗ trợ trước FAQ lịch sử. Validator/readiness chặn phiên xe máy cũ; dữ liệu lịch sử vẫn đọc được và option dashboard bị vô hiệu hóa cho chọn mới.
- Nhận các địa danh ngắn đã biết theo focus; chưa có vai trò thì giữ tên để hỏi đón/đến. Câu có xe/giờ/số khách không bị quy tắc địa danh ngắn nuốt mất dữ liệu. Bỏ lời đệm/rác đã biết ở biên, giữ raw nguồn và mô tả. Mô tả/bác kết quả dùng dữ liệu khách, thay thành phần mâu thuẫn; “đổi sang” tại focus thay cả địa điểm.
- Voice partial không ngắt hẳn nội dung thường; lệnh dừng rõ vẫn phản ứng ngay, duck/pause giữ ngưỡng cũ. Chỉ ghép đầu vào đang chuẩn bị với dấu hiệu bổ sung/sửa tiếp. Nếu chen ngang không rõ, giữ checkpoint/fallback và có thể chạy lại đầu vào chưa commit. Có counter duck/pause/restore/interrupt/recovery/cancel_work và thời gian xử lý final→interrupt phía server. Giữ token/version, delivery guard và commit SQLite.
- Alias có provenance, tìm gốc và tối đa hai tên chuẩn qua cùng executor; giữ nguyên thứ tự trong mỗi truy vấn. Gốc khớp đúng được ưu tiên, cùng POI gộp nguồn, khác POI hỏi lại, gốc lỗi không biến thành miss. Chỉ đầu vào voice dùng alias, giữ số và qualifier; hỗ trợ prefix tòa nhà/TTTM. Cờ mặc định tắt chờ audio live.
- Tư vấn vui chơi hỏi hoạt động/khu vực, mỗi lượt một quyết định; 21 POI có nguồn kiểm chứng trên web, ba nơi mỗi tỉnh. Chỉ lựa chọn rõ sau câu hỏi đã trình bày mới tạo đề xuất điểm đến để tra/xác nhận; phủ định/câu hỏi về một tên không tự chọn. Chưa bật mặc định.
- Executor map ba worker dùng chung process, không pool con; kết quả từng slot giữ riêng, lỗi một truy vấn không mất các kết quả khác. HTTP Vietmap còn có semaphore ba request, singleflight trả bản sao độc lập, cache không lưu lỗi/rỗng. Tra song song chưa bật mặc định vì chờ nghiệm thu độ trễ live. Giảm “Dạ” lặp khi nối đoạn và làm lời thoại lỗi dễ hiểu hơn.

## File/module đã thay đổi

- Core: state, validators, session_init/extractor/map_service/reducer/policy/synthesizer; nguồn đầu vào, trạng thái tư vấn/vai trò, policy xe, orchestration và provenance. Runner/voice controller truyền nguồn text/voice, bảo vệ đầu vào chưa commit và điều khiển ngắt.
- Service mới: `address_inputs.py`, `vehicle_policy.py`, `stt_aliases.py`, `outing.py`, `map_execution.py`. Cập nhật service_area, address_dialogue, fast_extract, utterance, NLU prompt/extractor, QA/vehicle advice, templates, Vietmap/client và khóa RLock catalog SQLite.
- Catalog bất biến: `src/services/catalogs/*.v1.json`, khai báo package-data trong pyproject. Đặt dưới package để volume `/app/data` không che mất; không hydrate chúng vào DB runtime.
- Cấu hình mẫu, service_area response của Web/LiveKit, CLI, landing, dashboard và acceptance catalog v3.1 được đồng bộ chính sách mới.
- Test mới `test_voice_upgrade.py`, cập nhật voice/candidate/latency/NLU recovery theo thay đổi yêu cầu. Giữ kiểm tra provider cũ, kiểm tra ngoài vùng, race, commit và admission.
- [Hướng dẫn triển khai và nghiệm thu](../VOICE_UPGRADE.md), cập nhật repo guide/architecture/booking advice/conversation/voice docs; [ma trận 24 ca](../../data/testing/live-acceptance.v1.json), scripts benchmark scheduling và tính chi phí. Bằng chứng nằm trong [thư mục riêng](../../reports/voice-upgrade-20261015/).

## Quyết định kỹ thuật và lý do

Reducer tiếp tục quyết định booking slots/revision/readiness; các service chỉ trả đề xuất. Không đổi API/schema DB, không ghi thành công trước commit, không speculative generation hoặc chuyển provider live sang mock. Nhánh tìm gốc/alias không so sánh điểm giữa hai request, không chọn theo tốc độ trả về. Trường hợp gốc lỗi giữ lỗi rõ ràng thay vì âm thầm dùng tên sửa.

Chỉ bỏ tiếng đệm/rác có quy tắc rõ; không coi mọi chữ ngoài catalog là vô nghĩa. Bộ nhận tên cục bộ có danh sách nhỏ, các câu khác vẫn qua NLU hiện có. Không có speaker identification, diarization hay tách lời hai người; transcript final không chứng minh đúng người nói.

Giữ TTL 300 giây/256 mục; singleflight độc lập với cache, owner luôn hoàn tất Future/giải phóng registry khi thành công hoặc lỗi. Hủy waiter không hủy owner. GeoCache có RLock cho đọc/ghi, mặc định connection cho phép nhiều thread; connection do caller tiêm cần tự hỗ trợ truy cập đa thread nếu bật executor. Không thêm cache/session vào server.py.

MAP_PARALLEL_ENABLED, STT_ALIAS_ENABLED, OUTING_ENABLED mặc định false chờ live. MAP_SINGLEFLIGHT_ENABLED, VOICE_FINAL_INTERRUPTION_ENABLED và NATURAL_SPEECH_ENABLED mặc định true. NATURAL_SPEECH_ENABLED chỉ tắt bước làm gọn đoạn nối, không khôi phục toàn bộ template cũ.

## Kiểm thử

Tất cả Python dùng `.\.venv\Scripts\python.exe`; đặt PYTHONUTF8=1, LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH và ADMISSION_DB_PATH riêng dưới `.tmp/voice-upgrade/` trước import. Pytest dùng `-q -p no:cacheprovider --basetemp=.tmp/voice-upgrade/<tên-vòng>`. Test RAG dùng fixture/cache có sẵn; không gọi STT/TTS/LLM/Vietmap live.

- Baseline toàn suite: **379 đạt, 1 lỗi**, 132,49 giây; [baseline.txt](../../reports/voice-upgrade-20261015/baseline.txt). Lỗi filler dựa vào sleep 45 ms trước khi audio được schedule. Đã thay bằng gate provider/event chờ có thời hạn, giữ nguyên assertion filler chỉ một lần và đáp án chờ filler; không skip test.
- Target1: 156 đạt/3 lỗi do hành vi partial, xe máy và radius cũ. Các assertion đã thay theo yêu cầu mới, thêm kiểm tra partial không ngắt, final vẫn ngắt, xe máy bị từ chối và tỉnh ngoài vùng vẫn bị chặn.
- New1: 52 đạt/1 lỗi alias làm mất dấu phẩy ở qualifier; đã sửa giữ suffix nguyên văn. Full1: 430 đạt/3 lỗi; cập nhật assertion xe máy/lời lỗi tự nhiên, chỉnh ca mơ hồ dùng hai tên thực sự khác nhau; gốc “Cảng Nam” khớp tên thật phải được ưu tiên theo chính sách. Không thay logic chỉ để làm xanh ca có kỳ vọng sai.
- Full2: **434 đạt**, 94,96 giây; target2: **122 đạt**, 16,04 giây. Final1: **443 đạt**, 102,71 giây. Các vòng trung gian được giữ trong cùng thư mục bằng chứng.
- Toàn suite sau bổ sung role/outing/coverage/concurrency và package catalog: `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/voice-upgrade/final2`: **444 đạt, 0 lỗi**, 51,93 giây; [final2.txt](../../reports/voice-upgrade-20261015/final2.txt). Có hai warning deprecation từ google-genai/Chroma.
- Sau chỉnh alias prefix: **61 đạt**, [alias-final.txt](../../reports/voice-upgrade-20261015/alias-final.txt). Sau bổ sung guard phủ định/câu hỏi với POI vui chơi: `python -m pytest tests/test_voice_upgrade.py tests/test_voice_controller.py tests/test_conversation_experience.py -q -p no:cacheprovider --basetemp=.tmp/voice-upgrade/closing`: **125 đạt, 0 lỗi**, 9,26 giây; [closing.txt](../../reports/voice-upgrade-20261015/closing.txt).
- Sau guard câu hỏi phạm vi kèm địa chỉ và mọi thay đổi code cuối cùng: `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/voice-upgrade/final3`: **446 đạt, 0 lỗi**, 52,62 giây; [final3.txt](../../reports/voice-upgrade-20261015/final3.txt). Hai warning deprecation dependency giữ nguyên.
- `node --test tests/test_dashboard_refresh.cjs tests/test_dashboard_events.cjs tests/test_dashboard_customer.cjs tests/test_dashboard_actions.cjs tests/test_customer_account.cjs`: **5 test file đạt, 0 lỗi**; [frontend.txt](../../reports/voice-upgrade-20261015/frontend.txt). `node --check src/web/static/js/app.js` và `git diff --check`: đạt. Kiểm tra JSON catalog schema_version=1 và validate_report: đạt; kiểm tra liên kết nội bộ trong các tài liệu thay đổi: không có liên kết hỏng. Chưa build Docker hoặc wheel trong tác vụ này.
- `python scripts/benchmark_map_parallel.py --output reports/voice-upgrade-20261015/map-scheduling.json`: 30 ms I/O mô phỏng/request, giới hạn ba request. Một phiên median tuần tự 91,25 ms, song song 30,82 ms; bốn phiên 92,16→76,99 ms, p95 186,42→122,95 ms. [JSON số đo](../../reports/voice-upgrade-20261015/map-scheduling.json). Đây là scheduling mô phỏng, không phải kết quả Vietmap hoặc độ trễ tới tai khách.
- `python scripts/estimate_voice_acceptance.py --output reports/voice-upgrade-20261015/live-cost-envelope.json`: chuẩn bị 480 lượt kể cả tải nền, tối đa 2 giờ STT, 576.000 ký tự TTS, 1.680.000/240.000 token input/output, 2.880 request map trước dự phòng 25%. Giá tài khoản/region và trần ngân sách chưa chốt, nên tiền ước tính và metrics live để null. Không tạo audio tính phí hoặc chạy live để thay cho dữ liệu thiếu.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

HTTP/OpenAPI giữ nguyên; nội dung service_area đổi đúng yêu cầu. Không migration, không sửa seed/booking/customer database, không đổi provider/model hoặc lệnh chạy. Các import facade cũ được giữ. State nội bộ thêm trường có mặc định cho checkpoint cũ; nguồn voice nhận từ LiveKit hoặc Web Speech có delivery metadata, client cũ thiếu metadata xử lý như text.

SQLite vẫn chấp nhận giá trị xe máy để đọc lịch sử, nhưng policy/readiness không cho chốt chuyến mới. Admission và shared runtime không đổi. Chỉ thêm catalog đóng gói riêng, không ghi vào snapshot/runtime khi startup. Working tree ban đầu chỉ có thư mục chưa theo dõi `outputs/review-cache-template-20261012/`; đã giữ nguyên. Không commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Chưa có waveform/audio live gán nhãn, số đo tại loa, giá tài khoản thực tế hoặc ngân sách được duyệt. Chưa chứng minh mục tiêu giảm ngắt nhầm 50%, p95 final→stop 250 ms, median map live giảm 20% hoặc p95 tổng lượt tải bốn không tăng 10%. Do đó ba tính năng alias/outing/map parallel còn tắt mặc định; người triển khai bật trong môi trường nghiệm thu trước. Không tự thay `.env` của máy người dùng.

21 POI có nguồn web được kiểm tra ngày 15/10/2026, địa chỉ một số nơi mới là anchor/khu vực, không coi là pin hoặc điểm đón đã xác nhận; hoạt động hiện thời cần kiểm tra lại trước rollout. Alias là các nhầm lẫn người dùng cung cấp, chưa đo độ chính xác trên audio. Giữ xác nhận và hỏi lại khi mơ hồ. Bộ lọc lời đệm có phạm vi hữu hạn, không phục hồi được mọi câu nhiễu vô nghĩa.

Khảo sát giai đoạn hai đã ghi bảng đối chiếu stack hiện tại, LiveKit enhanced cancellation và Krisp SDK cùng nguồn chính thức tại runbook. Chưa tích hợp/license/benchmark giải pháp mới vì phải dựa trên audio còn lỗi và người dùng chốt chi phí/lựa chọn. Không cam kết phân biệt giọng khách với giọng nền.

Hoàn tác tính năng thử bằng các cờ cấu hình và restart process; khôi phục policy bảy tỉnh/xe/template theo hunk nếu cần quay về hành vi cũ. Nhóm state/reducer/extractor/planner/runner phải cùng phiên bản. Không rollback DB, không xóa báo cáo/bằng chứng hoặc thư mục có sẵn của người dùng. Nếu bỏ module mới thì đồng thời bỏ tham chiếu và package-data; không reset toàn working tree.
