# Audit repository và baseline Pilot v4 (giai đoạn 00)

Thời điểm: 16/10/2026 01:35 (UTC+7). Tên file: `2026-10-16-0135-audit-baseline-pilot-v4.md`.

## Yêu cầu và mục tiêu

Audit repository tại HEAD `a013779`, dựng môi trường test offline an toàn, xác định baseline test, luồng Voice → LangGraph → booking commit, guard giao dịch, admission, handoff/outbox và phần chỉ có trong tài liệu. Không triển khai tính năng, không gọi provider live, không chạm DB vận hành.

## Hành vi trước và sau

Không đổi hành vi ứng dụng. Trước: chưa có `.venv` và báo cáo baseline cho Pilot v4. Sau: có `.venv` local (không theo dõi bởi Git), báo cáo `reports/pilot-v4/repository-baseline.md` cùng log/JUnit test.

## File/module đã thay đổi

- Thêm `reports/pilot-v4/repository-baseline.md`: bản đồ kiến trúc, guard, rủi ro, test baseline, biến môi trường, dependency graph PR.
- Thêm `reports/pilot-v4/baseline-pytest.log`, `reports/pilot-v4/baseline-pytest.xml`: bằng chứng pytest.
- Thêm báo cáo này. Không sửa `src/`, `tests/`, `.env`, cấu hình hay tài liệu hiện trạng. Các thay đổi chưa commit có sẵn của người dùng được giữ nguyên.

## Quyết định kỹ thuật và lý do

- Cài thủ công thay vì `setup_env.sh` vì script chạy pytest không đặt mode mock và có thể tạo `.env`.
- Dùng Python 3.12 (máy không có 3.11 như CI); ghi rõ khác biệt.
- Đặt toàn bộ DB/Chroma/snapshot test trong `.tmp/baseline/` để không ghi vào `data/`.
- Không sửa lỗi test phát hiện được (rò `.env` qua `load_dotenv`) vì giai đoạn 00 chỉ audit; đề xuất thành PR-01.

## Kiểm thử

- `pytest` toàn suite với `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false DASHBOARD_ENABLED=false` và DB trong `.tmp/baseline/`: 583 passed, 1 failed, 0 skipped (40,1 s). Lỗi: `tests/test_production_features.py::test_production_config_fails_closed_and_requires_four_emails` do `.env` local có `CUSTOMER_ACCOUNT_LIMIT=100` bị `load_dotenv` nạp vào môi trường.
- Chạy lại `tests/test_production_features.py` với `CUSTOMER_ACCOUNT_LIMIT=0`: 19 passed.
- Node: 5/5 file `tests/*.cjs` pass; `node --check` 4 file JS pass.
- Không chạy: nghiệm thu audio/LiveKit/Azure/OAuth/Redis thật, provider live, Docker build — cần dịch vụ trả phí/mạng, ngoài phạm vi.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, dữ liệu seed, cấu hình hoặc lệnh chạy. Không chạy migration. `.venv/` và `.tmp/` là thư mục local không commit.

## Hạn chế còn lại và cách hoàn tác

Kết quả là baseline trên macOS/Python 3.12, chưa đối chiếu CI 3.11. Các điểm kỹ thuật trong báo cáo baseline là đề xuất chưa sửa. Hoàn tác: xóa `reports/pilot-v4/` và báo cáo này; có thể xóa `.venv/`, `.tmp/baseline/`.
