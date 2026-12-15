# Lưu kịch bản video giới thiệu ParrotGo

Thời điểm: 18/10/2026 10:11, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Lưu kịch bản video đã thống nhất trong hội thoại thành Markdown để người dùng chỉnh sửa và chuẩn bị dựng video.

## Hành vi trước và sau

Trước tác vụ, kịch bản chỉ nằm trong hội thoại. Sau tác vụ, có file độc lập gồm chín cảnh, lời dẫn, hình ảnh, chữ trên màn hình, bốn đoạn demo tổng 70 giây và định hướng dựng bằng Remotion. Thời lượng mục tiêu là 7 phút 30 giây trong phạm vi yêu cầu 5–10 phút.

## File/module đã thay đổi

- [Kịch bản video](../../outputs/parrotgo-video/kich-ban-video-parrotgo.md): lưu nội dung đã thống nhất, tổ chức thành các mục để sử dụng khi thu âm và dựng.
- Báo cáo mới này ghi nhận việc bàn giao artifact.

## Quyết định kỹ thuật và lý do

Dùng Markdown UTF-8 trong outputs, giữ lời dẫn và tình huống demo đã đề xuất. Phân biệt ghi nhận booking trong MVP với tích hợp điều phối trong tương lai. Không dựng video hoặc thêm dependency ở tác vụ lưu file này.

## Kiểm thử

Kiểm tra bằng `.venv/Scripts/python.exe -c`: đọc UTF-8, đủ chín cảnh và bốn mốc demo, đủ phần định hướng Remotion, đường dẫn kịch bản tồn tại; `validate_report` trả về không lỗi. Tất cả kiểm tra đạt. `git diff --check` trả mã 0, chỉ cảnh báo LF/CRLF tại landing.html thuộc thay đổi có sẵn. Hai file mới được kiểm tra nội dung trực tiếp bằng Python vì chưa được Git theo dõi. Không chạy suite ứng dụng vì chỉ thêm tài liệu Markdown, không sửa code hoặc chạy provider.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ thêm kịch bản và báo cáo; không thay API, schema, dữ liệu seed, cấu hình hoặc lệnh chạy. Bảo toàn thay đổi có sẵn. Không sử dụng thông tin khách thật, không commit hoặc push.

## Hạn chế còn lại và cách hoàn tác

Mốc thời gian là dự kiến, cần đo lại sau khi thu lời dẫn. Demo chưa được quay trong tác vụ này; phản hồi bot và trạng thái phải khớp bản quay thực tế. Hoàn tác bằng cách xóa riêng file kịch bản và báo cáo mới này.
