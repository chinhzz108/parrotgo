# Vận hành ParrotGo

Hướng dẫn cài đặt, Docker và nạp dữ liệu được chuyển từ README để giữ điểm vào ngắn gọn. Xem [bản đồ repo](REPO_GUIDE.md) và [kiến trúc hiện trạng](ARCHITECTURE.md) để tra module. Các lệnh nạp dữ liệu/live có tác động tới môi trường cấu hình; không chạy chúng để thay cho test offline.

## 3. Cài đặt và Khởi chạy

### Cách 1: Tự động qua Setup Script (Khuyên dùng)

- **Trên Windows (PowerShell):**
  ```powershell
  .\setup_env.ps1
  ```
- **Trên Windows (Command Prompt):**
  ```cmd
  setup_env.bat
  ```
- **Trên Linux / macOS / WSL (Bash):**
  ```bash
  chmod +x setup_env.sh
  ./setup_env.sh
  ```

Script sẽ tự động:
1. Tạo môi trường ảo `.venv`
2. Nâng cấp `pip`
3. Cài đặt chính xác các thư viện từ `requirements.txt`
4. Khởi tạo file `.env` từ `.env.example` (nếu chưa có)
5. Chạy smoke test và kiểm tra toàn bộ suite test

### Cách 2: Cài đặt thủ công
```bash
# Tạo và kích hoạt môi trường ảo
py -m venv .venv
.\.venv\Scripts\activate

# Cài đặt thư viện
pip install -r requirements.txt
pip install -e . --no-deps
```

### Luồng tổng đài miền Bắc

Phục vụ toàn bộ Hà Nội, Bắc Ninh, Phú Thọ, Ninh Bình, Hưng Yên, Hải Phòng và Quảng Ninh, không giới hạn bán kính quanh Nhà Quốc hội. Chỉ đặt ô tô bốn/bảy chỗ; xem [phạm vi và rollout hiện hành](VOICE_UPGRADE.md).
Database địa điểm/POI được tra trước Vietmap Autocomplete V4 + Place V4.
Địa chỉ được đọc đủ địa điểm, xã/phường, tỉnh/thành để khách xác nhận; chi tiết số nhà/ngách được giữ cho tài xế.

Luồng thoại có xử lý nhanh câu đơn giản, client LLM dùng lại kết nối, cache Vietmap, TTS Web theo luồng và số đo độ trễ từng bước. Xem cấu hình và cách kiểm tra tại [docs/VOICE_LATENCY.md](VOICE_LATENCY.md).

### Chạy CLI đàm thoại tương tác:
```bash
py -m src.cli.runner --phone 0988888888 --name "Nguyễn Văn A"
```
*Lưu ý:* `stdout` chỉ xuất duy nhất lời thoại của bot (dành riêng cho TTS). Mọi thông tin log, prompt và trạng thái debug được xuất qua `stderr`.

---

## 4. Quản lý và Nạp dữ liệu

### FAQ khi deploy bằng Docker Compose

Compose dùng `parrotgo-rag` một process trên mạng backend, không publish cổng. Web/worker chờ RAG ready; ONNX được đóng gói và kiểm tra lúc build image. Trước lần chuyển đổi cần dừng reader/writer, backup Chroma và xuất/hợp nhất FAQ đang lưu với seed thành JSON operator. Xem [RAG service và chuyển domain](RAG_SERVICE.md) để có đầy đủ lệnh, kiểm tra và rollback.

Nguồn chuẩn là `data/rag/policy_faqs.json`, không bị image mới ghi đè. Sửa file làm watcher xây, warm và xuất bản revision mới; xóa FAQ thu hồi FAQ đó. File lỗi giữ revision tốt gần nhất. Chroma vẫn persistent trong `data/chroma_data`; seed image ở `/opt/parrotgo/policy_faqs.json` chỉ dùng để chuẩn bị nguồn hoặc cập nhật có chủ đích.

Cập nhật chọn lọc khi service đang chạy dùng `docker compose exec -T parrotgo-web python -m src.cli.data upsert-faq --input /opt/parrotgo/policy_faqs.json --only-id faq_fares_and_pricing`. CLI merge vào nguồn rồi chờ ready, không ghi trực tiếp Chroma. Chế độ local không có RAG_SERVICE_URL giữ lệnh CLI cũ. `.env`, dữ liệu runtime và nguồn operator không nằm trong image.

### Xác thực và nạp địa danh:
```powershell
py -m src.cli.data validate-places --input data/seed_data/places.json
py -m src.cli.data upsert-places --input data/seed_data/places.json
```

### Xác thực và nạp chính sách FAQ:
```powershell
py -m src.cli.data validate-faq --input data/seed_data/policy_faqs.json
py -m src.cli.data upsert-faq --input data/seed_data/policy_faqs.json
```

### Xuất bản snapshot địa lý:
```powershell
py -m src.cli.data export-places --output data/snapshot_places.json
```

## Demo đã bổ sung dữ liệu và kiểm tra live

- POI lưu trong `data/snapshot_places.json` (`GEO_DATA_PATH`), định dạng `schema_version: 2`. Mỗi cơ sở chỉ có `place_id`, `name`, `ward`, `province`, `aliases`; không lưu tọa độ, cổng, đường hay quận/huyện. Seed và snapshot hiện chỉ giữ hai Vincom miền Bắc có sẵn: Bà Triệu và Royal City. Alias được chuẩn hóa không dấu để tra nhanh bằng chỉ mục SQLite. Dù có một hay nhiều kết quả, bot chỉ đọc địa chỉ đầu tiên và hỏi có đúng không. Khi khách phủ nhận, bot xin thông tin bổ sung hoặc đề nghị chuyển tổng đài viên. Nếu khách bổ sung (kể cả kèm phủ nhận hoặc từ chối chuyển máy), bot cập nhật từng phần địa chỉ, tìm lại và xác nhận kết quả đầu tiên; không nối phần địa chỉ mâu thuẫn hay tự thêm khu vực từ kết quả khách chưa xác nhận. Vietmap lấy tọa độ tham chiếu; phạm vi phục vụ được kiểm tra theo bảy tỉnh/thành và tọa độ hợp lệ, không áp dụng bán kính 100 km. Catalog không tự xác nhận phạm vi phục vụ. Runner nạp snapshot khi khởi động, hoặc seed nếu trống; cần khởi động lại phiên đang chạy để nhận thay đổi.
- Nguồn xã/phường: [Vincom Bà Triệu](https://vincom.com.vn/vincom-center-ba-trieu/gioi-thieu), [UBND phường Thanh Xuân – Royal City](https://thanhxuan.hanoi.gov.vn/cac-truong-hoc-tren-dia-ban-phuong/cac-truong-hoc-tren-dia-ban-phuong). Dữ liệu địa chỉ trả về khi đặt xe tiếp tục được xác minh qua Vietmap.
- Xác minh địa chỉ mặc định tắt (`ADDRESS_VERIFICATION_ENABLED=false`); chỉ bật có kiểm soát ở staging sau phê duyệt. Live evaluation phải dùng runner `eval.address.evaluate` với `PARROTGO_EVAL_ALLOW_LIVE=1`, `--max-requests` dương và `--approval-file` mới cho mỗi đợt (gắn provider, dataset, cờ, môi trường, trần, run ID) (không dùng lại phê duyệt/ngân sách cũ); không chạy từ production.
- RAG dùng ONNX all-MiniLM-L6-v2, 384 chiều, cosine. Bật RAG_ENABLED=true; cấu hình embedding nằm trong .env.example. Docker đóng gói model lúc build; local ngoài Docker cần cache trước nghiệm thu. Chỉ FAQ approved, có nguồn/phiên bản và đủ độ liên quan được trả. FAQ mới mô tả khả năng thực của MVP.
- MAP_MODE và LLM_MODE khai báo trong .env được tôn trọng. Dùng MAP_MODE=live, LLM_MODE=gemini, groq hoặc cerebras với key tương ứng để kiểm tra thật. Timeout/retry được cấu hình; lỗi live không âm thầm chuyển thành parser mock.
- Cerebras dùng `CEREBRAS_API_KEY`, `CEREBRAS_MODEL=qwen-3.8-27b` và `LLM_MODE=cerebras`. Nếu đã đặt `LLM_MODEL`, đổi biến đó sang `qwen-3.8-27b` hoặc bỏ biến chung để dùng model riêng của từng provider. Nhánh Cerebras dùng chung SDK OpenAI và các tối ưu NLU với Groq, qua endpoint `https://api.cerebras.ai/v1`, tắt thinking bằng `reasoning_effort=none`, không gửi `reasoning_format=hidden`. Khởi động lại backend và LiveKit worker sau khi đổi provider.
- Một booking chỉ trở thành booked sau khi SQLite commit. Khi commit lỗi, thông tin giữ trong phiên và khách xác nhận lại để thử lưu. Mỗi runner gắn riêng với DB của nó.

Nạp dữ liệu trước buổi demo:

~~~~powershell
.\.venv\Scripts\python.exe -m src.cli.data upsert-places --input data/seed_data/places.json
.\.venv\Scripts\python.exe -m src.cli.data upsert-faq --input data/seed_data/policy_faqs.json
~~~~

Kiểm tra live và lưu báo cáo (nếu có API key trong .env):

~~~~powershell
.\.venv\Scripts\python.exe scripts/live_demo_check.py
~~~~

Script dùng thông tin khách giả và DB tạm; báo cáo không chứa API key. Giới hạn số hành khách trong cấu hình là giới hạn đội xe demo, cần điều chỉnh theo đội xe thực tế.


## Dashboard tổng đài viên

VPS đã có Caddy Docker và pull image GHCR: dùng [runbook nâng cấp](DEPLOYMENT_VPS.md) và `docker-compose.production.yml`, giữ container/certificate volume Caddy hiện có. Migration hiện tại v3; không dùng overlay tạo Caddy mới trên cùng cổng. Có CLI backup/verify/audio không nạp provider tại `python -m src.cli.production`.

Xem [DASHBOARD.md](DASHBOARD.md) cho migration v2, Google OAuth, demo offline, local thật, Redis/SSE và overlay VPS `docker-compose.dashboard.yml`. Dashboard mặc định tắt; bật sau khi đã backup/migration và cấu hình domain/email/nhạc chờ. Giữ một Web worker và SQLite volume chung. Cấu hình overlay đã kiểm tra bằng Compose; nghiệm thu âm thanh/Google/HTTPS trên VPS phải thực hiện riêng, không suy ra từ test offline.

## FAQ cũ sau nâng image

Image không ghi đè file operator. Chuyển đổi lần đầu dùng công cụ `src.cli.rag_source` sau khi reader/writer dừng và backup Chroma nhất quán; dữ liệu đang lưu ưu tiên seed, bao gồm FAQ ngoài seed. Sau chuyển đổi, cập nhật chọn lọc bằng CLI trong Web container đang kết nối service, hoặc sửa JSON nguồn và kiểm tra revision mới. Không chạy CLI ghi Chroma trực tiếp hoặc bootstrap cũ cùng service. Xem [RAG_SERVICE.md](RAG_SERVICE.md) cho lệnh, timeout, lỗi reload và rollback.
