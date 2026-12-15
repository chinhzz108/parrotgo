# Sửa CI AddressBridge sau merge

Thời điểm: 15/10/2026 19:40, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng cung cấp log CI sau đồng bộ mã AddressBridge vừa merge: tám lỗi collection cùng trỏ tới SyntaxError tại resolver.py dòng 235. Xác định nguyên nhân và sửa để các test chạy được trong môi trường CI hiện tại.

## Hành vi trước và sau

F-string lồng nhau tái sử dụng dấu nháy không được Python 3.11 trong CI và Docker chấp nhận, khiến import AddressBridge thất bại. Sau sửa, nhãn lựa chọn dùng nối chuỗi, giữ nguyên tên đường và hậu tố khu vực. Sau khi qua collection, phát hiện thêm ba test async yêu cầu pytest-asyncio nhưng requirements chỉ cài pytest. Chuyển ba test sang asyncio.run như các test async khác trong repo, giữ nguyên assertion.

## File/module đã thay đổi

- `src/addressbridge/resolver.py`: ghép nhãn clarification_options tương thích Python 3.11.
- `tests/test_addressbridge_street_search.py`: chạy ba ca async bằng asyncio.run, bỏ import pytest không còn dùng.

## Quyết định kỹ thuật và lý do

Giữ phiên bản Python của workflow và Docker; sửa cú pháp thay vì nâng runtime để bỏ qua lỗi. Không thêm dependency test khi asyncio chuẩn đã đủ chạy các coroutine độc lập. Giữ giới hạn ba lựa chọn và nội dung lựa chọn hiện có. Không thay assertion, skip test, dữ liệu hành chính hoặc thuật toán tìm địa chỉ.

## Kiểm thử

Đã tái hiện trực tiếp lỗi từ bản HEAD bằng Python 3.11 cài sẵn: `compile()` trả `f-string: unterminated string`, dòng 235. Sau sửa, dùng cùng Python 3.11 compile toàn bộ 178 file Python trong src/tests/scripts: đạt. Không ghi pycache ra ngoài workspace. Python 3.11 này không có pytest; toàn bộ test hành vi dùng Python 3.14.7 của `.venv`, không coi đó là chạy trọn môi trường Linux CI.

Môi trường trước import: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH và ADMISSION_DB_PATH riêng dưới `.tmp/addressbridge-ci/`.

Vòng đầu sau sửa cú pháp: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/addressbridge-ci/full --junitxml=reports/addressbridge-ci-full.xml`: 578 đạt, 3 lỗi test async thiếu plugin, 5 cảnh báo; 145,30 giây. Đã sửa cách chạy ba ca này, không bỏ assertion.

Vòng cuối: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/addressbridge-ci/final --junitxml=reports/addressbridge-ci-final.xml`: **581 đạt, 0 lỗi, 2 cảnh báo deprecation SDK/Chroma**, 119,83 giây. Bằng chứng: `reports/addressbridge-ci-final.xml`. `git diff --check` và validate_report cho báo cáo này đạt.

Kiểm tra JavaScript theo workflow: `node tests/test_dashboard_events.cjs` (7 đạt), `node tests/test_dashboard_refresh.cjs` (8 đạt), `node tests/test_dashboard_customer.cjs` (11 đạt), `node tests/test_customer_account.cjs` (10 nhóm đạt). `node --check` cho app.js, dashboard.js, dashboard_customer.js, customer_account.js đều thành công. Không gọi provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, dependency, workflow, Python runtime, schema, seed hoặc cấu hình provider. Không nối AddressBridge vào Voice Agent. Giữ thư mục outputs chưa theo dõi có sẵn của người dùng. Chưa commit/push/deploy hoặc rerun workflow GitHub.

## Hạn chế còn lại và cách hoàn tác

Phải chạy CI trên commit được phát hành để xác nhận đầy đủ Ubuntu/Python 3.11 và Docker build. Kiểm tra cú pháp trực tiếp Python 3.11 không thay thế toàn suite trên runtime này. Hoàn tác riêng hai file theo hunk của tác vụ, giữ báo cáo và bằng chứng; không cần migration hoặc đổi dữ liệu.
