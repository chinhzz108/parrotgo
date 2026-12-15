# Sửa đặt xe và tích hợp AddressBridge theo phiên

Thời điểm: 16/10/2026 00:36, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Triển khai kế hoạch sửa hội thoại và tận dụng AddressBridge/Excel để đề xuất địa chỉ, giữ tính đúng của booking, khả năng phục hồi và luồng đang hoạt động. Không triển khai production hoặc thay provider.

## Hành vi trước và sau

- Trước: AddressBridge đứng riêng; Excel chưa được dùng, số ngõ có thể bị coi là số nhà, lựa chọn xe bằng số trần thiếu xử lý, câu đồng ý ngập ngừng có thể thành địa chỉ, resume kèm nội dung bị từ chối.
- Sau: thêm mode off/shadow/on mặc định off, pin mode/catalog theo phiên; checkpoint cũ mặc định off. Nhánh bật giữ resolver gốc chắc chắn, phân tích cục bộ và đề xuất alias/fuzzy qua maps hiện có. Ứng viên gắn target/revision, chỉ cho chọn khi đã trình bày câu hỏi, luôn xác nhận đầy đủ địa chỉ trước booking.
- Giữ nguyên lời gốc/chi tiết cho tài xế; Excel chỉ cung cấp candidate. Hành chính một–nhiều không sinh tọa độ; mâu thuẫn phường/quận cần làm rõ. Địa chỉ ngoài Hà Nội không chạy crosswalk Hà Nội; alias legacy vẫn giữ phạm vi cũ.
- Bổ sung pending_address_edits để chặn xác nhận chuyến cũ khi sửa còn chờ. Thông báo ngoài vùng chỉ rõ slot. Bộ đếm tiến triển địa chỉ không dùng raw/revision làm bằng chứng tiến triển: hai lần đổi cách hỏi, ba lần đề nghị hỗ trợ; giữ cơ chế hỗ trợ cũ cho dạng không hiểu khác.
- Nhận 4/7 theo focus, thống nhất đồng ý/phủ nhận, vẫn giữ delivery guard. Resume kèm nội dung được xử lý một lần sau khi lựa chọn thành công. Ưu tiên yêu cầu gặp người rõ ràng, không tuyên bố đã kết nối. Giữ dashboard waiting/connecting/operator/callback hiện có.
- Thêm biến thể câu hỏi km, trả rõ chưa có tổng cước, định tuyến vali về FAQ hành lý approved; thông báo rate limit có retry_after, giữ cooldown và thông tin chuyến.

## File/module đã thay đổi

- `scripts/build_addressbridge_catalog.py`: đọc XLSX bằng thư viện chuẩn, tạo JSON 213 dòng và tài nguyên có manifest. Không thay workbook nguồn.
- `src/addressbridge/resources/`, `resources_data.py`: catalog, nguồn hành chính và checksum ngoài volume dữ liệu; sửa parser, normalization, gazetteer và giải thích ranking. Các reader cũ ưu tiên bản tài nguyên package.
- `src/services/addressbridge_runtime.py`, `map_budget.py`, `map_resolver.py`, `map_execution.py`, `vietmap_v4.py`, node map: adapter optional, request budget và truyền deadline vào worker. Facade `src/services/addressbridge.py` giữ chữ ký cũ.
- State, session init, extractor, reducer, policy; `address_progress.py`, `reply_polarity.py`, NLU rules, fast extraction, voice controller, QA và templates: các thay đổi hội thoại nêu trên.
- `tests/test_addressbridge_booking.py`: 28 ca tổng hợp về dữ liệu, parser, scope, mode, lựa chọn, phục hồi và request budget.
- `src/config.py`, `.env.example`, `pyproject.toml`: cờ mode, tài nguyên và discovery package src rõ ràng.
- [Hướng dẫn AddressBridge](../ADDRESSBRIDGE.md), [kiến trúc](../ARCHITECTURE.md), [bản đồ repo](../REPO_GUIDE.md) và báo cáo này.

## Quyết định kỹ thuật và lý do

Không tạo client/executor mới trong đường booking. Các truy vấn dùng transport/cache/singleflight/semaphore hiện có, chia sẻ deadline và tối đa sáu HTTP request cho một target mỗi lượt. Cache hit không tiêu thêm request. Không gọi geocode/migration mở rộng tự động. ContextVar được copy vào map executor khi bật parallel.

Giữ tối đa ba ứng viên trong state, đọc hai; hơn ba khả năng yêu cầu khu vực thay vì chọn ba dòng tùy ý. Trùng alias không gộp thành một địa điểm. Catalog có 1.042 biến thể và tám biến thể ứng với nhiều tên chuẩn; giữ đủ 213 dòng kể cả nguồn lặp hoàn toàn. ID bao gồm tên/địa chỉ/dòng nguồn, ổn định với cùng workbook; không tự nhận là POI ID quốc gia.

Nguồn gốc và số nhà không được nâng thành xác minh vị trí. Chỉ kế thừa tỉnh từ địa chỉ đã xác nhận, không kế thừa đề xuất map chưa xác nhận. Shadow chỉ chạy local, log số lượng/trạng thái, không ghi transcript/địa chỉ mới vào log. Tài nguyên không được sửa nóng trong process đang chạy.

Build wheel ban đầu phát hiện setuptools tự coi thư mục src là source root, làm mất namespace src và bỏ tài nguyên khai báo. Đã thêm package discovery rõ ràng cho src/src.* và kiểm tra lại wheel có namespace, config, catalog và crosswalk. Không đổi lệnh chạy/import của ứng dụng.

## Kiểm thử

Mọi lệnh pytest dưới đây dùng `.venv/Scripts/python.exe`, đặt trước import: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH và ADMISSION_DB_PATH riêng dưới `.tmp/ab-implementation/`. Pytest dùng `-q -p no:cacheprovider`, basetemp riêng từng vòng và `--junitxml=reports/...`.

- Lần baseline đầu: 414 đạt, 170 lỗi setup do thiếu thư mục cha basetemp; giữ bằng chứng `reports/addressbridge-implementation-baseline.xml`. Đã tạo thư mục cha, không sửa assertion.
- Baseline hợp lệ trước tích hợp lõi, sau chỉnh chuẩn hóa/parser ban đầu: 584 đạt, 0 lỗi; `reports/addressbridge-implementation-baseline-valid.xml`.
- Nhóm đầu: 199 đạt, 1 lỗi do lời rate limit bỏ cụm đã được kiểm tra; đã giữ cụm đó và bổ sung retry_after. Nhóm sau 177 đạt; bằng chứng focused/regression XML được giữ.
- Một test mới từng đi nhầm đến extract_live/SDK do điều kiện nhận yêu cầu operator quá rộng phần phủ định, kết thúc provider_error; không có kết quả live được dùng làm bằng chứng. Đã sửa phạm vi phủ định và đặt mock chặn extract_live trong ca đó. Những test provider mới còn lại dùng transport mock. Không thực hiện đánh giá provider/audio live.
- Toàn suite trung gian: 603 đạt; một vòng sau 608 đạt, 1 lỗi kế thừa tỉnh chưa xác nhận. Đã sửa điều kiện, giữ nguyên assertion cũ. Không xóa/skip test để làm xanh.
- Toàn suite sau sửa: `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/ab-implementation/delivery --junitxml=reports/addressbridge-implementation-delivery.xml`: **612 đạt, 0 lỗi, 2 cảnh báo deprecation SDK/Chroma**, 182,76 giây. Vòng verified trước đó cũng 612 đạt.
- Sau giới hạn crosswalk chỉ Hà Nội: `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/ab-implementation/target-final tests/test_addressbridge_booking.py tests/test_address_refinement.py --junitxml=reports/addressbridge-implementation-target-final.xml`: **63 đạt, 0 lỗi**. Có assertion chặn gọi resolver Hà Nội cho alias Hải Phòng.
- 28 test mới kiểm tra build lặp lại giống byte, 213 dòng/1.042 alias/tám nhóm trùng, lỗi checksum/tài nguyên, package import với data ngoài trống, graph chọn ứng viên, revision/delivery, lỗi provider, sáu HTTP thực tế qua transport mock, cache hit không tiêu budget, deadline qua executor, ngoài vùng, pending edits, resume và QA.
- `python scripts/build_addressbridge_catalog.py`: sinh đủ 213 dòng. Build offline bằng pip wheel phát hiện lỗi discovery; build lại sạch tại `.tmp/ab-implementation/wheel-build` với `setuptools.setup(script_args=['build','--build-base',...,'bdist_wheel','--dist-dir',...])` đạt. Kiểm tra ZIP wheel có các đường dẫn src/addressbridge/resources, config và src/services/addressbridge_runtime.py, catalog đủ 213 dòng.
- `docker version` không kết nối được Docker daemon; chưa build/run container hoặc mount volume thật. Test subprocess package với data ngoài trống đã đạt, không coi đó là nghiệm thu Docker.
- Kiểm tra cuối: git diff --check, liên kết tài liệu và validate_report trực tiếp; không dùng check_change_reports --base để kết luận thay đổi chưa commit đã được CI kiểm tra.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP endpoint, schema SQLite, seed, provider/model hoặc admission. Thêm state nội bộ trong checkpoint JSON, không migration. Facade cũ giữ chữ ký; Web/LiveKit vẫn dùng cùng graph và runtime/guards hiện tại. Không bật STT_ALIAS_ENABLED/MAP_PARALLEL_ENABLED hoặc AddressBridge on cho môi trường vận hành.

Không sửa dữ liệu nguồn parrotgo_data_user, workbook Excel, thay đổi README có sẵn hoặc các báo cáo lịch sử. `.env.example` chỉ thêm dòng/comment AddressBridge bên cạnh các chỉnh sửa sẵn có. Không đọc/xuất key vào tài liệu, không commit/push. Các phiên đang chạy giữ mode/catalog; rollback cấu hình chỉ đưa phiên mới về off.

## Hạn chế còn lại và cách hoàn tác

Chưa nghiệm thu Docker có volume thật, provider/audio thật ở một/bốn phiên, số lượt trung vị hoặc p95 audio; chưa đủ điều kiện bật on production. Không có audio lịch sử để kết luận sửa hết vấn đề STT/ngắt lời. Không thêm tổng cước, chính sách hành lý mới hoặc tích hợp tài xế. Kho đường/POI AddressBridge cũ vẫn là pilot, dữ liệu Excel chỉ dùng gợi ý. Thử nghiệm thực tế chi nhánh/POI và chất lượng ranking vẫn cần staging.

Giữ bản tương thích checkpoint khi rollback; không chép database backup đè dữ liệu mới. Có thể tắt nhánh mới bằng ADDRESSBRIDGE_MODE=off cho phiên mới. Nếu cần hoàn tác code, hoàn tác riêng các hunk/file được liệt kê của tác vụ, giữ thay đổi người dùng có trước trong README/.env.example, workbook và mọi bằng chứng cũ. Không xóa nguyên thư mục dữ liệu hay reports.
