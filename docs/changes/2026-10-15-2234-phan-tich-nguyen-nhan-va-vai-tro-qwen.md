# Phân tích nguyên nhân và vai trò Qwen

Thời điểm: 15/10/2026 22:34, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Phân tích nguyên nhân các lỗi cuộc gọi, xác định có thể quy cho Qwen hay không; không sửa ứng dụng hoặc gọi live.

## Hành vi trước và sau

Bổ sung phân tích nguyên nhân theo lớp và kiểm tra tái hiện offline. Chứng minh một số đường lỗi xuất hiện trước model; không kết luận Qwen là nguyên nhân chính khi thiếu trace lịch sử.

## File/module đã thay đổi

- [Báo cáo nguyên nhân](../../outputs/call-analysis-20261015/root-causes.md).
- reports/call-causes-probe-20261015.py: fixture tổng hợp và kiểm tra quan sát.
- reports/call-causes-offline-20261015.json: kết quả 11 kiểm tra.
- Báo cáo mới này; không sửa báo cáo cũ hay source.

## Quyết định kỹ thuật và lý do

Đối chiếu source với snapshot/audit, dùng mock và fixture tổng hợp, phân biệt nguyên nhân tái hiện được với giả thuyết lịch sử. Không đọc hoặc công bố key/.env, không chép transcript/PII. Default model trong source không được coi là bằng chứng model vận hành theo lượt.

## Kiểm thử

Lệnh PowerShell: đặt PYTHONPATH về repo, chạy .venv/Scripts/python.exe -X utf8 reports/call-causes-probe-20261015.py. Script đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, DB riêng trước import; ca định tuyến live đổi mode groq với provider/configuration mock, không gọi mạng. Kết quả cuối 11 quan sát đạt, 0 lỗi; không phải toàn suite và không phải kiểm tra chất lượng Qwen. Ban đầu chạy file .tmp thiếu PYTHONPATH, đã sửa lệnh; một giả thuyết giữ tỉnh với dạng raw có tiền tố thành phố không tái hiện, đã giới hạn kết luận và dùng fixture khác để chứng minh đường lỗi có điều kiện. Chưa chạy pytest/live hoặc A/B model vì không sửa logic và chưa được yêu cầu gọi dịch vụ thật. Kiểm tra report/links/hash nguồn/diff trước bàn giao.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API/schema/provider config, ứng dụng hay CSV nguồn. Thay đổi settings trong script chỉ tồn tại trong process kiểm tra. Giữ thay đổi người dùng và các artifact cũ, chưa commit/push.

## Hạn chế còn lại và cách hoàn tác

Thiếu model_id, route và JSON thô theo lượt, audio/ACK trace và phiên bản triển khai; chưa quy trách nhiệm từng lượt cho Qwen. Xóa riêng báo cáo/artifact mới của tác vụ này để hoàn tác, không xóa báo cáo phân tích trước hoặc nguồn.
