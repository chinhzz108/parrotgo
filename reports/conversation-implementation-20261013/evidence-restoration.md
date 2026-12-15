# Phục hồi bằng chứng probe

Probe tạm của đợt phân tích có đường dẫn cố định và đã bị chạy lại sau sửa core. Đầu vào, câu trả lời và cập nhật slot gốc của chín lượt được phục hồi từ output tool trong phiên, không tái tạo giả metadata QA/action. Metadata bổ sung của JSON gốc không còn bản sao để phục hồi. Bản probe bị ghi nhầm được giữ tại core-first-probe.json; mọi kết quả tiếp theo được ghi riêng vào thư mục đợt triển khai.
