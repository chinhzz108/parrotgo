# PR-08E — CI release gates

## Thay đổi trong `docker-publish.yml`, job `tests`

| Gate | Trước | Sau | Chặn? |
|---|---|---|---|
| Quét secret và dữ liệu vào image | không có | `scripts/check_secrets.py .` (bước mới, chạy trước pytest) | **Có** |
| pytest offline | có | không đổi | Có |
| Node | 4/6 | **6/6**: thêm `test_booking_result.cjs`, `test_dashboard_actions.cjs` | Có |
| `node --check` 4 file JS | có | không đổi | Có |
| Robustness smoke, so sánh đầy đủ (`missing`/`regressions`) | `continue-on-error` | giữ `continue-on-error`; kết quả ghi ra `reports/ci/robustness-compare.json` | Không (xem dưới) |
| Robustness **safety** | nằm trong bước không chặn | **bước mới chặn** (`if: always()`): fail nếu `safety_failures` khác rỗng, hoặc nếu file so sánh thiếu hay hỏng | **Có** |

### `scripts/check_secrets.py`
- Quét các file được track.
- **Quy tắc:** private key, AWS, GitHub, Slack, khóa kiểu OpenAI, Groq, Google API key; gán `*_KEY/SECRET/TOKEN/PASSWORD` có giá trị dài; cấm track `.env`/`.env.*` (trừ `.example`) và `*.pem|key|p12|pfx`; bắt buộc `.dockerignore` có `parrotgo_data_user/`.
- **Đầu ra:** chỉ in `file:dòng: tên quy tắc`, không in giá trị.
- **Bỏ qua:**
  - placeholder viết dạng `ALL_CAPS_PHRASE` (ví dụ trong `docs/VPS_AI20K_HANDOVER.md:116`, đã kiểm hình dạng mà không in giá trị);
  - key synthetic của test (`placeholderKEY`, `envfile…`, `example.test`).
- **Có test riêng (`tests/test_check_secrets.py`):** cây sạch → pass; token và giá trị gán → báo đúng quy tắc mà không lộ giá trị; `.env` bị track → báo; thiếu dòng `.dockerignore` → báo; cây tích hợp → 0 finding.
- **Giới hạn:** chỉ quét HEAD, không quét lịch sử. Muốn quét lịch sử thì dùng GitHub secret scanning hoặc `gitleaks` (cần chủ repo bật).

## Robustness: vì sao chưa bật chặn toàn phần

- Main `37dc65a` và bản tích hợp cho kết quả giống hệt: 86 PASS / 10 BLOCKED / 4 FAIL, `safety_failures=0`.
- `compare` thoát mã 1 vì 10 case `*_cancel_pending` **missing**.
- **Nguyên nhân đã xác định:** câu "Tôi muốn hủy yêu cầu đặt xe." ở phiên mới để `booking_status=collecting`, trong khi baseline của main kỳ vọng `cancel_pending`. Đây là hành vi hội thoại của main (policy hủy khi chưa có yêu cầu), một quyết định sản phẩm của đội main, ngoài phạm vi PR này.
- Bỏ `continue-on-error` sẽ làm CI fail vì lỗi có sẵn trên main. Theo quy tắc D.9 tôi **không** bỏ; thay vào đó tách riêng phần safety thành gate chặn.
- Không skip hay xóa test nào.
- **Mô phỏng bước mới:**
  - output thật → exit 0;
  - chèn 1 lỗi safety → exit 1;
  - thiếu file → exit 1.

**Phương án cho chủ dự án:**
- (a) Đội main sửa policy hủy, hoặc cập nhật baseline có review, rồi bỏ `continue-on-error`.
- (b) Giữ như hiện tại.

## Branch protection

`gh api repos/nvuoc/parrotgo/branches/main` trả `protected=false`; endpoint protection trả 404. **`main` không có branch protection.** Các workflow hiện chỉ để báo, không chặn merge.

**Chủ repo cần:**
- bật protection cho `main`;
- required checks: `tests` (Docker publish workflow) và `change-reports`;
- chặn force-push, trừ khi đang chủ động rewrite lịch sử theo `data-exposure-review.md`.

## Python 3.11

CI dùng Python 3.11. Máy local **không có** 3.11 (chỉ có 3.10, 3.12 trong `.venv`, 3.13). Muốn có 3.11 phải tải về (conda, PyPI hoặc pull image `python:3.11`), tức là truy cập registry hoặc mạng. Theo yêu cầu, tôi **dừng và xin phép**; chưa chạy.
