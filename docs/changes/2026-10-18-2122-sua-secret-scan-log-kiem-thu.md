# Sửa CI secret scan trên log kiểm thử

Thời điểm: 18/10/2026 21:22, giờ Việt Nam (UTC+7). Tên file: `2026-10-18-2122-sua-secret-scan-log-kiem-thu.md`.

## Yêu cầu và mục tiêu

Khắc phục GitHub Actions dừng ở bước quét credential sau lần đồng bộ main, giữ nguyên bản sửa xác nhận địa chỉ trong [báo cáo 20:50](2026-10-18-2050-sua-xac-nhan-dia-chi-nhieu-y.md).

## Hành vi trước và sau

Trước: scanner báo 99 dòng `assigned_secret` trong ba log pytest. Toàn bộ match chứa cùng fixture giả được khai báo trong `tests/test_wrapper_key_sources.py`; không phải bằng chứng phát hiện credential thật. Pytest ghi giá trị tham số vào test ID và traceback. Bước test offline và robustness bị skip sau lỗi scan; gate dùng `always()` tiếp tục đọc file compare chưa được tạo nên báo lỗi phụ.

Sau: thay giá trị fixture trong ba log bằng `[REDACTED_TEST_KEY]`; scanner trên toàn bộ file tracked trả 0 finding. Không tạo file robustness giả hoặc bỏ gate an toàn. Workflow sẽ tiếp tục test khi scan thành công; kết quả CI mới cần được xác minh riêng.

## File/module đã thay đổi

- `reports/address-confirmation-baseline.txt`, `reports/address-confirmation-full-final.txt`, `reports/address-confirmation-full.txt`: che giá trị fixture, giữ traceback, tên hàm test và kết quả cũ.
- `reports/ci-secret-fix-tests.xml`: bằng chứng kiểm thử mới.
- Báo cáo này ghi nguyên nhân và phạm vi sửa; không sửa báo cáo lịch sử.

## Quyết định kỹ thuật và lý do

Sửa dữ liệu log được publish thay vì nới regex, thêm allowlist hoặc loại thư mục reports khỏi scanner. Kiểm tra trước khi thay xác nhận mọi match đều chứa fixture đã biết. Mỗi file có 39 lần xuất hiện giá trị được che (117 lần tổng cộng, nằm trong 99 dòng bị báo). So sánh byte với bản gốc lưu riêng trong `.tmp/ci-secret-fix/` xác nhận chỉ thay đúng giá trị này; giữ nguyên newline và phần còn lại.

Không sửa code core/NLU, test xác nhận địa chỉ, provider hoặc workflow. Giữ ngoài commit các thay đổi có sẵn của người dùng tại `.github/workflows/docker-publish.yml`, `pyproject.toml`, `requirements.txt`, `eval/booking/`, `reports/evaluation-20261018/` và thư mục output chưa theo dõi.

## Kiểm thử

- `.venv/Scripts/python.exe scripts/check_secrets.py .`: trước sửa 99 finding, sau sửa 0 finding, exit 0.
- `.venv/Scripts/python.exe -m pytest tests/test_check_secrets.py tests/test_address_confirmation_once.py -q -o cache_dir=.tmp/ci-secret-fix/cache --basetemp=.tmp/ci-secret-fix/pytest --junitxml=reports/ci-secret-fix-tests.xml`: 40 passed, 33,78 giây. Gồm test scanner vẫn bắt credential tổng hợp, không in giá trị, chặn file env và kiểm tra toàn repo; toàn bộ 35 ca xác nhận địa chỉ vẫn đạt.
- Đặt `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PARROTGO_DISABLE_DOTENV=1`, SQLite riêng dưới `.tmp/ci-secret-fix/` trước import; conftest tiếp tục cô lập DB/provider. Không gọi provider live.
- Không chạy lại toàn suite hoặc robustness local vì chỉ sửa giá trị hiển thị trong log, không sửa code ứng dụng/workflow; lần chạy GitHub Actions tiếp theo mới xác minh toàn pipeline trên Linux.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, schema SQLite, seed, cấu hình provider, hành vi booking, lệnh chạy hoặc dependency. Giữ kết quả lịch sử 32 lỗi Bash môi trường và số test đạt trong các log. Test ID tham số trong log được che giá trị; fixture gốc trong code test giữ nguyên.

## Hạn chế còn lại và cách hoàn tác

Gate robustness vẫn báo thiếu compare nếu một bước trước đó lỗi; đây là thông báo phụ, không chứng minh robustness có regression. Tác vụ xử lý nguyên nhân scan và không sửa workflow đang có thay đổi chưa commit của người dùng. CI xanh hoặc test mock không xác nhận cuộc gọi production.

Để hoàn tác riêng tác vụ, revert commit che fixture và báo cáo/bằng chứng mới; thao tác đó sẽ đưa lại cảnh báo scan nên chỉ thực hiện khi có cách publish log sạch thay thế. Không reset hoặc revert commit sửa xác nhận địa chỉ. Không xóa log bằng chứng cũ.
