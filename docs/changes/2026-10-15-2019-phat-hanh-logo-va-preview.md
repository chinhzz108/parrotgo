# Phát hành logo tab và ảnh chia sẻ

Thời điểm: 2026-10-15 20:19, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng yêu cầu commit và push bản sửa favicon/preview lên main để VPS cập nhật qua CI và poller hiện có.

## Hành vi trước và sau

Bản sửa trước đó chỉ nằm trong working tree. Chuẩn bị commit toàn bộ HTML, ảnh, test, tài liệu và báo cáo liên quan để push main; không đưa thư mục outputs có sẵn vào commit.

## File/module đã thay đổi

Phạm vi phát hành theo báo cáo `2026-10-15-2016-bo-sung-favicon-va-anh-chia-se.md`. Sửa thêm `tests/test_public_ui.py` để đọc PNG header bằng struct chuẩn, không phụ thuộc Pillow ngoài requirements; chỉnh căn lề head dashboard. Thêm báo cáo phát hành này và bằng chứng test mới.

## Quyết định kỹ thuật và lý do

Dùng pipeline GitHub Actions → GHCR deploy-main → VPS polling như runbook. Không thay hạ tầng, không ép push. Kiểm tra remote main trước commit. Không thêm dependency chỉ để kiểm tra ảnh tĩnh.

## Kiểm thử

Môi trường offline: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH và ADMISSION_DB_PATH riêng trong `.tmp/share-branding/`.

`.venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/share-branding/pytest-push --junitxml=reports/share-branding-push-20261015.xml`: 3 đạt, 0 lỗi, 2.18 giây. Remote fetch thành công; không có commit lệch giữa HEAD và origin/main trước commit. Diff whitespace và validator báo cáo được kiểm tra trước commit. Toàn suite do workflow phát hành chạy; chưa có kết quả CI hoặc xác nhận VPS trong báo cáo tại thời điểm chuẩn bị commit.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay API, DB, provider, cấu hình VPS hoặc workflow. Chỉ phát hành bản sửa asset/metadata đã kiểm tra. Không đưa outputs chưa theo dõi của người dùng vào commit.

## Hạn chế còn lại và cách hoàn tác

Push thành công không chứng minh VPS đã nhận image; cần CI build/promote thành công và poller hoàn tất. Chưa nghiệm thu Zalo live. Nếu cần hoàn tác, revert commit phát hành bằng commit mới rồi push theo yêu cầu; không force push hoặc rollback DB.
