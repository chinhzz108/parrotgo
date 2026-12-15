# PR-01: Cách ly môi trường test khỏi .env máy phát triển

Thời điểm: 16/10/2026 02:00 (UTC+7). Tên file: `2026-10-16-0200-pr01-cach-ly-moi-truong-test.md`.

## Yêu cầu và mục tiêu

Pilot V4.1, PR-01 đã được phê duyệt sau audit giai đoạn 00 (`reports/pilot-v4/repository-baseline.md`, điểm T1). Pytest offline không được phụ thuộc nội dung `.env` thật, không gọi provider live, không đọc/ghi DB vận hành. Không xóa `.env`, không đổi cấu hình production, không đổi logic booking/voice/dashboard/NLU.

## Hành vi trước và sau

Trước: `.env` được nạp từ bốn nơi khi import — `load_dotenv` ở `src/web/application.py` và `src/livekit_agent.py`, `Settings(env_file=".env")`, và AddressBridge tự đọc `VIETMAP_API_KEY` từ `.env`. Trên máy có `CUSTOMER_ACCOUNT_LIMIT=100`, test `test_production_config_fails_closed_and_requires_four_emails` fail dù dùng `_env_file=None`; key thật trong `.env` cũng có thể lọt vào test. Baseline: 583 passed, 1 failed, 0 skipped.

Sau: khi chạy pytest, `tests/conftest.py` đặt `PARROTGO_DISABLE_DOTENV=1` trước khi import `src`; cả bốn điểm nạp tôn trọng cờ này. Conftest xóa biến cấu hình/secret kế thừa từ shell, ép chế độ mock, đường dẫn DB trong `.tmp/pytest-env/<pid>/` và chặn kết nối mạng ra ngoài loopback. Ngoài pytest, cờ không được đặt nên ứng dụng nạp `.env` như cũ.

## File/module đã thay đổi

- `src/env_files.py` (mới): `dotenv_enabled()` và `load_project_dotenv()` — công tắc duy nhất cho mọi điểm nạp `.env`.
- `src/web/application.py`, `src/livekit_agent.py`: thay `load_dotenv(...)` bằng `load_project_dotenv()`, giữ nguyên thời điểm gọi (trước khi import provider/route).
- `src/config.py`: `env_file=".env" if dotenv_enabled() else None`.
- `src/addressbridge/vietmap.py`: không đọc key từ file `.env` khi cờ tắt dotenv được bật.
- `tests/conftest.py` (mới): môi trường test tập trung và chốt chặn mạng ở phạm vi session.
- `tests/test_env_isolation.py` (mới): 6 test cho cách ly, không có credential, import entrypoint, chặn mạng, và runtime ngoài pytest vẫn đọc `.env`.
- `docs/REPO_GUIDE.md`: mô tả cơ chế cách ly và lệnh pytest rút gọn.

## Quyết định kỹ thuật và lý do

- Dùng một biến opt-out thay vì phát hiện pytest trong code ứng dụng, để code production không phụ thuộc test framework và hành vi mặc định giữ nguyên.
- Đặt môi trường ở cấp module của `conftest.py`, vì pytest nạp file này trước khi thu thập test module. Nhờ đó singleton `settings` được tạo với cấu hình test; không phải sửa từng test.
- Danh sách biến cần xóa lấy từ `.env.example` và `deploy/production.env.example`, cộng thêm mẫu tên secret, để biến mới tự được bao phủ khi tài liệu cấu hình cập nhật.
- Chặn mạng bằng cách thay `socket.connect`/`connect_ex` chỉ trong process pytest và khôi phục khi kết thúc session. Host tải model ONNX của Chroma được cho phép để CI cache trống vẫn chạy được; đây không phải provider nghiệp vụ.
- `monkeypatch.setenv` sẵn có trong test LiveKit/Azure vẫn hoạt động, vì conftest chỉ xóa biến lúc khởi động.

## Kiểm thử

Python 3.12.12 trong `.venv`, macOS; `.env` local giữ nguyên với `CUSTOMER_ACCOUNT_LIMIT=100`.

1. Môi trường chuẩn (export mock/DB `.tmp` như baseline): test production-config — 1 passed.
2. Không export biến nào, `.env` có `CUSTOMER_ACCOUNT_LIMIT=100`: test production-config + `test_env_isolation.py` — 7 passed.
3. Toàn suite `.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr01/full2` — **590 passed, 0 failed, 0 skipped** (gồm 584 test cũ và 6 test mới). Log: `reports/pilot-v4/pr-01/pytest.log`, JUnit `pytest.xml`. Node `tests/*.cjs` 5/5 pass.
4. Cấu hình ngoài pytest: `Settings.model_config['env_file'] == '.env'`, đọc `CUSTOMER_ACCOUNT_LIMIT=100`; import `src.web.application` và `src.livekit_agent` vẫn nạp `.env` vào `os.environ`; `APP_ENV=production` thiếu điều kiện vẫn bị từ chối; cấu hình production hợp lệ vẫn khởi tạo được.
5. Không có request live: `test_external_network_is_blocked` xác nhận kết nối ngoài bị chặn, và suite xanh khi bật chốt chặn. Không ghi DB thật: SHA của mọi file trong `data/` trước và sau giống nhau, không có `data/*.db` mới.

Chưa chạy trên Windows và Python 3.11 (CI), vì máy không có.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API HTTP, schema, seed, cấu hình provider hoặc lệnh chạy. Biến mới `PARROTGO_DISABLE_DOTENV` mặc định không đặt, nên hành vi runtime/Docker giữ nguyên. Lệnh pytest cũ với các biến export vẫn chạy. Docker image vẫn đọc `.env` như trước, nhưng Compose thường truyền biến trực tiếp nên không đổi.

## Hạn chế còn lại và cách hoàn tác

- Subprocess do test khởi chạy kế thừa môi trường đã cách ly; muốn thử hành vi đọc `.env`, test phải tự bỏ cờ (như `test_runtime_outside_pytest_still_reads_dotenv`).
- Chốt chặn mạng chỉ bao phủ socket Python; thư viện native tự mở socket sẽ không bị chặn.
- Nếu CI cache model trống và host S3 của Chroma đổi tên, test RAG sẽ báo lỗi mạng rõ ràng; khi đó cập nhật `_DOWNLOAD_HOSTS`.
- `.env` local và `deploy/production.env.example` vẫn chứa `CUSTOMER_ACCOUNT_LIMIT=100` (không còn tác dụng); không sửa vì ngoài phạm vi.

Hoàn tác: xóa `src/env_files.py`, `tests/conftest.py`, `tests/test_env_isolation.py`; khôi phục `load_dotenv(...)` trong hai entrypoint, `env_file=".env"` trong `src/config.py`, bỏ hai dòng kiểm tra cờ trong `src/addressbridge/vietmap.py` và đoạn mới trong `docs/REPO_GUIDE.md`.
