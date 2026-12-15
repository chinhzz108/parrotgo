# Hướng dẫn coding agent — ParrotGo

## Đọc trước khi làm

1. Đọc file này, sau đó [bản đồ repo](docs/REPO_GUIDE.md).
2. Đọc [kiến trúc hiện trạng](docs/ARCHITECTURE.md) và tài liệu chuyên đề liên quan tác vụ.
3. Tìm các báo cáo gần đây trong `docs/changes/` theo ngày và từ khóa module; không cần đọc toàn bộ lịch sử.
4. Kiểm tra `git status --short`, đọc code và test liên quan trước khi sửa. Bảo toàn thay đổi có sẵn và file chưa được theo dõi của người dùng.

## Tìm đúng phạm vi

- Ưu tiên `rg` trên `src/`, `tests/`, `docs/`, `scripts/` và `.github/`.
- Không quét `.venv/`, `node_modules/`, database, `outputs/` hoặc `reports/` trừ khi cần bằng chứng cụ thể.
- `src/services/nlu/` sở hữu NLU; `src/services/maps/` sở hữu Vietmap; `src/web/routes/` sở hữu HTTP handler.
- `llm_extractor.py`, `vietmap_client.py` là lớp tương thích import. `src.web.server:app` là điểm vào ASGI. Sửa module triển khai, giữ các import/lệnh chạy cũ.
- Runtime Web nằm ở `app.state.runtime`; test dùng `create_app(WebRuntime(...))` với store và runner riêng. Không thêm bản sao session/cache toàn cục vào `server.py`.

## Nguyên tắc phải giữ

- State reducer quyết định cập nhật booking slots, revision và readiness; các service trả dữ liệu đề xuất, không tự sửa checkpoint.
- Chỉ thông báo booking thành công sau SQLite commit; commit lỗi phải giữ khả năng thử lại.
- Lỗi provider live phải rõ ràng, không âm thầm chuyển sang parser mock. Giữ thứ tự fast path, timeout, retry và cooldown.
- Không để lượt thoại đã hủy hoặc executor cũ ghi đè state/commit booking. Giữ version/turn guard trong `SessionRunner` và voice controller.
- Web và LiveKit dùng chung admission SQLite; không tạo cơ chế đếm riêng. Giữ reservation, heartbeat, expiry và release khi lỗi.
- Không đổi API HTTP, schema database, dữ liệu seed, cấu hình provider hoặc lệnh chạy trong một refactor nếu tác vụ không yêu cầu.
- Không đưa `.env`, key, transcript khách hàng hoặc dữ liệu cá nhân vào tài liệu/báo cáo.

## Kiểm thử

- Dùng Python trong `.venv`; xem bảng test theo chức năng trong hướng dẫn repo.
- Với kiểm thử offline, đặt rõ `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, đường dẫn SQLite riêng và file tạm trong `.tmp/`. Đặt biến môi trường trước khi import ứng dụng.
- Test provider dùng SDK mock; không gọi live nếu chưa được yêu cầu. Test RAG dùng kho riêng và cache embedding có sẵn.
- Chạy test liên quan mỗi đợt; sau refactor nhiều module, chạy toàn bộ suite. So sánh lỗi với nền, không xóa/skip assertion để làm kết quả xanh.
- Ghi lệnh, số test đạt/lỗi và phần chưa chạy cùng lý do. Không mô tả “đã đạt” nếu chưa kiểm tra.

## Bắt buộc ghi báo cáo

Trước khi kết thúc mọi tác vụ có thay đổi repo, lưu **báo cáo mới** trong `docs/changes/` theo [mẫu](docs/changes/TEMPLATE.md), tên `YYYY-MM-DD-HHMM-ten-tac-vu.md`, giờ Việt Nam (UTC+7). Trùng tên thì thêm hậu tố số. Một tác vụ/PR có ít nhất một báo cáo; không cần báo cáo cho từng lần lưu file.

- Mô tả kết quả cuối cùng, file/module, lý do, kiểm thử, tương thích, hạn chế và hoàn tác.
- Cập nhật tài liệu khi thay đổi kiến trúc, cấu hình, cách chạy hoặc điểm sửa code.
- Không sửa báo cáo lịch sử để thay cho báo cáo mới. Không để placeholder trong báo cáo hoàn chỉnh.
- Chỉ thay đổi artifact sinh ra dưới `outputs/`/`reports/` được CI miễn yêu cầu báo cáo mới; hướng dẫn này vẫn yêu cầu báo cáo cho một tác vụ bàn giao có chủ đích.
- Trước khi bàn giao, kiểm tra diff, liên kết tài liệu và báo cáo. Không commit/push hoặc đổi branch protection nếu người dùng chưa yêu cầu.

## Quy trình CI và artifact

`python scripts/check_change_reports.py --base BASE_SHA` kiểm tra diff từ merge-base đến HEAD đã commit. Script không kiểm tra thay đổi chưa commit; báo cáo có thể kiểm tra trực tiếp bằng `validate_report` trong script. Workflow `Change reports` chạy trên PR và push `main`/`master`.

Check chỉ kiểm tra có báo cáo mới, tên và nội dung các mục; tính chính xác cần người review. Muốn chặn merge, maintainer đặt check `change-reports` thành required check trên GitHub. Không coi việc thêm workflow là đã bật branch protection.

File tạm mới để trong `.tmp/`; bằng chứng kiểm thử để trong `reports/`, artifact bàn giao trong `outputs/`. Không commit `node_modules`, cache hoặc thư mục pytest tạm. Không xóa bằng chứng cũ khi dọn dependency.
