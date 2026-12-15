# Bổ sung bộ tài liệu thông số, kỹ thuật, kiến trúc và tính năng

Thời điểm: 15/10/2026 15:52 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Bổ sung bộ tài liệu thông số, kỹ thuật, kiến trúc và tính năng mô tả hiện trạng ParrotGo.

## Hành vi trước và sau

Trước: repo chưa có bốn tài liệu tổng hợp dưới đây. Sau: có bộ tài liệu Markdown mô tả hiện trạng; hành vi runtime không đổi.

## File/module đã thay đổi

Tạo bộ tài liệu Markdown mô tả hiện trạng ParrotGo:

- `docs/PRODUCT_FEATURES.md`: mục tiêu, phạm vi nghiệp vụ, các bề mặt sử dụng, tính năng hội thoại/voice/địa chỉ/operator và giới hạn.
- `docs/TECHNICAL_SPEC.md`: công nghệ, biến cấu hình, HTTP contract, state, SQLite, quy tắc an toàn dữ liệu và kiểm thử.
- `docs/ARCHITECTURE_REFERENCE.md`: sơ đồ Mermaid và các luồng Web, voice, provider, RAG, dashboard.
- `docs/README.md`: mục lục và nguyên tắc đọc.

## Quyết định kỹ thuật và lý do

Nội dung được đối chiếu với `AGENTS.md`, `docs/REPO_GUIDE.md`, `docs/ARCHITECTURE.md`, `src/config.py`, `src/core/state.py`, router Web và schema SQLite. Các phần mock/demo/chưa tích hợp dispatch được gắn nhãn rõ; không thêm key, dữ liệu cá nhân hoặc claim runtime mới.

## Kiểm thử

- Đã kiểm tra `git status --short` trước khi sửa: worktree sạch.
- Đã rà soát liên kết Markdown nội bộ trong bộ tài liệu mới bằng kiểm tra tồn tại file.
- Chưa chạy toàn bộ pytest vì tác vụ chỉ tạo tài liệu; tài liệu không được dùng để tuyên bố runtime/provider đã đạt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay đổi code, API, schema, cấu hình hoặc lệnh chạy.

## Hạn chế còn lại và cách hoàn tác

Chưa chạy toàn bộ pytest (xem mục Kiểm thử); tài liệu không dùng để tuyên bố runtime/provider đã đạt. Hoàn tác bằng cách xóa bốn tài liệu mới và báo cáo này nếu cần.
