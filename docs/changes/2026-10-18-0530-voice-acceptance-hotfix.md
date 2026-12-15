# Voice acceptance hotfix P0/P1

## Yêu cầu và mục tiêu

Khắc phục P0: giữ job voice sống trong khi turn hiện tại vẫn đang tạo audio terminal sau khi booking đã commit. Khắc phục P1: không gắn nhãn `out_of_area` chỉ vì địa chỉ thiếu thành phố, đồng thời giữ yêu cầu bằng chứng và xác nhận địa chỉ.

## Hành vi trước và sau

P0 giữ cửa sổ chờ bounded khi terminal TTS còn đang xử lý; timeout đóng call vẫn là giới hạn cho trạng thái không còn xử lý. P1 tìm kiếm nationwide khi thiếu thành phố và có regression cho `54 Nguyễn Chí Thanh`; resolver dùng chung không hard-code Hà Nội. Địa chỉ nhiều tỉnh hoặc ngoài pilot không tự động được chấp nhận.

## File/module đã thay đổi

- `src/services/voice_controller.py`: gia hạn cửa sổ chờ bounded khi terminal TTS còn đang được xử lý.
- `tests/test_voice_acceptance_hotfix.py`: regression cho delayed terminal audio và địa chỉ thiếu thành phố.

## Quyết định kỹ thuật và lý do

Giữ timeout bounded và không dùng sleep tùy ý làm cơ chế chính. Resolver tiếp tục yêu cầu candidate có bằng chứng và xác nhận người dùng; không thêm hard-code Hà Nội vào logic dùng chung. Booking idempotency và `dispatch_status` không thay đổi.

## Kiểm thử

- Image immutable `ghcr.io/nvuoc/parrotgo@sha256:49074773ca0d0c98fbce1f81043ae458a7434619b61c75d371630cbc530c03e8`, mock/offline, network disabled: `27 passed` cho hotfix + booking/address regression.
- Các test LiveKit sâu hơn không hoàn tất trong Docker amd64 emulation vì LiveKit local-inference native extension gây `Illegal instruction`; không coi đó là PASS.
- `git diff --check`: PASS.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay đổi schema, booking idempotency hoặc `dispatch_status`. Không gọi Azure, LiveKit Cloud, Vietmap hoặc provider khác. Playback được chứng minh bằng fake session events; chưa chứng minh audio tới tai người dùng thật.

## Hạn chế còn lại và cách hoàn tác

Chưa có bằng chứng client nghe audio thật. Hoàn tác phần P0 bằng cách bỏ block giới hạn bounded trong `wait_for_terminal_playout`; không thay đổi database hay dữ liệu booking.
