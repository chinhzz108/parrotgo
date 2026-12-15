# PR-08D — Audit CI

Chỉ đọc. **Chưa sửa** workflow nào.

## 1. Workflow và job

| Workflow | Trigger | Job | Chặn merge? |
|---|---|---|---|
| `change-reports.yml` | PR, push main/master | `change-reports`: `check_change_reports.py --base` | Có, nếu là required check |
| `docker-publish.yml` | PR, push main/master, tag `v*`, thủ công | `tests` (bên dưới) | Có, nếu là required check |
| | | `build-and-push`: `needs: tests`, bỏ qua khi là PR | Có. Image chỉ được build khi `tests` đạt |
| `text-robustness.yml` | **chỉ chạy thủ công** | `assess` (regression/stress) | Không; không chạy trên PR |

**Các bước trong job `tests`:**

| Bước | Chặn job? |
|---|---|
| Kiểm báo cáo thay đổi | Có |
| pytest offline (toàn bộ suite, gồm các test booking safety, PR-06M, PR-08C, PR-08D) | **Có** |
| Node: `test_dashboard_events`, `test_dashboard_refresh`, `test_dashboard_customer`, `test_customer_account` | **Có** |
| `node --check` 4 file JS | **Có** |
| Robustness smoke + `compare --gate-safety` | **Không**, vì `continue-on-error: true` (`docker-publish.yml`, bước "Test text robustness smoke against reviewed baseline") |
| Upload artifact (`if: always()`) | Không |

## 2. Phát hiện

1. **`continue-on-error: true` trên gate an toàn robustness.** Bước này không chặn được gì.
   - Chạy offline trên **cả main `37dc65a` lẫn bản tích hợp** cho kết quả giống hệt: 86 PASS / 10 BLOCKED / 4 FAIL.
   - `compare` thoát mã 1: 10 case trong baseline bị "missing" (`context:not_reached:cancel_pending`). `regressions=0`, `safety_failures=0`.
   - Nghĩa là gate đang đỏ sẵn trên main; bỏ `continue-on-error` ngay sẽ làm mọi PR fail. Bản tích hợp **không** làm kết quả xấu đi.
2. **CI bỏ sót 2 test Node:** `tests/test_booking_result.cjs` (main thêm cho kết quả booking) và `tests/test_dashboard_actions.cjs`. Cả hai đều pass khi chạy local.
3. **Không có bước security:** không quét secret, không kiểm dependency, không kiểm dữ liệu nhạy cảm, không kiểm `.dockerignore`. Riêng việc dữ liệu không vào image nay đã có test pytest.
4. **Phiên bản Python:** CI dùng 3.11, local dùng 3.12. Tôi chưa chạy suite trên 3.11.
5. **Branch protection:** không kiểm được từ local (cần quyền admin GitHub). Workflow tồn tại không có nghĩa là bắt buộc phải qua (đúng như AGENTS.md).
6. `text-robustness.yml` chỉ chạy thủ công nên không bảo vệ merge.

## 3. Đề xuất sửa tối thiểu (chờ phê duyệt, chưa áp dụng)

```yaml
# docker-publish.yml, job tests, bước Node:
          node tests/test_booking_result.cjs
          node tests/test_dashboard_actions.cjs
```

**Robustness:**
1. Sửa nguyên nhân 10 case `cancel_pending` bị BLOCKED, hoặc cập nhật baseline có review. Đây là việc của đội main.
2. Sau đó bỏ `continue-on-error`.
3. Trong lúc chờ, tách thành 2 bước:
   - `compare --gate-safety` chỉ fail khi `safety_failures` khác rỗng: bước này **chặn**;
   - phần so sánh đầy đủ giữ không chặn.

   Cần xác nhận tool có cờ chỉ kiểm safety; nếu chưa có thì phải thêm vào tool, và đó là thay đổi code riêng.

**Security tối thiểu:** bước quét secret (ví dụ `gitleaks` ở chế độ chỉ báo) và bước khẳng định `parrotgo_data_user/` có trong `.dockerignore`.

**Ngoài repo:** chủ remote đặt `tests` và `change-reports` thành required check cho `main`.

## 4. Kết luận

- **Có chặn merge khi test quan trọng fail không?** Có cho pytest (booking safety, idempotency, an toàn địa chỉ, phạm vi), 4/6 test Node và `node --check`, nhưng **chỉ khi** branch protection bắt buộc job `tests`. Điều này chưa xác minh được.
- **Không** chặn: gate safety của robustness, 2 test Node bị bỏ sót, và mọi kiểm tra security.
