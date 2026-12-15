# Bộ kiểm thử hội thoại bằng văn bản và bật AddressBridge

Thời điểm: 16/10/2026 10:28, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Tạo CLI/Python API đưa văn bản qua lõi hội thoại thật, kiểm tra hiểu/state/lời đáp/SQLite. Bàn giao 1.000 ca gốc theo trạng thái và hành vi, 100.000 biến thể có seed, giới hạn live và bằng chứng tái hiện. Đợt này đo baseline và ghi lỗi, không sửa các hành vi bot phát hiện. Bật AddressBridge local/VPS bằng image riêng, bảo toàn workspace đang có thay đổi; không commit/push.

## Hành vi trước và sau

Trước: thiếu bộ đánh giá tự động rộng cho ASR văn bản nhiễu và toàn vòng xác nhận/commit; local Bridge off, image VPS chưa có tích hợp mới. Sau: package kiểm thử dùng SessionRunner/graph/reducer/SQLite thật, mỗi ca cô lập; CLI list/generate/run/replay/minimize/compare và API run_case/run_suite. Xuất JSONL/JUnit/HTML/trace/SQLite và nhóm lỗi, giữ FAIL trong baseline. Một ca không đạt prelude vẫn FAIL, không được tính là đã phủ trạng thái đích.

Corpus gốc gồm 100 đặc tả hành vi × 10 prelude thật, đúng phân bố 100/180/180/120/100/80/80/60/60/40; không phải 1.000 transcript được người đánh giá độc lập. Có thêm 15 ca hủy rõ, sau terminal và nhiễu kéo dài. Biến thể seed 20261016 loại trùng và khai báo phép biến đổi kỳ vọng; không yêu cầu đoán thông tin đã mất.

## File/module đã thay đổi

- `src/testing/robustness/`: schema, corpus/fixture/versioned baseline, engine/sandbox, transport ngân sách/cassette, oracle, reassessment, adapter delivery/transcript, báo cáo và CLI/sharding.
- `tests/test_robustness_tool.py`: cố ý tạo lỗi oracle thiếu, đổi slot, báo thành công chưa commit, stale commit, fixture sai request, phục hồi journal và đối chiếu archive.
- `scripts/assemble_robustness_evidence.py`, `reassess_robustness_run.py`, `run_robustness_slice.py`: đối chiếu dải thực thi, xác minh hash, đọc archive không cần bung hàng trăm nghìn file; giữ bằng chứng gốc.
- `scripts/prepare_robustness_release.py`, `deploy/enable_addressbridge_snapshot.py`: snapshot allowlist/quét credential, drain/backup/health và bật image riêng. Tích hợp AddressBridge trong core là thay đổi có sẵn của người dùng, không phải vá hành vi phát hiện trong đợt này.
- `pyproject.toml`: đóng gói tài nguyên test; workflow Docker thêm smoke/so baseline, workflow assessment chủ động cho regression/stress. Không đổi branch protection.
- `docs/TEXT_ROBUSTNESS.md`, `ACCEPTANCE_TESTING.md`, `REPO_GUIDE.md`, `ARCHITECTURE.md`, `ADDRESSBRIDGE.md`, `VPS_AI20K_HANDOVER.md`; [bàn giao dễ đọc](../../outputs/text-robustness-20261016/index.md).

## Quyết định kỹ thuật và lý do

Không clone luật nghiệp vụ để giả lập bot: dùng runner thật, chỉ adapter fault/đồng hồ/barrier/delivery. Offline set mock và RAG false trước import, chặn HTTP/kết nối ngoài; chạy process riêng, không nhúng vào process vận hành vì singleton import. Stress dùng SQLite in-memory transaction thật và export SQLite từng ca; kiểm tra lỗi filesystem vẫn dùng disk riêng.

Oracle chấm slot/action/nội dung có căn cứ và truy vấn SQLite độc lập; trường thiếu không được coi là false hợp lệ. Xác nhận kiểm tra nội dung nghiệp vụ, không cấm revision tăng hợp lệ. Gấp dấu chỉ cho phép raw/source của mutation mất dấu đã khai báo. LLM judge mặc định tắt và không quyết định PASS. Kiểm chứng prelude thực tế và hai lượt mơ hồ không tiến triển; chưa hiểu hoàn hảo mọi câu đồng nghĩa.

Bằng chứng stress gồm ordinal 0–49.999 local và 50.000–99.999 VPS, không giao nhau; local có một số ca dư do process chạy trước khi dừng, không đưa vào mẫu số. Tất cả 100.000 ID và SHA-256 đầu vào đã đối chiếu với bộ sinh cùng seed. Journal/trace/SQLite gốc không sửa; oracle v1.1 chỉ chấm lại state đã ghi. Gói remote SHA-256 `7e31a9d7a328762fe6ef294ec7071b1686825a7ba2ccb5dcb2b90a0dffb9e382`; `archive_member` chỉ đường dẫn bên trong. Phần giải nén dở được giữ, không tính là ca chạy mới.

## Kiểm thử

Dùng `.venv/Scripts/python.exe -X utf8`, offline rõ mock/mock/RAG false, DB riêng dưới `.tmp/`.

| Kiểm tra | Kết quả thực tế |
|---|---|
| Suite nền trước công cụ, `pytest -q ... --junitxml=reports/robustness/baseline.xml` | 612 PASS |
| Suite đầy đủ, `pytest -q -p no:cacheprovider --basetemp=.tmp/robustness-delivery/pytest --junitxml=reports/robustness/delivery-pytest.xml` | 656 PASS, 2 warning dependency |
| Suite cuối mode off rõ ràng, `pytest -q ... --junitxml=reports/robustness/handover-off-pytest.xml` | 657 PASS, 2 warning dependency |
| Công cụ sau bổ sung đọc archive, `pytest tests/test_robustness_tool.py -q ... --junitxml=reports/robustness/tool-delivery2.xml` | 45 PASS |
| Image QA Linux v3, no network, toàn suite tại snapshot phát hành | 637 PASS |
| `-m src.testing.robustness run --profile smoke` | 86 PASS / 14 FAIL / 100 thực thi |
| `run --profile regression --addressbridge off`, shadow, on | Mỗi mode 861 PASS / 139 FAIL / 1.000 thực thi, sau chấm lại v1.1 |
| Chạy lại regression mới với oracle hiện tại | 861 PASS / 139 FAIL; toàn bộ status/fingerprint khớp 1.000 trace on gốc đã chấm lại |
| `run --input src/testing/robustness/supplemental.v1.jsonl --profile regression` | 13 PASS / 2 FAIL / 15 thực thi |
| Stress hai dải đủ 100.000, seed 20261016 | {"PASS": 55119, "FAIL": 44868, "ERROR": 0, "BLOCKED": 13, "NOT_RUN": 0} |
| Live trong hạn mức 50 ca, 15 lượt, 1.000 request, 30 phút | 34 PASS / 16 FAIL / 50 thực thi, 30 NOT_RUN do cap; 103 HTTP attempt = 55 Cerebras + 48 Vietmap |
| Replay offline flow_01_fresh và live flow_01_fresh | Mỗi ca PASS, 0 request mạng |
| Replay live address_01_cancel_pending | ERROR exact_request_mismatch_at_1, 0 request mạng; từ chối cassette khác request |
| Minimize correction_09_pickup_confirmed | 2 attempt thu nhỏ và tái kiểm chứng, giữ fingerprint lỗi; không sửa oracle |
| Compare smoke/regression với baseline đã review, --gate-safety | Không regression/missing/safety failure mới; FAIL đã biết vẫn FAIL |
| Wheel asset và YAML workflow | Corpus/fixture/baseline/Bridge resources có đủ trong wheel; YAML parse đạt; CI GitHub chưa chạy vì không push |
| Dữ liệu khách nguồn | SHA-256 cả 7 file giữ nguyên; không đưa transcript/PII vào corpus/provider |

Lệnh stress: `python -m src.testing.robustness.matrix --count 100000 --workers 12 --run-id stress-100000-v1`; dừng local sau dải đầu đủ. VPS chạy dải sau bằng `scripts/run_robustness_slice.py --start 50000 --stop 100000 --workers 4`, container riêng no-network/CPU/RAM giới hạn, không mount data vận hành. Lệnh chốt: `python scripts/assemble_robustness_evidence.py --local reports/robustness/stress-100000-v1 --remote reports/robustness/remote/stress-range-50000-100000-v1.tar.gz --output reports/robustness/stress-complete-reviewed-v11 --count 100000 --cutoff 50000 --seed 20261016`.

[Stress summary](../../reports/robustness/stress-complete-reviewed-v11/summary.json), [JUnit](../../reports/robustness/stress-complete-reviewed-v11/junit.xml), [HTML](../../reports/robustness/stress-complete-reviewed-v11/index.html), [lỗi nhóm](../../reports/robustness/stress-complete-reviewed-v11/failures.md). Số gốc trước điều chỉnh oracle: {"FAIL": 22573, "PASS": 77414, "BLOCKED": 13}; có 22711 ca đổi verdict khi chấm lại, không sửa execution gốc.

Lỗi chính root: câu hủy dài bị mock hiểu thành địa chỉ (100 prelude không đạt), sửa nhiều ý/loại xe, thời gian giả định và yêu cầu nhắc lại làm đổi slot độc lập. Supplemental giữ lỗi nhận lời nhiễu thành địa chỉ. 139/16 FAIL không phải 139/16 nguyên nhân độc lập. Kết quả 957/43 trước sửa thiếu sót evaluator không còn là baseline bàn giao. Không sửa bot/skip assertion để xanh.

Lượt suite `handover-pytest.xml` nhận mode on từ `.env` local và chạy khi tổng hợp còn hoạt động: 653 PASS/4 FAIL (outing catalog disabled, RAG manifest write failure, interrupted address detail, map pool aliases). Chạy lại đúng bốn test với mode off rõ ràng đạt 4 PASS; chưa quy mọi nguyên nhân cho tải máy. CI đã pin mode off cho suite cũ; robustness vẫn tự chạy mode đã chọn.

Các bằng chứng lỗi trung gian vẫn giữ: setup thiếu thư mục basetemp; oracle ban đầu hiểu sai tăng revision hợp lệ; một test voice phụ thuộc sleep25ms lỗi khi 12 process stress làm tải nặng, sau dừng tải toàn suite đạt; image v2 chuẩn hóa nhầm CRLF tài nguyên bị checksum phát hiện và thiếu git trong QA. V3 giữ nguyên bytes tài nguyên, git chỉ thêm image QA. Đợt live sandbox đầu bị chặn network được giữ riêng, không cộng vào 103 attempt live thành công kết nối. Đóng gói wheel đã build/verify thành công; lần ghi đường dẫn report sai được sửa ở bước xác minh, không đổi package.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, schema SQLite, seed nghiệp vụ, cấu hình provider hoặc lời chạy cũ. Không commit/push. `.env` local bật mode on; mặc định code và `.env.example` vẫn off. Đã xác minh phiên mới từ process mới nhận mode/version; không khẳng định restart server local đang mở.

VPS triển khai image riêng `parrotgo:addressbridge-20261016-v3`, ID bắt đầu `8abb36ced53b`, source overlay tối thiểu đã kiểm tra. Automatic approval review từng từ chối payload broad vì nguy cơ chứa dữ liệu nhạy cảm; đã thay bằng allowlist 57 file và quét credential 0 hit, được duyệt, không còn bước bị chặn. Không upload archive broad.

Đã maintenance/drain admission về 0, lưu backup trên host, recreate Web/worker và kiểm chứng SessionRunner/SQLite thử riêng trong cả hai container. Mode on, catalog 213 mục, version `88dc207c7ba61d6a24e87b7634551d110ab9e45bab29d0733564971d813b681c`. Web healthy, worker running, RAG/Redis healthy, call HTTP 200; không coi worker running là audio nghiệm thu. Không chạy migration/provider switch. Backup riêng `/home/nvuoc/parrotgo-backups/addressbridge-20261016-v3/` không tải vào repo.

Timer `parrotgo-autodeploy.timer` disabled/inactive để tránh ghi đè image riêng. Chỉ bật lại khi release chính thức chứa tích hợp tương thích. Kiểm tra lại cuối ngày 16/10 khoảng 10:13 UTC+7 cho thấy image và health vẫn giữ, container stress đã exited.

## Hạn chế còn lại và cách hoàn tác

Không cam kết mọi chuỗi vô hạn, không chứng nhận chất lượng LLM/map bằng mock, không đánh giá âm thanh. 1.000 ca cần review nghiệp vụ độc lập thêm; ma trận hiện nêu độ phủ quan sát, chưa có chứng nhận mọi tổ hợp đôi/ba chiều. Những prelude không đạt và candidate live sai không được tính là đã đi qua trạng thái dự kiến. Handoff/delivery/lỗi provider được mô phỏng adapter, không phải gọi tổng đài thật. Live chưa chạy 30 ca còn lại và chưa nghiệm thu audio tải một/bốn phiên theo yêu cầu phạm vi. Baseline giữ FAIL để theo dõi, không phải chứng nhận bot đã đạt corpus. Nhận xét judge chưa chạy vì mặc định tắt.

Hoàn tác công cụ bằng bỏ các file mới/phần sửa đúng phạm vi tác vụ, không revert workspace của người dùng. Trước rollback VPS phải drain theo runbook; đặt ADDRESSBRIDGE_MODE=off và recreate Web/worker cho phiên mới, hoặc image tương thích đã lưu. Giữ DB hiện tại/checkpoint; không chép backup SQLite cũ đè đơn mới. Không tự bật lại timer nếu image đích chưa tương thích. Không xóa bằng chứng cũ khi dọn file tạm.
