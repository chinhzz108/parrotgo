# Sắp xếp khối từ trái và bỏ mũi tên kết thúc

Thời điểm: 18/10/2026 07:26, Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Đặt khối đầu tiên bên trái và bỏ mũi tên trả kết quả ở cuối sơ đồ landing.

## Hành vi trước và sau

Trước: khối 01 ở trên phải, khối 06 dưới trái có SVG nối về lời bot. Sau: cả năm cảnh bắt đầu trên trái, đi phải → xuống → trái → xuống → phải; không còn SVG nối về hội thoại hoặc dấu mũi tên trong dòng kết quả. Giữ hoạt ảnh giữa các bước và thời điểm xuất hiện lời bot.

## File/module đã thay đổi

- `src/web/static/landing.html`: đảo vị trí khối, đường nối và đầu mũi tên giữa bước; bỏ SVG cuối; asset version `20261018_leftflow_v8`.
- `src/web/static/js/motion.js`: đồng bộ làn tín hiệu, bỏ xử lý và đo tọa độ SVG cuối.
- `src/web/static/css/landing.css`: bỏ style SVG cuối, giữ tương phản khối đang xử lý.
- `tests/test_public_ui.py`: cập nhật kiểm tra vị trí và không còn SVG cuối.
- `docs/REPO_GUIDE.md`: cập nhật mô tả bố cục.

## Quyết định kỹ thuật và lý do

Đảo tọa độ ngang cả khối và đường truyền để thứ tự DOM, số bước và timeline vẫn nhất quán. Xóa SVG trả lời cùng mã đo kích thước vì không còn sử dụng. Bảo toàn thay đổi và file có sẵn của người dùng.

## Kiểm thử

- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/landing-scenes/leftflow-tests --junitxml=reports/landing-leftflow-public.xml`: 10 passed, 0 lỗi; LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false và SQLite riêng trong .tmp trước import.
- `node tests/test_landing_motion.cjs`: 12 tình huống đạt.
- `node --check src/web/static/js/motion.js`: đạt.
- `.venv/Scripts/python.exe .tmp/landing-scenes/leftflow_check.py`: Chrome headless kiểm tra khối đầu bên trái, không còn SVG cuối, lời bot hiện và một khối active. Các khổ 1920, 1536, 1366, 390 và 320 px không tràn ngang, không tràn khối hoặc đè nhãn; kiểm tra reduced-motion và không JavaScript. Bằng chứng: [JSON](../../reports/landing-leftflow-browser.json), [desktop](../../reports/landing-leftflow-1920-static.png), [mobile](../../reports/landing-leftflow-390-static.png).
- Không chạy toàn bộ backend suite vì chỉ sửa giao diện tĩnh; không gọi provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, dữ liệu, cấu hình provider hoặc lệnh chạy. Giữ đường dẫn asset, tăng query version. Không commit, push hoặc deploy.

## Hạn chế còn lại và cách hoàn tác

Chưa kiểm tra thiết bị vật lý. Hoàn tác riêng tọa độ khối/đường nối, phần SVG cuối và mã liên quan nếu cần; không reset các thay đổi có trước. Giữ báo cáo và bằng chứng cũ.
