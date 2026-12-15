# Loại bỏ 2 nút lựa chọn khôi phục cuốc chèn lệch trong giao diện thoại

Thời điểm: 2026-10-16 15:30 (UTC+7). Tên file: `2026-10-16-1530-remove-raw-resume-choice-buttons.md`.

## Yêu cầu và mục tiêu

- Người dùng phát hiện giao diện cuộc gọi Web xuất hiện 2 nút không định dạng (`Tiếp tục yêu cầu trước`, `Đặt mới`) bị đẩy lệch vị trí bên dưới nút "Loa ngoài".
- Yêu cầu loại bỏ 2 nút này khỏi giao diện, đồng thời giải thích rõ nguyên nhân xuất hiện và cơ chế nhận diện/hỏi lại địa chỉ cũ của hệ thống.

## Hành vi trước và sau

- **Trước thay đổi**: Khi sự kiện `resume_offer` được gửi từ server (khi người dùng có yêu cầu đặt xe trước đó chưa hoàn tất), file `src/web/static/js/app.js` tự động tạo một thẻ `div#resume-choice` chứa 2 thẻ `<button>` trần và chèn trực tiếp vào phần tử cha của nút Loa ngoài (`els.btnSpeakerToggle.parentElement`). Do không có CSS căn chỉnh và đặt sai vị trí trong thanh điều khiển cuộc gọi (`.action-item`), 2 nút bị lòi ra ngoài gây vỡ layout và xấu giao diện.
- **Sau thay đổi**: Khi nhận sự kiện `resume_offer`, client không tự động chèn 2 nút trần này vào thanh điều khiển nữa. Người dùng vẫn tương tác tự nhiên và đầy đủ qua giọng nói (*"Tiếp tục"* / *"Đặt mới"*) hoặc qua khung nhập văn bản đã có sẵn.

## File/module đã thay đổi

- `src/web/static/js/app.js`: Xóa bỏ đoạn mã tạo DOM động và chèn thẻ `div#resume-choice` vào `els.btnSpeakerToggle.parentElement` khi xử lý sự kiện `resume_offer`.

## Quyết định kỹ thuật và lý do

- Loại bỏ hoàn toàn DOM chèn lệch thay vì cố gắng style tạm bợ, vì giao diện cuộc gọi thoại ParrotGo ưu tiên trải nghiệm voice-first và đã có sẵn form nhập liệu ("Nhập nội dung") cùng bot hướng dẫn bằng giọng nói.
- Giữ nguyên cơ chế xóa an toàn `#resume-choice` khi bắt đầu/kết thúc cuộc gọi để đảm bảo tính tương thích ngược với các test hiện có (`test_customer_account.cjs`).

## Kiểm thử

- Chạy `node tests/test_customer_account.cjs`: Đạt 10/10 nhóm kiểm thử (bao gồm offline UI, guest, logout guard...).
- Chạy `pytest tests/test_public_ui.py tests/test_web_contract.py`: Đạt 8/8 test passed.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không thay đổi schema database, API backend, LiveKit room protocol hay cấu hình hệ thống.
- Giao diện web sạch sẽ, chuẩn hóa hiển thị các nút điều khiển cuộc gọi thoại.

## Hạn chế còn lại và cách hoàn tác

- Nếu sau này muốn cung cấp nút bấm UI cho việc chọn tiếp tục / đặt mới, cần thiết kế một modal/bottom sheet có CSS chuẩn chỉn trong conversation container thay vì chèn vào `.action-item`.
- Hoàn tác: `git checkout HEAD -- src/web/static/js/app.js`.
