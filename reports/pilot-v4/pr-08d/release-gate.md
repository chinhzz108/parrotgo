# PR-08D — Integration release gate

## 1. Preflight

| Mục | Kết quả |
|---|---|
| `origin/main` (`git ls-remote`, chỉ đọc) | `37dc65a513853adccf9f157de8fcfebfa4ab5b5b`, không đổi |
| Sandbox | `integration-pr08a`, HEAD `a789023` (PR-07E còn nguyên), `MERGE_HEAD` `37dc65a`; tree đầu phiên `ed95b51…`, khớp PR-08C |
| Backup `~/parrotgo-backups/pr08b-20261016` | SHA-256 khớp bản ghi; `/tmp/parrotgo08a-backup.l9BeDD` còn |
| Repo gốc | HEAD `c83a540`, stash `stash@{0}` còn, `git status` chỉ có các thay đổi đã có từ trước; không sửa gì |
| Báo cáo đã đọc | AGENTS.md, PR-08A, PR-08B, PR-08B.1, PR-08C |

## 2. Thay đổi trong PR-08D (chỉ trong sandbox, đã stage, chưa commit)

| File | Thay đổi |
|---|---|
| `src/config.py`, `.env.example` | `SERVICE_AREA_MODE` (`nationwide` mặc định / `pilot`); validate khi khởi động, fail closed |
| `src/services/admin_normalizer.py`, `service_area.py` | `province_key`, `parse_service_area` dạng thuần; chỉ chế độ `pilot` mới giới hạn phạm vi |
| `src/services/vietmap_v4.py`, `map_resolver.py` | Xác minh trước, rồi mới kết luận `out_of_area` |
| `src/core/validators.py`, `nodes/persistence.py` | `addresses_serviceable`; không booking ngoài phạm vi pilot |
| `src/services/templates.py` | `out_of_area_text()` theo câu chữ đề xuất; chỉ nhắc handoff khi có dashboard |
| `src/cli/runner.py` | Banner CLI lấy theo `service_label()` |
| `.dockerignore` | Loại `parrotgo_data_user/` khỏi image |
| `tests/test_pr08d_service_area.py` (mới, 22 test) | Fail closed, chưa xác minh ≠ `out_of_area`, không booking ngoài vùng, câu chữ, dockerignore |
| `tests/test_pr08c_integration.py`, `test_address_safety_pr06m.py` | Fixture đặt `SERVICE_AREA_MODE` theo hợp đồng mới. Một khẳng định câu chữ đổi sang câu chủ dự án đề xuất; ý định "pilot không nói toàn quốc" được giữ |

## 3. Kết quả

| Kiểm tra | Kết quả |
|---|---|
| Test PR-08D | 22/22 |
| Kiểm bằng đột biến | 5/5 guard mới bị test bắt: guard phạm vi trong persistence, xác minh trước `out_of_area`, validate khi khởi động, fail closed khi chạy, câu handoff |
| Full offline pytest | **1035 passed, 0 failed, 0 skipped**, chạy 2 lần liên tiếp |
| Node | 6/6 pass |
| `git diff --cached --check 37dc65a` | 0 vi phạm mới; 17 dòng whitespace còn lại có sẵn trong main |
| Secret/PII trong phần tích hợp thêm so với main | 0/6 giá trị secret của `.env`; 0 private key/AWS/GitHub/OpenAI; email chỉ có `@example.test`; 3 số điện thoại đều là số test; 0 file `parrotgo_data_user` bị đụng |
| Robustness smoke | 86/10/4, giống hệt main. Gate đỏ sẵn trên main (xem `ci-audit.md`) |
| Không chạy | Provider live, Python 3.11, kiểm tra branch protection |

**Final integration tree (index sandbox, chưa commit):** `99ee43816de16aa3f9e67f9b40d61bdaee215832`

## 4. Quyết định còn lại của chủ dự án

1. **Danh sách tỉnh pilot** cho `SERVICE_AREA_PROVINCES` và việc đặt `SERVICE_AREA_MODE=pilot` trên staging/pilot. Tôi không tự chọn.
2. **Mặc định khi quên cấu hình:** giữ `nationwide` như main (hiện tại), hay buộc mọi `APP_ENV=production` khai báo chế độ tường minh? Phương án sau đổi mặc định của production.
3. **Câu chữ tĩnh** "toàn quốc" trong `landing.html` và `app.js`.
4. **`parrotgo_data_user/`:** chọn phương án A/B/C/D trong `data-provenance.md`, và chỉ định người phụ trách dữ liệu.
5. **CI:**
   - thêm 2 test Node;
   - xử lý gate robustness (sửa 10 case BLOCKED hoặc tách safety gate);
   - thêm bước security;
   - bật required checks.
6. **Câu `out_of_area`:** duyệt chỗ khác nhỏ duy nhất, tức đổi "điểm đón" theo đúng vai trò của địa chỉ.

## 5. GO/NO-GO

- **Integration commit trong sandbox:** **GO có điều kiện**, khi chủ dự án xác nhận:
  - (a) chấp nhận phương án A cho `parrotgo_data_user/` ở bước này;
  - (b) chấp nhận hợp đồng `SERVICE_AREA_MODE`.

  Tree đã sạch và đã kiểm.
- **Push / PR lên main:** NO-GO cho tới khi quyết định 4 và 5 có hướng xử lý. Required checks chưa được xác minh.
- **Staging:** **NO-GO**:
  - chưa có danh sách tỉnh pilot;
  - CI gate an toàn robustness không chặn;
  - image từ main hiện tại (trước bản tích hợp này) vẫn chứa dữ liệu khách;
  - chưa chạy live sau PR-08C/08D;
  - cấu hình staging chưa được kiểm tách khỏi production.
