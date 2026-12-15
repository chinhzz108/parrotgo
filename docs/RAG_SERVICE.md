# RAG dùng chung và chuyển domain

## Kiến trúc và dữ liệu

`src.rag_server:app` chạy một process tại cổng nội bộ 8002. Service sở hữu Chroma persistent và model embedding; Web/LiveKit dùng `RAG_SERVICE_URL`. Không publish cổng RAG hoặc proxy qua Caddy. Local không có URL vẫn dùng adapter Chroma cũ. Khi RAG tắt, service ready ở trạng thái disabled và không nạp model.

File nguồn chuẩn production: `/home/nvuoc/parrotgo/data/rag/policy_faqs.json`, tương ứng `/app/data/rag/policy_faqs.json`. Đây là JSON FAQ đã có schema, không phải Markdown. Xóa FAQ khỏi file thu hồi FAQ đó; `approved=false` thu hồi nhưng giữ bản ghi. Không xuất bản danh sách rỗng; thu hồi toàn bộ bằng approved=false. Image mới không tự ghi đè file operator.

Mỗi 2 giây watcher đọc hash; hai lần đọc ổn định mới build. Revision mới có collection riêng, dùng cùng model, warm trước khi ghi atomic `rag-active.json` và đổi active. Queries đang chạy giữ snapshot cũ; giữ active và previous, dọn snapshot đã nghỉ khi hết query. Startup đọc manifest, warm trước ready, dọn orphan build. Lỗi file/model/index giữ revision tốt gần nhất, ghi loại lỗi không chứa nội dung FAQ hoặc câu khách. Cùng nội dung lỗi được thử lại sau 30 giây. Trong lúc build, nội dung thay đổi sẽ không được công bố.

`GET /ready`: ready, revision (SHA256 bytes file), reload_state, error_type, timings. `POST /search`: query, vehicle_type, high_threshold, low_threshold, strict_vehicle; trả QAResponse có metadata.rag_revision. API chỉ ở mạng backend. Web/worker kiểm tra ready khi startup/prewarm; service lỗi không fallback sang Chroma local. Docker đóng gói model MiniLM vào `/opt/parrotgo/onnx/all-MiniLM-L6-v2`; missing cache làm startup lỗi thay vì tải trong query.

## Lần chuyển đổi đầu trên VPS

Thực hiện trong terminal Ubuntu tại `/home/nvuoc/parrotgo`. Chuẩn bị image đích đã test; giữ digest cũ, Compose, `.env`, Caddy, config/poller host và file nguồn nếu có trong backup có quyền hạn chế. Không đưa các bản chứa secret vào repo/báo cáo.

1. Thêm Google origin `https://call.parrotgo.me` và callback `https://call.parrotgo.me/api/customer-auth/callback`; giữ callback dashboard.
2. Kiểm tra autodeploy service idle, phase ready, sau đó dừng timer để tránh thay image trong lúc chuyển đổi. Không dừng service đang migration. Thêm maintenance cho các POST tạo cuộc gọi trên domain khách hiện tại; validate/reload Caddy và xác nhận POST token trả 503.
3. Chờ admission hết lease; dừng Web/worker và bootstrap cũ. Chỉ khi reader/writer đã dừng mới sao lưu toàn bộ Chroma directory; không copy riêng SQLite khi đang ghi. Backup booking dùng SQLite API nếu cần; tác vụ này không cần migration booking.
4. Dùng image mới chạy offline công cụ xuất/hợp nhất. Lệnh sau không mở provider và không ghi Chroma; file nguồn đã tồn tại sẽ bị từ chối để bảo toàn operator:

```sh
docker compose -f docker-compose.production.yml run --rm --no-deps maintenance \
  -m src.cli.rag_source --source /app/data/rag/policy_faqs.json \
  --seed /opt/parrotgo/policy_faqs.json --data-dir /app/data/chroma_data
```

FAQ đang lưu ưu tiên hơn seed khi trùng ID; FAQ ngoài seed được giữ, các biến thể đã stale/revoked khác metadata bản chính không được khôi phục. Seed bổ sung các ID chưa có. Đối chiếu file xuất trước mở dịch vụ. Không chạy công cụ này khi Chroma cũ đang có reader/writer.

5. Cập nhật Compose từ repo, `.env` CUSTOMER_ORIGIN thành `https://call.parrotgo.me`, image đích và cấu hình service RAG. Compose production đặt origin và URL/path RAG đồng bộ Web/worker. Start:

```sh
docker compose -f docker-compose.production.yml up -d redis parrotgo-rag parrotgo-web parrotgo-agent
docker compose -f docker-compose.production.yml ps -a
docker compose -f docker-compose.production.yml exec -T parrotgo-rag \
  python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8002/ready').read().decode())"
```

6. Hợp nhất các block trong `deploy/Caddyfile.production` vào `/opt/parrotgo/Caddyfile`, giữ các domain khác. Landing chỉ `/`, `/gioi-thieu` và ba asset; call phục vụ trang gọi và API khách, chặn private. Validate rồi reload Caddy hiện có; không tạo Caddy mới. Giữ call maintenance đến khi service ready.
7. Cập nhật `/etc/parrotgo-autodeploy.json` customer_host thành `call.parrotgo.me` và bản `/opt/parrotgo-autodeploy/autodeploy.py` từ repo khi service idle. Poller mới kiểm tra RAG healthy, dừng/start RAG cùng Web/worker. Không chạy installer để ép deploy trong cửa sổ chuyển đổi. Sau nghiệm thu, mở call maintenance và bật lại timer nếu chạy image GHCR chính thức. Image local thử nghiệm cần giữ timer dừng để tránh tự ghi đè; phát hành GHCR sau này mới resume.

Local Compose với RAG bật cũng cần chuẩn bị source trước `up`: dùng `docker compose run --rm --no-deps parrotgo-rag python -m src.cli.rag_source`; trên máy trống seed được dùng, trên máy có kho cũ phải dừng reader/writer và backup trước. Không dùng bootstrap cũ song song với service.

## Cập nhật nóng và kiểm tra

Sửa file JSON trên host hoặc thay bằng rename. Chờ ít nhất hai chu kỳ watcher và thời gian build; `/ready` phải có revision mới và reload_state=ready. File lỗi vẫn giữ ready=true nếu còn snapshot tốt, nhưng reload_state=error; readiness không đồng nghĩa bản sửa vừa nhập đã xuất bản.

CLI cập nhật chọn lọc trong service đang chạy:

```sh
docker compose -f docker-compose.production.yml exec -T parrotgo-web \
  python -m src.cli.data upsert-faq --input /opt/parrotgo/policy_faqs.json --only-id faq_fares_and_pricing
```

CLI khóa các writer CLI, merge vào file nguồn, atomic replace và chờ revision tương ứng tối đa 60 giây. Không dùng maintenance network_mode=none để gọi service. Nếu timeout, file đã lưu và watcher vẫn xử lý; kiểm tra `/ready` trước thử lại. Không sửa trực tiếp cùng lúc với CLI: khóa advisory không ngăn editor host.

Nghiệm thu: landing không xin mic/Google; CTA mở call; Google login mới (cookie host-only không chuyển từ domain cũ), chữ/mic/STT/TTS, operator tiếp quản/callback và booking sau commit. Kiểm tra RAG đầu tiên sau ready ≤1 giây với ONNX, câu sau, giá chung/4/7 chỗ. Đo model/open/embed/query riêng; không coi tốc độ RAG là độ trễ toàn bộ STT/NLU/TTS.

## Hoàn tác

Để hoàn tác nội dung, atomic restore JSON backup; watcher xây và warm revision phục hồi. Để rollback service/image: bật maintenance, drain, dừng service, giữ source mới và Chroma mới để điều tra; phục hồi Chroma backup trước chuyển đổi, Compose/image/origin/Caddy/poller cũ cùng nhau. Không rollback booking DB; không chạy Web/worker cũ trực tiếp trên kho Chroma mới đang phục vụ. Tài khoản và lịch sử booking giữ nguyên; khách đăng nhập lại theo domain origin đang dùng.
