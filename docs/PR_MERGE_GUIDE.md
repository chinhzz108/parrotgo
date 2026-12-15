# Hướng dẫn tạo PR từ main hiện tại

Áp dụng cho repo `nvuoc/parrotgo`. Mục tiêu là giữ code main hiện tại và đưa phần tính năng mới của bạn vào một nhánh riêng để review.

## 1. Giữ lại nhánh cũ, tạo nhánh mới từ main

Đảm bảo `git status --short` không còn thay đổi chưa lưu. Nếu có, commit vào nhánh đang làm trước; không dùng reset hoặc clean để bỏ code.

```powershell
git fetch origin
git switch -c feature/integrate-current-main origin/main
```

Tên nhánh trên là ví dụ; dùng tên mới nếu đã tồn tại. Không tạo nhánh từ main local cũ. Nếu dùng fork, lấy main từ remote trỏ tới `nvuoc/parrotgo` (thường là upstream), rồi push nhánh sang fork của bạn.

## 2. Chỉ đưa phần tính năng cần merge sang nhánh mới

Xem lịch sử nhánh cũ trước:

```powershell
git log --oneline origin/main..origin/feature/parrotgo-v4-pilot
```

Thay tên nhánh cũ nếu cần. Chọn các commit thực sự thuộc tính năng, đọc diff và cherry-pick từng SHA theo thứ tự cũ đến mới. Không chạy cherry-pick toàn bộ danh sách một cách tự động: có thể có thay đổi đã được triển khai trên main bằng commit khác.

```powershell
git cherry-pick SHA_COMMIT_CAN_LAY
```

`SHA_COMMIT_CAN_LAY` phải được thay bằng SHA thật. Nếu conflict, đối chiếu code hiện tại, giữ migration, admission, auth và giao diện mới của main rồi tích hợp tính năng. Không chọn toàn bộ ours/theirs. Sửa từng file, `git add` từng file đã xử lý rồi `git cherry-pick --continue`. Nếu chọn nhầm commit, dùng `git cherry-pick --abort` trước khi làm tiếp.

## 3. Chuẩn hóa báo cáo

Mỗi tác vụ cần báo cáo mới theo [mẫu](changes/TEMPLATE.md), tên giờ Việt Nam `YYYY-MM-DD-HHMM-ten-tac-vu.md`. Không đổi tên báo cáo cũ để giả làm báo cáo mới. Mọi báo cáo được thêm hoặc sửa trong PR phải có đúng một lần mỗi tiêu đề sau, cùng nội dung thực tế:

```markdown
## Yêu cầu và mục tiêu
## Hành vi trước và sau
## File/module đã thay đổi
## Quyết định kỹ thuật và lý do
## Kiểm thử
## Ảnh hưởng tương thích, dữ liệu và cấu hình
## Hạn chế còn lại và cách hoàn tác
```

Sửa đủ sáu báo cáo bị CI chỉ ra nếu chúng vẫn xuất hiện trong diff PR mới. Giữ thông tin lịch sử, chỉ chuẩn hóa cấu trúc và bổ sung nội dung có bằng chứng; đồng thời thêm báo cáo mới cho đợt tích hợp. Không ghi test đạt khi chưa chạy, không để mục trống hoặc nội dung mẫu. Không đưa key, transcript hoặc dữ liệu khách hàng vào Git.

## 4. Chạy kiểm tra offline trên Windows

Dùng môi trường đã cài dependency theo [hướng dẫn repo](REPO_GUIDE.md). Đặt biến trước khi import/chạy ứng dụng; các test tự bật auth/dashboard khi cần.

```powershell
$env:LLM_MODE='mock'
$env:MAP_MODE='mock'
$env:RAG_ENABLED='false'
$env:ADDRESSBRIDGE_MODE='off'
$env:STT_ALIAS_ENABLED='false'
$env:NLU_ENGINE='legacy'
$env:OUTING_ENABLED='false'
$env:APP_ENV='local'
$env:DASHBOARD_ENABLED='false'
$env:CUSTOMER_AUTH_ENABLED='false'
$env:PERSISTENT_DB_PATH='.tmp/pr-check/bookings.sqlite3'
$env:ADMISSION_DB_PATH='.tmp/pr-check/admission.sqlite3'
New-Item -ItemType Directory -Force .tmp/pr-check | Out-Null
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr-check/pytest --junitxml=reports/pr-check-pytest.xml
```

Kiểm tra exit code bằng `$LASTEXITCODE` ngay sau lệnh; phải là 0. Chạy từng file `tests/test_*.cjs` bằng `node`, mỗi lệnh phải trả 0. Trên Linux dùng `.venv/bin/python`, `export` và `mkdir -p` thay cú pháp PowerShell.

Chạy robustness và so sánh baseline; xem cả hai kết quả, không tạo JSON giả nếu thiếu artifact:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness run --profile smoke --run-id smoke --output reports/pr-check/robustness
.\.venv\Scripts\python.exe -X utf8 -m src.testing.robustness compare --baseline src/testing/robustness/baseline.smoke.v1.json --current reports/pr-check/robustness/smoke --gate-safety
```

Run smoke có thể báo các lỗi đã tồn tại trong baseline; compare mới cho biết regression, ca thiếu và lỗi safety. Đọc kết quả, không tự cập nhật baseline để làm xanh. Khi chạy lại, dùng output mới để bảo toàn bằng chứng cũ.

## 5. Commit, kiểm tra báo cáo rồi push

Chỉ stage code/test/tài liệu thuộc tác vụ, không dùng `git add .` khi workspace có artifact hoặc dữ liệu riêng. Sau commit:

```powershell
git diff --check
git fetch origin
.\.venv\Scripts\python.exe scripts/check_change_reports.py --base origin/main
git diff --stat origin/main...HEAD
git push -u origin feature/integrate-current-main
```

Validator kiểm tra commit, không kiểm tra file chưa commit. Nếu main vừa có code mới, merge `origin/main` vào nhánh, xử lý conflict rồi kiểm tra lại trước khi push. Không force-push main.

## 6. Tạo PR mới và merge

Trên GitHub chọn New pull request: base repository `nvuoc/parrotgo`, base `main`, compare nhánh mới. Nếu dùng fork, chọn compare từ fork. Mô tả tính năng, phạm vi diff, test thực chạy, liên kết báo cáo và migration nếu có. Kiểm tra Files changed để tránh đưa lại bản cũ của auth, UI hoặc CI.

Đợi các check bắt buộc thành công, xử lý mọi conflict và lấy approval theo ruleset rồi merge. Approval không thay thế CI. Khi push commit sửa vào cùng nhánh, PR tự cập nhật; không cần tạo PR khác mỗi lần sửa. Đóng PR cũ sau khi xác minh PR mới chứa đủ phần cần review; giữ nhánh cũ đến khi tích hợp xong.

Nếu `Check change reports` đỏ và bước robustness bị skip, sửa báo cáo trước. Thiếu file compare trong trường hợp này chưa chứng minh robustness có regression. Nếu workflow trên nhánh cũ có bước gate chạy `always()`, cần đối chiếu workflow main và chỉ đọc artifact sau khi bước sinh kết quả thực sự chạy; vẫn phải chặn lỗi safety khi kiểm thử đã chạy. Không tắt required checks để merge.

Build/publish được bỏ qua trên PR theo workflow hiện tại; điều này là bình thường. Push main có thể kích hoạt build/publish và cơ chế triển khai đang được cấu hình. CI xanh không thay thế kiểm thử provider/audio thật hoặc migration production có backup.
