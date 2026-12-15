# PR-08E — Integration regression

Môi trường: offline, `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`, provider giả. Log trong `.tmp/pr08e/` của sandbox.

| Kiểm tra | Kết quả |
|---|---|
| Full pytest, Python 3.12, lần 1 | **1064 passed, 0 failed, 0 skipped** |
| Full pytest, Python 3.12, lần 2 | **1064 passed** |
| Full pytest, **Python 3.11** | **CHƯA CHẠY**: máy không có 3.11; cần phép tải về |
| Node `tests/*.cjs` | **6/6** |
| `node --check` app/dashboard/dashboard_customer/customer_account | 4/4 |
| `git diff --cached --check 37dc65a` | 0 vi phạm mới |
| `scripts/check_secrets.py` trên cây tích hợp | 0 finding |
| Secret/PII trong phần tích hợp thêm so với main | 0/6 giá trị secret của `.env`; email chỉ có `@example.test`; 3 số điện thoại đều là số test; 0 file dữ liệu khách bị đổi |
| Build context (offline) | Main có 7 file dữ liệu khách; bản tích hợp có 0 |
| Mô phỏng gate robustness safety | Đúng cả 3 trường hợp |

## Nhóm kiểm thử

| Nhóm | Kết quả |
|---|---|
| PR-08C + 08D + 08E + test scanner | 71 passed |
| PR-08E Hà Nội (cấu hình, bảng tuyến, xác minh, thiếu tỉnh, không nối "Hà Nội", landing, `app.js`, câu chữ) | 23 passed. Kiểm bằng đột biến: 5/5 guard mới bị test bắt |
| Booking idempotency, retry, checkpoint | 70 passed |
| Operator claim/ACK fencing | 11 passed |
| Địa chỉ chưa xác minh → không booking | 9 passed |
| Checkpoint cũ / sửa của operator | 3 passed |
| SQLite contention + admission | 42 passed |
| Tìm toàn quốc / phạm vi pilot / test 6b | 31 / 8 / 2 passed |
| Số nhà, POI / nhiều chi nhánh / ngân sách ≤ 6 / không trùng handoff | 22 / 6 / 3 / 4 passed |
| Evaluator, phân loại lỗi provider | 60 passed |
| Voice/dashboard (3 file, 128 test) | 35/36 lần pass. **1 lần fail** ngay sau pha CPU tải nặng; không tái hiện trong 25 lần máy rảnh và 10 lần dưới 8 tiến trình đốt CPU. Tên test **không được ghi lại**. Ghi nhận là chập chờn chưa xác định |
| 2 test chập chờn của PR-07E | 20/20 khi máy rảnh, 20/20 dưới tải |

## Test được cập nhật theo hợp đồng cấu hình mới (không nới assertion)

| Test | Thay đổi |
|---|---|
| `test_production_features::test_production_config_fails_closed_and_requires_four_emails` | Fixture production thêm `SERVICE_AREA_MODE='nationwide'`: production nay phải khai báo mode. Mọi assertion giữ nguyên |
| `test_pr08d_service_area::test_default_mode…` → `test_local_default_is_unset_and_behaves_nationwide` | Mặc định local nay là "chưa đặt", hành xử toàn quốc |
| `test_pr08c_integration::test_unverified_address_never_reaches_a_confirmed_booking` | Tham số hóa theo dashboard: có dashboard → `operator_required`; không có → `collecting`; cả hai: 0 booking |
| `test_pr08c_integration::test_q1_out_of_area_reply…` | (từ PR-08D) |

**Sự cố trong lúc kiểm thử:** một lần `kill` danh sách PID trong zsh không tách được từ, nên 8 tiến trình đốt CPU chạy thêm vài phút. Đã dừng thủ công, kiểm lại còn 0 tiến trình.
