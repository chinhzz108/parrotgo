# Sửa xác nhận điểm đến và liên kết giới thiệu

Thời điểm: 15/10/2026 19:24, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Sửa câu “Ừ đúng rồi” bị hiểu thành địa điểm mới khi khách đồng ý với điểm đến đã đề xuất; chuyển liên kết “Tìm hiểu về ParrotGo” sang https://c4-app-t016.parrotgo.me.

## Hành vi trước và sau

Trước đây regex nhận “ừ” và “đúng rồi” riêng lẻ nhưng không nhận câu ghép “ừ đúng rồi”; nhánh địa chỉ theo focus có thể nhận cả câu làm dữ liệu bổ sung rồi tra lại. Nay nhận phần dẫn dạ/ừ/vâng, kể cả dấu phẩy, trong các nhánh xác nhận, gợi ý và bộ lọc địa chỉ. Giữ địa điểm cũ khi khách đồng ý; không phát sinh cập nhật địa chỉ hoặc tra bản đồ. Bộ nhận acknowledgment khi chưa trình bày câu hỏi cũng nhận biến thể này. Footer trang gọi trỏ trực tiếp domain giới thiệu được yêu cầu.

## File/module đã thay đổi

- `src/services/address_dialogue.py`, `fast_extract.py`: nhận xác nhận theo focus và fast path.
- `src/services/nlu/rules.py`, `mock.py`: loại xác nhận khỏi dữ liệu địa chỉ, đồng bộ parser mock.
- `src/services/booking_suggestions.py`, `utterance.py`: đồng bộ xác nhận gợi ý và acknowledgment.
- `src/web/static/index.html`: liên kết giới thiệu.
- `tests/test_booking_suggestions.py`, `test_latency_optimization.py`, `test_public_ui.py`: hồi quy giữ điểm đến, không gọi provider/map, câu có thêm ý/phủ định/câu hỏi và liên kết.

## Quyết định kỹ thuật và lý do

Mở rộng phần dẫn của regex khớp toàn câu, giữ nguyên thứ tự xử lý và reducer. Không nhận câu có yêu cầu đổi điểm đến kèm theo bằng fast path xác nhận. Không bỏ delivery/revision/commit guard; không thay cấu hình provider để che lỗi.

## Kiểm thử

Môi trường trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH=E:/ParrotGo/.tmp/confirmation-fix/bookings.sqlite3`, `ADMISSION_DB_PATH=E:/ParrotGo/.tmp/confirmation-fix/admission.sqlite3`.

Lần chạy nhóm ban đầu: `.venv/Scripts/python.exe -m pytest tests/test_booking_suggestions.py tests/test_latency_optimization.py tests/test_conversation_experience.py tests/test_voice_controller.py tests/test_nlu_recovery.py tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/confirmation-fix/targeted --junitxml=reports/confirmation-fix-targeted.xml`: 143 đạt, 12 lỗi setup do chưa tạo thư mục cha basetemp. Không có lỗi assertion; đã tạo thư mục cha và chạy toàn suite lại.

Lần cuối: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/confirmation-fix/full --junitxml=reports/confirmation-fix-full.xml`: **518 đạt, 0 lỗi, 2 cảnh báo deprecation SDK/Chroma**, 123,46 giây. Có 16 ca hồi quy mới cho bốn câu xác nhận, hai mode mock/groq dùng provider mock và fast path bật/tắt; kiểm tra không gọi map/provider, địa chỉ không đổi và được xác nhận. Bằng chứng: `reports/confirmation-fix-full.xml`. `git diff --check` đạt; cảnh báo Git chuẩn hóa LF/CRLF không phải lỗi nội dung. Chưa gọi provider/audio live hoặc triển khai VPS vì tác vụ sửa mã nguồn không yêu cầu triển khai.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, seed, cấu hình provider, import tương thích hoặc lệnh chạy. Chỉ đổi href trên trang gọi sang domain được chỉ định. Giữ nguyên các file chưa theo dõi và bằng chứng có sẵn của người dùng. Chưa commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Kiểm thử offline không chứng minh STT/audio thật nhận đúng câu; website đang triển khai chưa nhận thay đổi cho đến khi phát hành. Hoàn tác riêng các hunk regex, href và test trong tác vụ; không reset repo hoặc sửa báo cáo lịch sử. Không cần migration dữ liệu.
