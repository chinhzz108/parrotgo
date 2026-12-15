# PR-06H tiếp theo: nguồn key env-file và PR-06I lỗi provider

Thời điểm: 16/10/2026 10:02 (UTC+7). Tên file: `2026-10-16-1002-pr06h-envfile-key-pr06i-provider-errors.md`.

## Yêu cầu và mục tiêu

- Cho wrapper đọc **duy nhất** `VIETMAP_API_KEY` từ `.env` local một cách an toàn, báo nguồn key, và dừng khi nguồn không rõ.
- Sửa PR-06I: 401/403/429/5xx/timeout không được tính thành `correct_clarification`/`correct_rejection`.
- Không gọi live, không tạo approval, không sửa `.env`, không commit.

## Hành vi trước và sau

**Trước:**
- Wrapper tự chọn nguồn key theo thứ tự (shell → Keychain → nhập ẩn), không đọc được `.env`, và không thể biết nguồn nào đã được dùng.
- Evaluator vẫn có các lỗ hổng: `API_ERROR` không có sự kiện HTTP bị chấm là đúng; timeout admission làm hỏng run; resume bỏ qua ca lỗi; báo cáo clarify/scope đếm cả ca lỗi.

**Sau:**
- `--key-source shell|env-file|keychain|hidden-input` là bắt buộc. `env-file` chỉ đọc một dòng bằng builtin bash.
- Mọi lỗi provider được ghi là lỗi hạ tầng, nằm ngoài mọi mẫu số, và được chạy lại khi resume.

## File/module đã thay đổi

- `scripts/run_exploratory_live.sh`: `--key-source`, bộ đọc `env-file`, xóa giá trị khỏi `BASH_REMATCH` sau khi dùng.
- `eval/address/evaluate.py`: thêm `PROVIDER_ERROR`, `NOT_SCORED`; `clarify_report`/`exploratory_scope` dùng `NOT_SCORED`; nhánh `API_ERROR` không có sự kiện; bắt `TimeoutError`; giữ `evaluation_status=failed`. Phân loại HTTP có sẵn trước đó (không do tôi viết) được giữ nguyên.
- Test mới: `tests/test_wrapper_key_sources.py` (19), `tests/test_provider_failure_scoring.py` (9).
- `tests/test_vietmap_auth.py`: test key sai định dạng thêm `--key-source shell` (assertion giữ nguyên).
- `reports/pilot-v4/pr-06h/envfile-key-and-pr06i.md`, pytest log/xml.

## Quyết định kỹ thuật và lý do

- Bắt buộc khai báo nguồn key thay vì đoán, đúng yêu cầu "nguồn không rõ thì dừng".
- Đọc `.env` bằng builtin để không có tiến trình con nào thấy key và không có rủi ro thực thi nội dung `.env`.
- Nhiều dòng khớp được coi là mơ hồ → dừng (pydantic có thể lấy dòng sau).
- Giữ nguyên phân loại PR-06I có sẵn; chỉ vá lỗ hổng. Không tính lại metrics của run 401.

## Kiểm thử

- Targeted: **150 passed**.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider`: **810 passed, 0 failed, 0 skipped** (2 lần chạy cuối).
- Trước đó 2 lần chạy có 1 failure chập chờn ở `test_voice_controller::test_interim_holds_endpoint_and_duplicate_final_is_ignored`, liên quan timing; chạy riêng 5/5 pass. Không sửa vì ngoài phạm vi.
- Test PR-06I: đỏ 9/9 trên bản sao trước khi vá, xanh 9/9 sau khi vá.
- Test wrapper chạy trên `/bin/bash` 3.2.57.
- `bash -n`, `git diff --check` đạt. Artifact và ledger không đổi; không rò key; 0 request mạng.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Lệnh live của wrapper giờ cần `--key-source`; lệnh cũ không có tham số này sẽ dừng an toàn.
- `metrics.json` có thêm outcome `PROVIDER_ERROR`/`PROVIDER_TIMEOUT`.
- Không đổi `.env`, `src/`, approval hay ledger.

## Hạn chế còn lại và cách hoàn tác

- Đường live thật vẫn chưa chạy.
- Nguyên nhân 401 vẫn chưa được xác minh (key Active theo console).
- Test voice chập chờn cần được theo dõi riêng.

Hoàn tác:
1. Khôi phục wrapper từ bản sao lưu trong scratchpad của phiên (`run_exploratory_live.before-envfile.sh`).
2. Gỡ các khối PR-06I bổ sung trong `evaluate.py` (bản trước khi vá: `evaluate.before-pr06i-gaps.py`).
3. Xóa 2 file test mới; bỏ `--key-source shell` trong `test_vietmap_auth.py`.
