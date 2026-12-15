# PR-08D — Nguồn gốc dữ liệu `parrotgo_data_user/`

Chỉ đọc metadata, tên cột và **số đếm** do script tính. Báo cáo này không chép giá trị ô, tên, số điện thoại hay nội dung hội thoại. Không xóa, không sửa file.

## 1. Metadata

- Thêm bởi commit main `ac55fc4` (2026-10-16, "sửa lỗi file nặng"); có trên `origin/main`.
- Có 7 file CSV, đều được track.
- Không có code nào trong `src/`, `scripts/`, `tests/` hay `deploy/` đọc thư mục này. Chỉ có `docs/` nhắc tới.

| File | Kích thước | Số dòng | Cột |
|---|---|---|---|
| `audit.csv` | 83 KB | 260 | id, call_id, session_id, turn_index, rule_triggered, action_selected, decision_json, latency_ms, created_at |
| `booking_audit.csv` | 85 B | 0 | id, call_id, booking_id, action, before_json, after_json, reason, actor_email, created_at |
| `bookings.csv` | 20 KB | 7 | call_id, booking_id, session_id, account_id, **contact_phone**, **customer_name**, vehicle_type, pickup_time, **slots_json**, booking_revision, status, dispatch_status, created_at |
| `calls.csv` | 207 KB | 90 | call_id, session_id, **account_id**, lifecycle, booking_status, **snapshot_json**, outcome, **owner_email**, owner_device, version, …, draft_json, request_status, request_reason, wait/callback_deadline |
| `text_messages.csv` | 7 KB | 33 | message_id, call_id, room_name, speaker, actor, **text**, created_at, dispatched_at, error |
| `transcript_gaps.csv` | 4 KB | 23 | id, call_id, room_name, track_id, started_at, ended_at, reason |
| `transcripts.csv` | 249 KB | 1127 | id, call_id, room_name, item_id, speaker, track_id, **text**, is_final, occurred_at, updated_at |

## 2. Dấu hiệu (chỉ là số đếm)

| File | Số điện thoại dạng VN (khác nhau) | Trong đó số test đã biết | Email | Từ đánh dấu synthetic/test/demo/mock |
|---|---|---|---|---|
| `bookings.csv` | 5 | 1 | 0 | 0 |
| `calls.csv` | 14 | 2 | 0 | 0 |
| `transcripts.csv` | 1 | 0 | 0 | 1 |
| còn lại | 0 | 0 | 0 | 0 |

- Báo cáo thay đổi của main `docs/changes/2026-10-16-1336-push-ma-nguon-main.md` gọi thư mục này là "**dữ liệu khách**" và ghi rõ ý định **loại** nó khỏi push. Tuy vậy commit `ac55fc4` vẫn track nó.
- `docs/TEXT_ROBUSTNESS.md` ghi: "Profile live không gửi dữ liệu từ `parrotgo_data_user`".

## 3. Phân loại

| File | Phân loại | Lý do |
|---|---|---|
| `bookings.csv`, `calls.csv`, `transcripts.csv`, `text_messages.csv` | **potentially real** | Có tên khách, số điện thoại không phải số test, `account_id`, lời thoại/tin nhắn; chính main gọi là dữ liệu khách |
| `audit.csv` | potentially real (mức thấp) | `decision_json` có thể chứa nội dung lượt thoại; không có số điện thoại |
| `transcript_gaps.csv` | unknown, rủi ro thấp | Chỉ có ID và thời gian |
| `booking_audit.csv` | unknown | Rỗng (chỉ có header) |

Không file nào có dấu hiệu là synthetic hay sample.

## 4. Đường đi vào artifact

- `Dockerfile` dùng `COPY . /app`, nhưng `.dockerignore` của main **không** loại thư mục này. Vì vậy image GHCR từ `docker-publish.yml` (push lên main hoặc tag) **sẽ chứa** dữ liệu.
- **Đã sửa trong sandbox (PR-08D):** thêm `parrotgo_data_user/` vào `.dockerignore`. Thay đổi tối thiểu, không xóa hay sửa dữ liệu. Có test `test_customer_data_export_is_excluded_from_the_image`.
- **Chưa xử lý:** dữ liệu vẫn nằm trong lịch sử Git của `origin/main`, và nằm trong mọi clone hay CI checkout.

## 5. Phương án xử lý (chủ dự án quyết định)

| # | Phương án | Ưu | Nhược |
|---|---|---|---|
| A | Giữ track, chỉ loại khỏi image (đã làm) | Không đụng lịch sử | Dữ liệu vẫn có trong repo và mọi clone |
| B | Commit mới bỏ track (`git rm --cached`), chuyển dữ liệu sang kho nội bộ có kiểm soát truy cập, thêm `.gitignore` | Không còn trong HEAD | Vẫn còn trong lịch sử |
| C | B + viết lại lịch sử (`git filter-repo`) trên remote, force-push có phối hợp | Xóa hẳn khỏi lịch sử | Phá vỡ mọi clone/PR; cần phối hợp với đội main và chủ remote |
| D | Thay bằng bộ ẩn danh/synthetic cùng schema để phục vụ phân tích lỗi | Giữ giá trị phân tích | Tốn công tạo dữ liệu |

**Đề xuất:**
1. Làm A ngay (đã làm).
2. Làm B + D trong một PR riêng do đội main sở hữu.
3. Cân nhắc C nếu repo không private, hoặc nếu chính sách dữ liệu yêu cầu.
4. Bất kể chọn phương án nào: xác định người có trách nhiệm, căn cứ thu thập và thời hạn lưu trữ.

**Lưu ý:** việc xóa dữ liệu main đang track nằm ngoài phạm vi phiên này và **không** được thực hiện.
