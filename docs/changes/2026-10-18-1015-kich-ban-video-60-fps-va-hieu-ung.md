# Cập nhật kịch bản video 60 fps và đề xuất hiệu ứng

Thời điểm: 18/10/2026 10:15, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Chuyển thông số kịch bản sang 60 fps, bổ sung hiệu ứng mượt và đẹp nhưng vẫn giúp người xem hiểu nội dung.

## Hành vi trước và sau

Kịch bản trước dùng Full HD 30 fps và hướng dẫn dựng chung. Sau cập nhật dùng Full HD 60 fps, 27.000 frame cho 7 phút 30 giây; có đề xuất hiệu ứng theo chín cảnh, bảng nhịp chuyển động, hướng dẫn chèn demo và bảng timeline frame. Giữ lời dẫn và thời lượng dự kiến.

## File/module đã thay đổi

- [Kịch bản](../../outputs/parrotgo-video/kich-ban-video-parrotgo.md): cập nhật thông số và bổ sung chỉ dẫn mỹ thuật, chuyển động, nguồn demo và timeline.
- Báo cáo mới này ghi nhận tác vụ; không sửa báo cáo lịch sử.

## Quyết định kỹ thuật và lý do

Ưu tiên chuyển động hướng sự chú ý vào nội dung: tô sáng cụm từ và thẻ dữ liệu, cập nhật giờ, sơ đồ sáng theo lời dẫn. Định nghĩa frame kết thúc loại trừ để các cảnh nối tiếp rõ ràng. Phân biệt nguồn quay 30 fps với timeline 60 fps và demo thực tế với đồ họa minh họa.

## Kiểm thử

Kiểm tra bằng `.venv/Scripts/python.exe -c`: đủ chín cảnh, cấu hình 60 fps, không còn cấu hình Full HD 30 fps, timeline nối tiếp với thời lượng từng cảnh đúng và kết thúc ở frame 27.000, nội dung đọc UTF-8, không có khoảng trắng cuối dòng, đường dẫn artifact tồn tại và `validate_report` không lỗi. Tất cả kiểm tra đạt. Rà bản vá: chỉ thay thông số dựng và bổ sung hướng dẫn, giữ lời dẫn. `git diff --check` trả mã 0, chỉ cảnh báo LF/CRLF tại landing.html thuộc thay đổi có sẵn. Không chạy suite ứng dụng hoặc render video vì tác vụ chỉ cập nhật Markdown, chưa có triển khai Remotion.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay runtime, API, database, provider hoặc dependency. Chỉ thay artifact Markdown và thêm báo cáo. Bảo toàn các thay đổi khác đang có; không commit hoặc push.

## Hạn chế còn lại và cách hoàn tác

Hiệu ứng là đề xuất dựng, chưa được triển khai hoặc nghiệm thu bằng video. Thời lượng cần điều chỉnh sau thu âm. Hoàn tác riêng phần thông số 60 fps và phần hướng dẫn hiệu ứng của kịch bản, đồng thời xóa báo cáo mới nếu hủy toàn bộ tác vụ.
