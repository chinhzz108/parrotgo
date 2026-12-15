# PR-08F — Regression trên Python 3.11

## Trạng thái: CHƯA CHẠY. Cần phép tải runtime.

| Có sẵn trên máy | Phiên bản |
|---|---|
| `.venv` của repo | 3.12 |
| `/opt/anaconda3` | 3.13; env `py310`, `triplan_env` (3.10) |
| Homebrew | 3.13 |
| Docker image local | không có `python:*` |
| `python3.11` trong PATH hoặc trên đĩa | **không có** |

## Phương án (chờ chọn)

| | A. Docker `python:3.11-slim` (khuyến nghị) | B. Conda env `py311` |
|---|---|---|
| Nguồn tải | Docker Hub (`docker.io/library/python:3.11-slim`) và PyPI (`pypi.org`, `files.pythonhosted.org`) | `repo.anaconda.com` hoặc conda-forge, và PyPI |
| Tải về (ước tính) | Image ~45 MB (giải nén ~125 MB). Wheel Linux cho `requirements.txt` (34 dòng): ~250–400 MB | Python 3.11 ~30–40 MB. Wheel macOS: ~250–400 MB |
| Dung lượng đĩa | ~0,8–1 GB (gói cài ~680 MB, theo `.venv` 3.12), trong container hoặc volume tạm | ~0,8 GB trong `/opt/anaconda3/envs/py311` |
| Giống CI | Gần hơn: Linux, như `ubuntu-latest` + setup-python 3.11 | Chỉ khớp phiên bản Python; vẫn là macOS |
| Dọn sau khi chạy | `docker rmi`; xóa volume tạm | `conda env remove -n py311` |
| Rủi ro | Mount sandbox vào container ở chế độ chỉ đọc; `.tmp` ghi vào volume riêng. Không có `.env`, không có key | Không đụng `.venv` hiện có |

**Gói lớn nhất** (theo `.venv` 3.12): kubernetes 119 MB, onnxruntime 80 MB, livekit 70 MB, chromadb bindings 50 MB, av 46 MB, grpc 40 MB.

**Lệnh dự kiến (A), chỉ chạy offline với provider giả:**
```sh
docker pull python:3.11-slim
docker run --rm --network bridge -v <sandbox>:/src:ro -v pr08f-py311:/work python:3.11-slim sh -c '
  cp -a /src /work/repo && cd /work/repo && rm -f .venv &&
  python -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install -e . --no-deps &&
  LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false ADDRESSBRIDGE_MODE=off .venv/bin/python -m pytest -q -p no:cacheprovider'
```

- Mạng chỉ dùng để `pip install`; pytest chạy với conftest chặn mạng.
- Node 6/6 đã chạy trên máy (Node của CI là bản 22).

## Kết quả hiện có (Python 3.12, cùng tree `f88094f`)

- Full pytest: **1064 passed**, chạy 3 lần (2 lần ở PR-08E, 1 lần ở PR-08F).
- Node: 6/6.
