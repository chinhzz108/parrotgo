# Quy trình báo cáo thay đổi

Đọc [hướng dẫn agent](../AGENTS.md). Mỗi tác vụ thay đổi có báo cáo mới theo [mẫu](changes/TEMPLATE.md); kể cả sửa tài liệu hoặc cấu hình. Tên dùng giờ Việt Nam: `YYYY-MM-DD-HHMM-ten-tac-vu.md`, slug ASCII chữ thường/số/gạch nối; trùng tên thêm hậu tố số.

## Cách làm

1. Ghi trạng thái nền và kết quả kiểm thử trước thay đổi đáng kể.
2. Thực hiện tác vụ, kiểm thử phù hợp, cập nhật tài liệu liên quan.
3. Tạo báo cáo mô tả kết quả cuối; điền đủ bảy mục, bỏ placeholder. “Chưa chạy vì …” là thông tin hợp lệ; không ghi kết quả giả.
4. Đưa báo cáo cùng thay đổi code trong commit/PR. Mẫu PR có chỗ liên kết báo cáo.

Không sửa báo cáo cũ để thay báo cáo mới. Không cần một index phải cập nhật sau mỗi tác vụ. Giữ bằng chứng cần thiết ở `reports/` và artifact bàn giao ở `outputs/`; `.tmp/` chứa file tạm không được giữ lâu dài.

## Kiểm tra tự động

```powershell
python scripts/check_change_reports.py --base BASE_SHA
python scripts/check_change_reports.py --base BASE_SHA --head HEAD_SHA
python -m pytest tests/test_change_reports.py -q
```

Script chỉ dùng thư viện chuẩn và Git, không cần dependency ứng dụng. Nó kiểm tra **commit**, không kiểm tra working tree. Base thông thường được quy về merge-base với head; SHA toàn số 0/chuỗi rỗng so sánh từ cây Git rỗng cho push đầu tiên.

- Thay đổi ngoài artifact cần ít nhất một báo cáo có trạng thái Git `A` mới.
- Sửa/đổi tên báo cáo cũ không thay thế việc thêm báo cáo mới. Reviewer phải kiểm tra báo cáo mới thực sự mô tả tác vụ thay vì sao chép nội dung cũ.
- Báo cáo mới hoặc sửa báo cáo được kiểm tra tên, ngày/giờ, bảy mục và nội dung, kể cả PR chỉ gồm báo cáo.
- Mẫu `TEMPLATE.md` không phải báo cáo. Sửa mẫu vẫn cần báo cáo mới.
- Chỉ thay đổi dưới `outputs/`/`reports/` được miễn; rename code sang artifact vẫn tính đường dẫn nguồn và cần báo cáo.
- Thiếu base/lịch sử Git hợp lệ hoặc không đọc được dữ liệu → thất bại rõ ràng, không âm thầm bỏ kiểm tra.

Workflow `Change reports` chạy trên mọi PR và push vào `main`/`master`, checkout đầy đủ, token quyền đọc và không giữ credential. PR dùng base SHA; push dùng SHA trước push. Workflow không dùng `pull_request_target`.

**Maintainer cần đặt `change-reports` thành required check trong branch protection/ruleset để chặn merge.** Repo chỉ bổ sung workflow, không tự thay đổi cấu hình GitHub. Check không chặn commit local và không chứng minh báo cáo đúng; reviewer phải đối chiếu diff, kiểm thử và nội dung.

## Giới hạn và hoàn tác

CI chấp nhận báo cáo chung cho một PR nhiều commit; không yêu cầu báo cáo cho từng lần save. Nếu chia tác vụ thành các đợt NLU/maps/Web, mỗi đợt vẫn viết báo cáo riêng để giữ ngữ cảnh.

Validator nhận diện placeholder phổ biến và mục trống, không đánh giá ngữ nghĩa hoặc độ đầy đủ nghiệp vụ. Không dùng báo cáo làm nguồn thay thế code/test. Hoàn tác code bằng revert thay đổi liên quan; ghi báo cáo mới giải thích hoàn tác, giữ báo cáo trước để truy vết.
