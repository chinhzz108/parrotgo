# PR-06H — Chẩn đoán Vietmap HTTP 401

Chẩn đoán hoàn toàn offline: **0 request mới**. Không in hay ghi bất kỳ phần nào của key; chỉ báo độ dài, định dạng và so sánh boolean. Không sửa `.env`, approval, ledger hay artifact của run.

## Kết luận

**Root cause: CHƯA xác minh được.** Phía code đã được kiểm chứng là đúng. Nguyên nhân gần như chắc chắn nằm ở **giá trị key được dùng lúc 09:34**, hoặc ở **trạng thái key phía Vietmap**. Repo không có bằng chứng để phân biệt hai khả năng này, vì artifact không lưu nội dung lỗi của Vietmap. Đã thêm ghi lỗi (đã khử secret) cho lần sau.

## Artifact của run thất bại

| Mục | Giá trị |
|---|---|
| Run ID | `exploratory-live-01-development` |
| Approval | `PARROTGO-VIETMAP-DEV-20261016-02`, claim 2026-10-16 09:34:26 +07 (ledger: 1 mục duy nhất) |
| Metrics `generated_at` | 2026-10-16 09:34:27 +07. Đây là **metrics của run 401**. Lần chạy sau bị evaluator chặn ("approval already used") trước khi ghi gì, nên **không có metrics mới** |
| HTTP thực tế | **4 / trần 14**, `stop_reason=None` (không chạm trần) |
| Endpoint | 4 × `autocomplete` (`https://maps.vietmap.vn/api/autocomplete/v4`); 0 × place |
| Status | 4 × **401**. Latency 146 / 32 / 31 / 32 ms (phản hồi nhanh, đúng kiểu từ chối xác thực) |
| Ca phát sinh request | cli-regional_word, cli-generic_chain, cli-building_floor, cli-fake: mỗi ca 1 request, `tool_status=API_ERROR`, không retry, không fallback (API_ERROR dừng vòng fallback) |
| Ca không phát sinh request | cli-ambiguous_city, cli-conflict: resolver trả `NOT_FOUND` cục bộ, không gọi provider |
| Nội dung lỗi Vietmap | **Không được lưu** (evaluator cũ chỉ ghi status) |
| Cache | TTL cache trong process không lưu lỗi. Không có cache dùng chung giữa các run |
| Checkpoint | `status=complete`, 6 record (gồm 4 ca API_ERROR). Run ID này đã có trong ledger nên không resume hay chạy lại được trên thư mục đó |

SHA-256 của mọi file trong `.tmp/exploratory-live-01-development/` và ledger được ghi trước PR-06H và kiểm lại sau: **khớp 7/7**.

## Audit xác thực (10 câu hỏi)

1. **`.env` có key không rỗng?** Có, 1 giá trị dài 48 ký tự, chỉ gồm `[A-Za-z0-9_-]`. Không có nháy, khoảng trắng, CR, `#` hay `export`. python-dotenv đọc ra cùng độ dài.
2. **Nhiều dòng?** Hiện chỉ **1 dòng** (bản trùng lặp ở PR-06 đã được gỡ). Tuy nhiên `.env` được sửa lúc **09:36:13**, tức **sau** run 401. Nội dung lúc 09:34 không còn kiểm chứng được.
3. **Wrapper lấy key từ đâu?** Thứ tự: `VIETMAP_API_KEY` trong shell → Keychain `parrotgo-vietmap-eval` → hỏi ẩn.
   - Hiện **không có mục Keychain**. Shell của phiên kiểm tra này cũng không có biến key.
   - Vậy lúc 09:34, key đến từ **shell của anh/chị hoặc từ ô nhập ẩn**. Wrapper cũ không ghi lại nguồn nên không biết là nguồn nào. Wrapper **không đọc `.env`**.
4. **Key có được chuyển đúng đến evaluator?** Có. Test chạy chính launcher của wrapper với evaluator giả: key đến nguyên byte (so SHA-256), qua stdin, không nằm trong argv.
5. **Evaluator đọc đúng biến?** Có. Trong tiến trình con có `PARROTGO_DISABLE_DOTENV=1`: `settings.VIETMAP_API_KEY` bằng đúng giá trị của biến môi trường, và không có secret nào khác bị nạp từ `.env`.
6. **Endpoint trả 401:** chỉ `autocomplete/v4`. Run không tới được `place/v4`.
7. **Cách gửi key:** query parameter `apikey` trên cả Autocomplete V4 và Place V4. Không dùng header. Test fake transport xác nhận đúng 1 lần, nguyên byte, `headers=None`.
8. **Có phù hợp không?** Cùng cách gọi này đã nhận **20 × HTTP 200** trong PR-06B (02:57 cùng ngày, cùng endpoint). Từ đó đến nay code chỉ thay đổi phần budget/ghi sự kiện, không đổi tham số. Tài liệu Vietmap không được tra lại trực tuyến trong PR-06H (không gọi mạng); bằng chứng phù hợp là kết quả 200 trước đó.
9. **Nhầm key khác (Phoenix, Google…)?**
   - Giá trị trong `.env` không trùng với biến secret nào khác.
   - Wrapper chỉ đọc `VIETMAP_API_KEY` hoặc mục Keychain riêng.
   - Nếu lúc 09:34 anh/chị **dán nhầm** vào ô nhập ẩn, hoặc shell còn `export` một key cũ/khác, wrapper cũ vẫn gửi đi mà không có cách phát hiện.
10. **Do `PARROTGO_DISABLE_DOTENV=1`?** Không. Biến này chỉ chặn đọc `.env`. Key trong môi trường tiến trình vẫn được dùng (có test). Thiếu key thì dừng trước request, không gửi request rỗng.

## Giả thuyết còn lại (xếp theo khả năng)

1. **Giá trị key gửi lúc 09:34 không phải key hợp lệ**, gồm các trường hợp:
   - shell còn `export` một key cũ hoặc khác;
   - giá trị dán vào ô nhập có nháy hoặc ký tự lạ (client gửi nguyên văn, có test);
   - dán nhầm key khác.

   Việc `.env` bị sửa 2 phút sau run 401 phù hợp với tình huống anh/chị đã đổi hoặc chỉnh key ngay sau đó.
2. **Trạng thái key phía Vietmap**: key bị thu hồi hoặc tạo lại sau 02:57, hết hạn, bị giới hạn IP/domain/referrer, chưa bật dịch vụ Autocomplete V4, hoặc tài khoản bị khóa/hết hạn mức. Một số nhà cung cấp trả 401 cho cả trường hợp hết quota. Cần xem console.
3. **Code**: đã loại trừ ở mức offline (mục 4–8).

## Phát hiện phụ (quan trọng)

- **Đã sửa — wrapper hiển thị metrics cũ như kết quả mới.** Wrapper in `$OUT/metrics.json` sau mọi lần chạy. Lần chạy bị chặn không ghi metrics, nên wrapper in lại metrics 401 cũ. Nay wrapper so SHA trước/sau và báo "No new metrics … from an EARLIER run".
- **CHƯA sửa (ngoài phạm vi PR-06H, cần duyệt) — evaluator chấm lỗi provider là đúng.** 4 ca 401 (`API_ERROR`) được chấm 3 `correct_clarification` và 1 `correct_rejection` (cli-building_floor là `retrieval_miss`). Lý do: hỏi lại hoặc không resolve được coi là "đúng" với ca CLARIFY/NOT_FOUND.
  - `metrics.json` của run 401 vì vậy hiển thị 4 "đúng" **giả**. **Không được trích dẫn các số đó.**
  - Đề xuất sửa: ca có `tool_status=API_ERROR` hoặc sự kiện provider không phải 200 → outcome `provider_error`, loại khỏi mẫu số.
  - Cần sửa **trước** run exploratory chấm điểm tiếp theo.
