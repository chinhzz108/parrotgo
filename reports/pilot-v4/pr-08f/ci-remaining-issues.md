# PR-08F — CI: các vấn đề còn lại

## 1. Workflow sau PR-08E (`docker-publish.yml`, job `tests`)

| Bước | Chặn job? |
|---|---|
| Kiểm báo cáo thay đổi | Có |
| `scripts/check_secrets.py` | Có |
| pytest offline (toàn bộ, gồm phạm vi Hà Nội, an toàn booking, idempotency) | Có |
| Node 6/6 + `node --check` 4 file | Có |
| Robustness smoke, so sánh đầy đủ | Không (`continue-on-error`) |
| Robustness safety (`safety_failures`, hoặc thiếu file so sánh) | Có |
| `build-and-push` | `needs: tests`, nên không build image nếu `tests` fail |

**Có chặn được merge không?** Chưa.
- `main` **không có branch protection** (`protected=false`, đọc qua GitHub API ở PR-08E). Job fail chỉ hiện đỏ, không ngăn merge hay push trực tiếp.
- Chủ repo cần đặt `tests` và `change-reports` thành required checks. Tôi không tự thay đổi.

## 2. Lỗi robustness "hủy yêu cầu" (đã phân tích lại; sửa kết luận PR-08E)

**Hiện tượng:** 10 case `*_cancel_pending` bị BLOCKED, `compare` báo 10 case *missing*, exit 1. Kết quả giống hệt nhau trên main `37dc65a` và trên bản tích hợp.

**Nguyên nhân (2 tầng):**
1. **Baseline cũ hơn engine trong cùng commit `6f0f155`.**
   - Baseline (`source_run=smoke-current-v11`) ghi 10 case này là **FAIL đã biết** (baseline: 86 PASS / 14 FAIL).
   - Engine trong cùng commit thêm `DriverBlocked('Setup did not reach the required target context')`, nên các case này thành **BLOCKED**.
   - `compare` coi BLOCKED là *missing*.
   - Hành vi bot không đổi: `booking_status` vẫn là `collecting` ở cả hai.
   - PR-08E ghi rằng "baseline kỳ vọng `cancel_pending`" là **chưa chính xác**: baseline đã ghi nhận đây là lỗi đã biết.
2. **Lỗi gốc nằm ở NLU giả lập offline (`src/services/nlu/mock.py`).**
   - Regex hủy chỉ nhận "hủy xe", "hủy đặt xe", "hủy chuyến", "hủy giúp/cho tôi", "không đi nữa", "thôi không đặt".
   - Câu "Tôi muốn hủy yêu cầu đặt xe." được phân loại `provide_info`, và bot còn hỏi nó như một địa chỉ (`clarify_address`), kể cả giữa lúc đang đặt xe.
   - Prompt `model_v2` (`nlu/model.py`) đã có ví dụ này; NLU dùng LLM thật không bị ảnh hưởng theo cách này. Lỗi chỉ ở mock.

**Thử nghiệm sửa tối thiểu** (chạy trong sandbox rồi **hoàn tác ngay, không stage**): thêm `hủy\s+(?:yêu\s+cầu|đơn)(?:\s+đặt\s+xe)?` vào regex hủy.

| | Trước | Sau |
|---|---|---|
| Smoke | 86 PASS / 10 BLOCKED / 4 FAIL | **94 PASS** / 1 BLOCKED / 5 FAIL |
| `compare` | missing 10 | improved 9, missing 1 (`fault_06_cancel_pending`), **regressions 1**, safety 0 |
| pytest liên quan (`-k "cancel or nlu or mock"`) | — | 31 passed |

- Case hồi quy `flow_10_cancel_pending` lộ ra khi luồng hủy thực sự chạy: sau khi xác nhận hủy, `booking_status` và số bản ghi trong DB không như kịch bản kỳ vọng.
- Đây là lỗi hành vi thật của luồng hủy, trước đây bị che vì kịch bản không tới được bước hủy. Nó thuộc chính sách hủy của main, nên cần đội main quyết định.

**Đề xuất (không đổi baseline chỉ để pass):**
1. PR riêng của đội main:
   - sửa regex mock như trên;
   - điều tra `flow_10_cancel_pending` (luồng xác nhận hủy và ghi DB) và `fault_06_cancel_pending`;
   - sau đó tạo baseline mới **có review**, từ một run sạch, với chú thích lý do.
2. Khi `compare` sạch (0 regressions, 0 missing), bỏ `continue-on-error`.
3. Trong lúc chờ: giữ gate safety chặn (đã có từ PR-08E).

## 3. Còn lại

- Python 3.11 chưa chạy (xem `python311-regression.md`).
- Bước quét secret chỉ quét HEAD. Quét lịch sử cần GitHub secret scanning hoặc `gitleaks`, do chủ repo bật.
- Đã từng có 1 lần fail chập chờn ở voice/dashboard (PR-08E, 1/36 lần). PR-08F không tái hiện.
