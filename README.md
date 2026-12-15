# ParrotGo — Trợ lý đặt xe bằng hội thoại

ParrotGo là MVP đặt xe bằng hội thoại tiếng Việt, dùng LangGraph và SQLite, hỗ trợ CLI, Web và cuộc gọi qua LiveKit. Khách có thể nói hoặc nhập yêu cầu, xác nhận thông tin đặt xe và nhờ tổng đài viên hỗ trợ. Booking chỉ được thông báo thành công sau khi SQLite commit.

Phạm vi phục vụ **toàn quốc Việt Nam**, với **ô tô bốn/bảy chỗ**. Địa chỉ cần được xác minh và khách xác nhận. Cấu hình tâm/bán kính cũ chỉ được giữ để tương thích.

## Tính năng hiện có

- Thu thập và xác nhận điểm đón, điểm đến, giờ đón, loại xe, số hành khách, điểm dừng và ghi chú.
- Chuẩn hóa địa chỉ, tra cứu địa danh và tích hợp Vietmap; hỗ trợ hỏi đáp, tư vấn đặt xe và FAQ RAG tùy chọn.
- Hội thoại thoại qua LiveKit với Azure STT/TTS, xử lý ngắt lời và thời hạn phản hồi.
- Đăng nhập khách bằng Google hoặc tên/số điện thoại khi bật xác thực khách. Không giới hạn tổng hồ sơ; số tự khai chưa xác minh OTP và không dùng để khôi phục lịch sử.
- Dashboard tổng đài viên tùy chọn: tiếp quản cuộc gọi, gọi lại, nhập chữ, xem lịch sử và xuất dữ liệu.
- Công cụ nghiệm thu và replay offline, lưu bằng chứng trong `reports/`.

## Cài đặt

Yêu cầu Python **3.10 trở lên**. Chạy lệnh tại thư mục gốc repo. Repo private yêu cầu tài khoản GitHub đã được cấp quyền truy cập.

Cài thủ công trên Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps
# Chỉ sao chép nếu chưa có .env:
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Linux/macOS dùng `python3 -m venv .venv` và `.venv/bin/python` thay cho đường dẫn Python Windows. Có thể dùng `setup_env.ps1` hoặc `setup_env.sh`; các script này cài dependency, tạo `.env` nếu thiếu và chạy kiểm thử. Cần kiểm tra kết quả từng bước.

## Chạy local với LLM và bản đồ mock

[.env.example](.env.example) mặc định `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, tắt dashboard và xác thực khách. Với `.env` đã có từ trước, đặt rõ các biến sau trong PowerShell trước khi chạy:

```powershell
$env:APP_ENV = 'local'
$env:LLM_MODE = 'mock'
$env:MAP_MODE = 'mock'
$env:RAG_ENABLED = 'false'
$env:DASHBOARD_ENABLED = 'false'
$env:CUSTOMER_AUTH_ENABLED = 'false'
.\.venv\Scripts\python.exe -m src.web.run
```

Mở `http://127.0.0.1:8000/` để dùng giao diện đặt xe, `/gioi-thieu` để xem landing và `/testing` để nghiệm thu. `HOST`/`PORT` điều khiển launcher Web; nếu đổi port, cập nhật các origin tương ứng khi bật xác thực. Các biến PowerShell trên chỉ áp dụng cho shell hiện tại; dùng shell khác hoặc cập nhật lại biến khi chuyển sang live.

Chạy CLI trong terminal riêng, với cùng cấu hình mock:

```powershell
.\.venv\Scripts\python.exe -m src.cli.runner --phone 0900000000 --name "Khách thử"
```

Demo dashboard không cần Google, LiveKit hoặc Azure:

```powershell
.\.venv\Scripts\python.exe -m src.cli.dashboard_demo --port 8000
```

Mở `/dashboard` và chọn **Đăng nhập demo offline**. Chạy demo khi port còn trống; launcher dùng dữ liệu riêng trong `.tmp/dashboard-demo`. Xem [hướng dẫn dashboard](docs/DASHBOARD.md).

## Cấu hình dịch vụ thật

Điền thông tin trong `.env` riêng; không đưa key hoặc `.env` vào Git.

| Thành phần | Cấu hình chính |
|---|---|
| LLM | `LLM_MODE=gemini`, `groq` hoặc `cerebras`, cùng key và model tương ứng |
| Bản đồ | `MAP_MODE=live`, `VIETMAP_API_KEY` |
| Giọng nói | `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` |
| FAQ RAG | `RAG_ENABLED=true`, dữ liệu FAQ và cache embedding; xem [RAG service](docs/RAG_SERVICE.md) |
| Dữ liệu | `PERSISTENT_DB_PATH` cho booking; `ADMISSION_DB_PATH` cho giới hạn phiên dùng chung |
| Dashboard và đăng nhập | `DASHBOARD_ENABLED`, `CUSTOMER_AUTH_ENABLED`, origin, Google OAuth, email tổng đài viên và Redis; xem [dashboard](docs/DASHBOARD.md) |

Sau khi cấu hình LiveKit/Azure, chạy Web và worker trong hai terminal:

```powershell
.\.venv\Scripts\python.exe -m src.web.run
# Terminal khác:
.\.venv\Scripts\python.exe -m src.livekit_agent dev
```

Windows có launcher `./run_livekit.ps1 -Offline` để thử LiveKit local với LLM/maps mock, tắt RAG và tách SQLite vào `.tmp/livekit-offline/`. STT/TTS vẫn cần dịch vụ giọng nói, nên chế độ này vẫn cần kết nối mạng và thông tin dịch vụ.

Production yêu cầu dashboard live, xác thực khách, Google OAuth, đúng bốn email tổng đài viên và HTTPS origins. Chạy migration SQLite tường minh trước khi bật dashboard; xem [triển khai VPS](docs/DEPLOYMENT_VPS.md), [vận hành Docker](docs/OPERATIONS.md) và [tự động triển khai](docs/AUTODEPLOY_AI20K.md). Không suy ra VPS đã được cấu hình chỉ từ các file deployment trong repo.

## Kiểm thử

Dùng shell riêng, đặt biến trước khi import ứng dụng và tách SQLite khỏi dữ liệu vận hành:

```powershell
New-Item -ItemType Directory -Force .tmp/readme-tests | Out-Null
$env:APP_ENV = 'local'
$env:LLM_MODE = 'mock'
$env:MAP_MODE = 'mock'
$env:RAG_ENABLED = 'false'
$env:DASHBOARD_ENABLED = 'false'
$env:CUSTOMER_AUTH_ENABLED = 'false'
$env:PERSISTENT_DB_PATH = "$PWD/.tmp/readme-tests/bookings.sqlite3"
$env:ADMISSION_DB_PATH = "$PWD/.tmp/readme-tests/admission.sqlite3"
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/readme-tests/pytest-run
```

Pytest có thể xóa nội dung `--basetemp`; chỉ dùng thư mục test riêng. Test RAG dùng kho riêng và cần cache embedding có sẵn. Test provider dùng SDK mock; kết quả offline không thay thế nghiệm thu âm thanh, Google hoặc provider thật. Xem [bản đồ test theo chức năng](docs/REPO_GUIDE.md) và [nghiệm thu](docs/ACCEPTANCE_TESTING.md).

## Cấu trúc repo

```text
src/
  core/                 # state, graph, reducer, validators và các node
  services/nlu/         # rules, mock, prompt và provider LLM
  services/maps/        # dữ liệu mock, chuẩn hóa địa chỉ và client
  services/             # QA/RAG, voice, admission và dashboard
  db/                   # SQLite, migration và Chroma
  cli/                  # SessionRunner, công cụ dữ liệu và demo
  web/                  # FastAPI, runtime, routes và giao diện
  testing/              # nghiệm thu và replay
  livekit_agent.py      # worker thoại
tests/                 # kiểm thử Python và JavaScript
docs/                  # hướng dẫn và báo cáo thay đổi
scripts/               # kiểm tra, benchmark và xuất tài liệu
data/                  # seed, snapshot và dữ liệu runtime
reports/               # bằng chứng kiểm thử
outputs/               # artifact bàn giao
```

## Giới hạn và tài liệu phát triển

Web và LiveKit chia sẻ mặc định **bốn phiên đồng thời** qua SQLite admission. Cần dùng chung volume và `ADMISSION_DB_PATH`; yêu cầu vượt giới hạn nhận HTTP 429. Đây là giới hạn phiên, không phải giới hạn tổng tài khoản. Web giữ phiên trong RAM và phù hợp một Uvicorn worker. Chưa tích hợp điều phối tài xế production.

Coding agent đọc [AGENTS.md](AGENTS.md), [bản đồ repo](docs/REPO_GUIDE.md) và [kiến trúc hiện trạng](docs/ARCHITECTURE.md) trước khi sửa. Tài liệu chuyên đề: [hành vi hội thoại](docs/CONVERSATION_BEHAVIOR.md), [tư vấn đặt xe](docs/BOOKING_ADVICE.md), [độ trễ](docs/VOICE_LATENCY.md), [ngắt lời](docs/VOICE_INTERRUPTION.md) và [phục hồi agent](docs/AGENT_RESILIENCE.md).

Mỗi tác vụ thay đổi repo cần [báo cáo mới](docs/CHANGE_REPORTS.md) theo [mẫu](docs/changes/TEMPLATE.md). Workflow `Change reports` kiểm tra báo cáo trên PR/push; maintainer cần đặt `change-reports` thành required check nếu muốn chặn merge.
