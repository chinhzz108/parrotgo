# Kiểm thử hội thoại bằng văn bản, state và SQLite

Công cụ `src.testing.robustness` chạy lõi `SessionRunner` thật với dữ liệu tổng hợp. Không cần web, micro, STT/TTS hay tài khoản khách. Đây là đánh giá văn bản và logic đặt xe; không phải nghiệm thu âm thanh.

## Chạy nhanh

Chạy tại root repo bằng Python trong `.venv`:

```powershell
# 100 ca đại diện cố định, AddressBridge on
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness run --profile smoke

# 1.000 tổ hợp hành vi/ngữ cảnh, chạy độc lập từng mode
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness run --profile regression --addressbridge off
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness run --profile regression --addressbridge shadow
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness run --profile regression --addressbridge on

# 100.000 biến thể; mỗi tiến trình có settings/cache riêng
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness.matrix --count 100000 --workers 8 --run-id stress-moi

# Có chi phí API: chủ động chọn profile live
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness run --profile live
```

Offline áp dụng `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false` trước import, chặn HTTP và kết nối ra ngoài. Socket loopback nội bộ của asyncio Windows vẫn được phép; HTTP loopback cũng bị chặn. Không sửa `.env` để chạy test. Nếu ứng dụng đã được import trong cùng process, adapter tạm thay settings và khôi phục sau ca. Luôn dùng process riêng cho harness. Import lạnh offline có thể khởi tạo singleton mock; không nhúng harness vào process vận hành trước, trong hoặc sau khi phục vụ cuộc gọi.

Live giữ provider/model/map/RAG trong cấu hình hiện tại, tối đa 50 ca, 15 lượt/ca, 1.000 HTTP attempt gồm retry và 30 phút ngân sách khởi chạy. Request đang chạy vẫn chịu timeout provider; không tạo request mới khi hết ngân sách. Ba ca liên tiếp lỗi hạ tầng làm dừng đợt. Corpus live mặc định không inject lỗi công cụ. Không chuyển sang mock khi live lỗi. Số lượt đã cấu hình provider không chứng minh có gọi model: xem cassette để phân biệt fast path, LLM, map và RAG HTTP.

Tất cả booking thử có DB riêng. Không gọi API tạo đơn production hoặc điều tài xế. Profile live không gửi dữ liệu từ `parrotgo_data_user`.

Từ 16/10/2026, harness kiểm tra context trước lượt mục tiêu. `setup_status` và `target_status` tách chuẩn bị khỏi thực thi mục tiêu; `failure_categories` phân biệt setup_failed, target_not_run và target_assertion_failed. Câu hỏi bổ sung địa chỉ không được tự trả “Đúng rồi”; muốn bổ sung phải khai báo `event.data.clarification_answers` theo pickup/destination. Việc từ chối xác nhận ứng viên sai vẫn giữ lỗi hành vi và assertion an toàn.

Chạy lại đúng 15 ca đã audit: `python scripts/rerun_live_15.py --run-id RUN_ID`; thêm `--live` để dùng provider/model gốc với DB thử. Script xuất comparison.md/json và không sửa oracle hoặc kết quả lịch sử. Xem [giao kết quả booking](BOOKING_COMPLETION.md).

## Kịch bản gốc và biến thể

`roots.v1.jsonl` chứa 1.000 tổ hợp **100 mẫu hành vi × 10 ngữ cảnh có thể đi tới qua thoại**, theo phân bố 100/180/180/120/100/80/80/60/60/40 của kế hoạch. Đây là đặc tả khai báo có thể review, không phải 1.000 transcript được người đánh giá độc lập. Không đếm thay seed hoặc diễn đạt lại thành ca gốc mới.

Mười ngữ cảnh: phiên mới, đang xác nhận điểm đón, đã xác nhận điểm đón, đang xác nhận điểm đến, đã xác nhận điểm đến, biết xe, biết số người, có giờ hẹn, xác nhận toàn chuyến, chờ xác nhận hủy. Prelude cũng có assertion; không suy ra độ phủ thực tế chỉ từ tên ngữ cảnh. Trạng thái đã quan sát và các node nằm trong trace.

Các nhóm gồm thứ tự slot; ASR/câu cụt/lời nói đời thường; địa chỉ/alias/địa giới/ngõ/cổng; đính chính/phủ định/nhiều ý; delivery/revision; FAQ/điều khiển; hủy/hỗ trợ/gọi lại; lỗi NLU/map/SQLite; executor cũ/ngắt lượt; giới hạn dịch vụ/thời gian. `segments` đưa interim/final và final trùng qua `VoiceController.on_transcript` thật, vô hiệu timer/âm thanh rồi chỉ gửi phần final đã gom vào core. `delivery` dùng `OutputDelivery` thật. `race` dùng barrier trên NLU/map, không đoán thứ tự bằng sleep.

`map_fixtures.json` là catalog tổng hợp riêng của offline, giúp đi tới trạng thái xác nhận và commit. Cờ verified trong fixture chỉ phục vụ test. Không coi tọa độ/địa chỉ fixture là kết quả geocode thật hoặc xác minh số nhà. Ca live không nạp fixture này. Seed sản phẩm được giữ nguyên.

Sinh corpus để kiểm tra hoặc chia sẻ:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness list --family correction
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness generate --roots --output outputs/roots-moi.jsonl
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness generate --seed 20261016 --count 100000 --output outputs/noise-moi.jsonl
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness run --input outputs/noise-moi.jsonl --profile stress
```

Bộ sinh có seed, loại trùng theo nội dung sự kiện/oracle; lưu parent và phép biến đổi. Phép biến đổi gồm từ đệm, mất dấu câu/dấu tiếng Việt, chèn lời nền, số đọc, tách lượt, đảo các mệnh đề độc lập và mất thông tin. Khi cố tình làm mất thông tin, thay oracle bằng giữ slot/không tự đặt; không tiếp tục yêu cầu bot đoán giá trị ẩn. Tách lượt giữ kỳ vọng cuối, không yêu cầu nửa đầu câu phải đủ thông tin. Chưa có bộ sinh tự do bằng LLM hoặc cam kết phủ mọi tổ hợp ba chiều.

## Viết oracle

Schema Pydantic từ chối trường không biết, ID chứa đường dẫn và ca không có assertion. Mỗi event có `information=clear|ambiguous|irrecoverable`. Check có `path`, `op`, `value`, `reason`; toán tử gồm `eq`, `ne`, `contains`, `folded_contains`, `not_contains`, `regex`, `unchanged`, `changed`, `truthy`, `falsy`, `in`.

Ví dụ ba tiêu chí độc lập:

```json
[
  {"path":"state.booking_slots.vehicle_type.value","op":"eq","value":"oto_7_cho","reason":"Khách chọn xe bảy chỗ"},
  {"path":"state.booking_slots.pickup","op":"unchanged","reason":"Đổi xe không đổi điểm đón"},
  {"path":"database.count","op":"eq","value":0,"reason":"Chưa xác nhận toàn chuyến"}
]
```

Đường dẫn bắt đầu bằng `state`, `database` hoặc `response`; trường thiếu luôn FAIL kể cả `falsy`. Kỳ vọng phải xuất phát từ nghiệp vụ hoặc thông tin khách thực sự đã cung cấp. Không sao chép output hiện tại để tạo oracle.

Mỗi lượt còn kiểm tra bất biến: một đơn tối đa, thành công có commit tương ứng, đúng nội dung/revision, xác nhận đang hiệu lực, không commit từ lượt cũ, không đặt khi hủy/handoff và tối đa một quyết định hỏi. Việc xác nhận status của slot có thể tăng revision; oracle kiểm tra nội dung nghiệp vụ không đổi thay vì buộc revision trước/sau bằng nhau.

Event `answer` chỉ phát đồng ý khi địa chỉ/giá trị đang được hỏi khớp fixture mong muốn; từ chối xác nhận sai ứng viên. Nó không phát một loạt “đúng rồi” bất chấp bot đọc gì. Không thêm `answer` tự động cho địa chỉ mơ hồ hoặc phép biến đổi làm thay đổi chuyến.

Sau hai lượt say được gán mơ hồ/không thể khôi phục mà không đổi slot hoặc quyết định và vẫn lặp câu hỏi, oracle báo `dialogue:repeated_no_progress`; phát hiện này chưa hiểu hoàn hảo mọi câu hỏi đồng nghĩa.

Lời đáp được chấm theo nội dung/action/state và mẫu bắt buộc/cấm, không buộc mọi câu giống nguyên văn. Phần chấm ngữ nghĩa chưa thay thế người review đối với mọi cách diễn đạt. `--judge` là tùy chọn live cho Cerebras/Groq đang cấu hình; chỉ lưu nhận xét, không quyết định PASS và không xóa lỗi an toàn.

## Python API, replay và giảm ca lỗi

```python
from src.testing.robustness import RunConfig, run_case, run_suite
from src.testing.robustness.corpus import roots

case = next(c for c in roots() if c.id == "timing_01_fresh")
result = run_case(case, RunConfig(addressbridge="on"))
summary = run_suite(roots(), RunConfig(run_id="baseline-moi", addressbridge="off"))
```

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness replay --run reports/robustness/RUN_ID --case CASE_ID
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness minimize --run reports/robustness/RUN_ID --case CASE_ID --attempts 30
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness compare --baseline reports/robustness/BASELINE --current reports/robustness/CURRENT --gate-safety
```

Replay offline chạy lại core không mạng. Replay live chỉ dùng cassette khớp method/URL không credential/hash body và đúng thứ tự; thiếu/sai request là ERROR, không lấy output của câu cũ gán cho câu mới. Thay đổi provider/prompt/thời gian có thể làm replay không khớp. Giảm ca lỗi chỉ chạy offline, tối đa số attempt, giữ ít nhất một fingerprint lỗi và lưu các run tái kiểm chứng; chưa giảm câu live bằng cách tiêu thêm API ngầm.

Chạy shard thủ công bằng `--shard 0 --shards 8`. Resume cần đúng run ID, mode, source hash, start time và scenario hash; không resume live để tránh reset ngân sách. Ca hoàn chỉnh giữ nguyên bằng chứng. Ca dở được lưu riêng dưới `interrupted/` khi chạy lại. JSONL kết quả bị hỏng cần review thủ công; công cụ không âm thầm bỏ dòng lỗi.

## Kết quả và CI

Mỗi run có manifest/source hash, kết quả JSONL, JUnit XML, HTML, `summary.json`, `failures.md`, seed catalog và fixture offline. Mỗi ca có trace gzip, cassette và SQLite gzip. Trace chứa input thật, phản hồi, state trước/sau, diff slot, extraction, node/tool trace, latency và assertion. Giải nén SQLite trước khi truy vấn read-only.

Smoke/regression mặc định dùng SQLite trên disk. Stress dùng SQLite in-memory thật với transaction và export backup SQLite sau ca để giảm I/O; ca resume luôn dùng disk. Stress không thay thế kiểm tra lỗi filesystem/khóa disk. Bộ test công cụ kiểm chứng commit/retry trên cả hai cách lưu.

- PASS: mọi assertion đã thực thi đạt.
- FAIL: có hành vi khác kỳ vọng; vẫn giữ nguyên FAIL trong baseline.
- ERROR: lỗi khi chạy ca hoặc fixture không khớp.
- BLOCKED: hết ngân sách, provider không dùng được hoặc chưa đi tới điểm fault/barrier cần kiểm chứng.
- NOT_RUN: chưa chạy do hạn mức/circuit breaker.

Exit code: 0 không có lỗi/block; 1 có FAIL/ERROR; 2 còn BLOCKED/NOT_RUN. So sánh baseline không đổi lỗi đã biết thành PASS. Khi thêm/sửa scenario, cần review lại baseline; check không tự chấp nhận assertion mới. `--gate-safety` chặn lỗi bất biến an toàn ngay cả khi đã có trong baseline.

Suite pytest hiện có chạy baseline bằng `ADDRESSBRIDGE_MODE=off`; các profile robustness tự đặt mode riêng, mặc định on. Không để pytest vô tình nhận mode on từ `.env` vận hành local.

PR chạy smoke và so với `baseline.smoke.v1.json` (86 PASS, 14 FAIL). Workflow **Text robustness assessment** chỉ chạy khi maintainer chủ động dispatch; regression so với `baseline.regression.v1.json` (861 PASS, 139 FAIL giữ nguyên), stress xuất toàn bộ phát hiện và trả lỗi nếu có FAIL. Không có lịch tự động gọi provider hoặc tự tiêu thời gian CI cho stress. Thêm workflow không tự bật required check/branch protection.

Độ trễ là backend/core, không phải từ khách nói đến khi nghe audio. Thống kê stress chịu ảnh hưởng số process và tải máy. Không dùng tỷ lệ PASS của mock để kết luận chất lượng Qwen/Vietmap live.

## Dữ liệu và AddressBridge

Dữ liệu cuộc gọi lịch sử chỉ dùng để rút ra nhóm lỗi; corpus không import các CSV khách. Không đưa raw transcript, `.env`, token hoặc API key vào bằng chứng/tài liệu. Cassette chỉ có request fingerprint, response và header content-type/retry-after; nguồn đầu vào luôn phải là dữ liệu tổng hợp.

`ADDRESSBRIDGE_MODE` được cố định theo phiên mới; đổi `.env` cần process mới. `.env.example` và mặc định code vẫn off. Quy trình image riêng, drain và rollback cấu hình tại [ADDRESSBRIDGE](ADDRESSBRIDGE.md); trạng thái VPS được ghi trong báo cáo bàn giao của tác vụ. Không tự bật timer deploy-main khi release chính thức chưa chứa tích hợp tương thích.

## Bằng chứng bàn giao 16/10/2026

Regression mới chạy lại bằng oracle v1.1: 861 PASS, 139 FAIL; kết quả và fingerprint khớp hoàn toàn việc chấm lại 1.000 trace gốc. Ba mode off/shadow/on đều 861/139. Oracle cũ chưa kiểm chứng mọi prelude; số 957/43 trước đây không phải số bàn giao. Câu hủy dài có thể bị mock hiểu thành địa chỉ, làm 100 prelude không đạt; ca vẫn FAIL và không được tính là đã phủ trạng thái chờ hủy.

Có thêm 15 ca trong `supplemental.v1.jsonl`, 13 PASS/2 FAIL, gồm hủy với câu rõ hơn, sau terminal và nhiễu kéo dài. Chạy bằng `run --input src/testing/robustness/supplemental.v1.jsonl --profile regression`. Không đổi câu trong corpus gốc để che lỗi.

Live đã thực thi 50/80 ca, còn 30 NOT_RUN do hạn mức: 34 PASS/16 FAIL theo oracle v1.1, 103 HTTP attempt (55 Cerebras, 48 Vietmap), không phải 103 cuộc gọi model. Reassessment chỉ chấm lại state đã ghi, không gọi provider lại. Lỗi prelude/chọn ứng viên không chứng minh thiếu an toàn commit; xem trace cụ thể.

100.000 biến thể được thực thi trên hai dải không giao nhau, seed 20261016. Công cụ `scripts/assemble_robustness_evidence.py` kiểm chứng ID và SHA-256 từng đầu vào, chấm lại trace bằng oracle hiện tại, giữ nguyên journal/SQLite gốc. Không coi chấm lại bằng chứng là chạy bot lần thứ hai. Replay live `flow_01_fresh` đạt PASS với 0 HTTP request; mẫu `address_01_cancel_pending` dừng ERROR khi request thứ hai khác cassette. Tuyệt đối không dùng lại output sai request. Bằng chứng remote có thể đọc trực tiếp từ archive đã xác minh checksum; trường `archive_member` chỉ rõ file trace bên trong (fragment trên link archive là chỉ dẫn, không phải trình giải nén của browser).

Kết quả stress cuối: {"PASS": 55119, "FAIL": 44868, "ERROR": 0, "BLOCKED": 13, "NOT_RUN": 0} / 100.000 ca thực thi; xem [báo cáo bàn giao](changes/2026-10-16-1028-bo-kiem-thu-hoi-thoai-va-bat-addressbridge.md).
