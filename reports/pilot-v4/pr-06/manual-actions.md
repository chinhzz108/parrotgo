# PR-06 — MANUAL ACTION REQUIRED

Không mua dịch vụ, đổi billing hay gọi API trả phí khi chưa được phê duyệt. Không đọc/ghi giá trị secret; dưới đây chỉ nêu tên biến. Kiểm tra lại đơn giá, hạn mức và đường dẫn console trên trang chính thức trước khi dùng (giao diện nhà cung cấp có thể thay đổi).

| # | Hạng mục | Bắt buộc cho PR-06? | Trạng thái |
|---|---|---|---|
| 1 | Vietmap API (live eval) | Không (offline đã đủ để merge code); **cần** để kết luận chất lượng thật | Key đã có trong `.env` theo người dùng; live **BLOCKED** chờ phê duyệt chi phí |
| 2 | Dataset địa chỉ có nhãn | Không cho code; **bắt buộc** cho mọi tuyên bố chất lượng | BLOCKED |
| 3 | Google Places key | Không | Không cần |
| 4 | Azure Speech | Không | Không cần cho PR-06 |
| 5 | Audio + consent | Không | Chỉ cần nếu muốn đo lỗi STT |
| 6 | Staging (LiveKit/Azure/Vietmap thật) | Không cho PR-06; cần trước phát hành | BLOCKED |

## 1. Vietmap API

1. **Vì sao:** đo recall/ranking/FCMR trên kết quả Vietmap V4 thật; mock chỉ có 18 truy vấn.
2. **Trang:** cổng Vietmap Maps API `https://maps.vietmap.vn` (đăng ký tài khoản, phần quản lý API key).
3. **API cần bật:** Autocomplete V4 và Place V4 (repo gọi `api/autocomplete/v4` và `api/place/v4`).
4. **Credentials:** tạo API key trong console. Nên giới hạn key theo IP máy chạy hoặc domain nếu console hỗ trợ; dùng key riêng cho đánh giá.
5. **Biến:** `VIETMAP_API_KEY`; live app cần `MAP_MODE=live`. Live eval cần thêm `PARROTGO_EVAL_ALLOW_LIVE=1` và cờ `--live`. Evaluator bỏ qua `.env`, nên key phải được export vào shell.
   - **Phát hiện:** `.env` local hiện có **2 dòng `VIETMAP_API_KEY=`** (không đọc giá trị). Hãy giữ một dòng; với pydantic-settings, dòng sau có thể ghi đè dòng trước. `.env` vẫn `MAP_MODE=mock`, nên ứng dụng chưa dùng key.
6. **Kiểm tra an toàn (sau khi duyệt):** chạy holdout 3 ca, tối đa khoảng 18 lời gọi (≤ 3 truy vấn × (autocomplete + place) mỗi ca):
   ```sh
   export VIETMAP_API_KEY="$(grep '^VIETMAP_API_KEY=' .env | tail -1 | cut -d= -f2-)"
   PARROTGO_EVAL_ALLOW_LIVE=1 .venv/bin/python -m eval.address.evaluate --cases eval/address/cases.example.jsonl \
     --out .tmp/eval/live-smoke --split holdout --live
   unset VIETMAP_API_KEY
   ```
   Kỳ vọng synthetic lấy từ fixture, nên lần này chỉ kiểm tra **kết nối và luồng**, không đo chính xác. Không dán key vào chat/log.
7. **Chi phí/rủi ro:** tính theo request theo bảng giá Vietmap của tài khoản; lộ key nếu dán vào lệnh lưu history (dùng cách export ở trên). Phần mềm không tự gọi live.
8. **Bắt buộc PR-06:** không. Live **BLOCKED**: cần anh/chị xác nhận "cho phép chạy live tối đa N lời gọi".

## 2. Dataset có nhãn

1. **Vì sao:** không có nhãn thì mọi chỉ số chỉ là synthetic.
2. **Nơi lưu:** **ngoài repo** nếu từ cuộc gọi thật; dùng định dạng `eval/address/README.md`.
3. **Cần:** ≥ 200 ca chia development/holdout, mỗi ca có place_id hoặc tọa độ (+ tolerance), loại POI, số nhà, cổng, outcome kỳ vọng, `reviewer`, `reviewed_at`. Có thể bắt đầu từ 75 ca `cases.cli-audit-unlabeled.jsonl`.
4. **Credentials/biến:** không. Chạy `--cases /đường/dẫn/ngoài/repo.jsonl`.
5. **Kiểm tra:** `load_cases` báo trùng ID/PII/thiếu reviewer.
6. **Chi phí/rủi ro:** công gán nhãn; dữ liệu cá nhân phải có consent và lưu ngoài Git.
7. **Bắt buộc PR-06:** không cho code; bắt buộc trước khi báo cáo tỷ lệ chính xác.

## 3–5. Google Places, Azure, audio

Không cần cho PR-06 (không đổi provider, không đo STT). Không tạo tài khoản.

## 6. Staging

Cần LiveKit/Azure/Vietmap thật trên môi trường tách production để nghe lời đọc địa chỉ mới và câu hỏi phân biệt trước khi phát hành. BLOCKED; không thực hiện trong PR-06.
