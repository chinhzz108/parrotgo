# Tích hợp AddressBridge Hà Nội vào backend

Thời điểm: 2026-10-15 15:23 (UTC+7). Tên file: `2026-10-15-1523-tich-hop-addressbridge-ha-noi.md`.

## Yêu cầu và mục tiêu

Đưa phần dữ liệu và code xử lý địa chỉ Hà Nội trước/sau sắp xếp vào backend ParrotGo để nhóm backend có thể gọi độc lập. Chỉ bàn giao code, dữ liệu runtime, kiểm thử và tài liệu kỹ thuật; không đưa giao diện demo, AI-log, workbook, báo cáo đánh giá hoặc key môi trường vào repository.

## Hành vi trước và sau

Trước thay đổi, backend chưa có snapshot 526 đơn vị cấp xã cũ, 126 đơn vị cấp xã hiện nay hoặc crosswalk 795 quan hệ. Sau thay đổi, `resolve_hanoi_address()` nhận địa chỉ tiếng Việt, nhận diện đơn vị cũ/mới và trả tập ứng viên hiện nay cùng quan hệ từng cặp, điều khoản và trạng thái xác minh. Quan hệ chuyển một phần vẫn giữ nhiều ứng viên; kết quả không tự xác nhận số nhà hoặc tọa độ.

## File/module đã thay đổi

- `src/addressbridge/`: parser, phân loại thời kỳ, truy xuất crosswalk, RAG bằng mã chính xác, tìm đường/POI và VietMap adapter.
- `src/services/addressbridge.py`: facade ổn định để backend gọi mà chưa nối vào graph/booking.
- `data/processed/`: bốn CSV runtime cho đơn vị cũ, đơn vị hiện nay và quan hệ hành chính.
- `data/evaluation/legal_evidence_packets.csv`, `data/raw/official/1656-nq.html.txt`, `data/addressbridge_source_manifest.json`: con trỏ bằng chứng và provenance cần cho runtime/review.
- `tests/test_addressbridge_*.py`: kiểm thử parser, quan hệ cũ-mới, ambiguity, RAG, POI và provider mock.
- `docs/ADDRESSBRIDGE.md`, `pyproject.toml`: hướng dẫn gọi và đóng gói JSON của module.

## Quyết định kỹ thuật và lý do

Module nằm dưới package `src.addressbridge` để phù hợp layout hiện tại. Facade chỉ trả candidate, không sửa state reducer và không ghi booking. VietMap mặc định tắt; khi bật chỉ là tín hiệu ứng viên. Dữ liệu giữ mã cũ/mới theo snapshot riêng và không suy ra kế thừa từ mã trùng nhau.

## Kiểm thử

- `python3 -m pytest -q tests/test_addressbridge_*.py`: **63 passed**.
- Kiểm tra dữ liệu: **526/526** mã cũ duy nhất, **30** quận/huyện/thị xã cũ, **126/126** mã mới duy nhất, **795/795** mapping ID duy nhất, **0** tham chiếu mã cũ/mới không tồn tại, **0** quan hệ được gắn xác minh house-level.
- Toàn suite trong Python hệ thống: **481 passed, 6 failed, 22 errors**. Các lỗi ngoài AddressBridge tái hiện trên commit nền hoặc do môi trường thiếu `google.genai`/`chromadb`; test OpenAPI nền cũng fail trên checkout sạch. Không sửa hoặc skip các test nền.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, Voice Agent, LiveKit, LangGraph, dashboard hoặc schema booking. Backend có thể import `from src.services.addressbridge import resolve_hanoi_address`. Live VietMap chỉ chạy khi caller truyền `use_vietmap=True` và server có `VIETMAP_API_KEY`; key không nằm trong Git.

## Hạn chế còn lại và cách hoàn tác

Phạm vi dữ liệu hiện chỉ là Hà Nội và candidate-only; chưa xác minh vị trí đến số nhà. Một quan hệ pháp lý đúng không đồng nghĩa một địa chỉ vật lý đã được định vị. Có thể hoàn tác riêng commit tích hợp này mà không cần migration database vì thay đổi chỉ thêm module/dữ liệu và một dòng package-data.
