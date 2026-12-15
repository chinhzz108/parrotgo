# Kiểm thử manual và gọi thoại ParrotGo

Bộ kiểm thử tự động văn bản/state/SQLite với 1.000 tổ hợp gốc và bộ sinh 100.000 biến thể nằm trong [TEXT_ROBUSTNESS.md](TEXT_ROBUSTNESS.md). Kết quả đó tách khỏi kết luận nghiệm thu âm thanh bên dưới.

Công cụ gồm 5 ca manual (M01–M05) và 16 kịch bản thoại (V01–V16). Danh mục có câu mẫu, kết quả mong đợi và checklist ở `src/testing/catalog.py`; mỗi đợt test lưu bản sao của danh mục để thay đổi sau này không làm sai báo cáo cũ.

## Test trên web

1. Khởi động backend bằng `./run_web.ps1`, hoặc `.venv/Scripts/python.exe -m uvicorn src.web.server:app --host 127.0.0.1 --port 8000`.
2. Với LiveKit: khởi động LiveKit server và worker bằng `./run_livekit.ps1`. Khởi động lại worker sau khi đổi provider hoặc cập nhật công cụ này. Backend và worker phải dùng cùng checkout để dữ liệu test được lưu riêng.
3. Mở `http://127.0.0.1:8000/testing`, nhập người kiểm thử, chọn **Tạo đợt test web**.
4. Chọn ca → **Bắt đầu / tiếp tục ca**. Giao diện cuộc gọi xuất hiện trong khung. Chọn pipeline và gọi như bình thường, dùng câu mẫu bên phải. Trả lời các câu hỏi làm rõ của bot trước khi sang bước tiếp theo.
5. Mở trang bằng Chrome/Edge độc lập nếu trình duyệt tích hợp báo `Not supported`. Chọn **Cho phép chụp màn hình** và chọn **tab chứa công cụ nghiệm thu này**. Khi ca đang chạy, công cụ chụp ảnh đầu ngay sau cấp quyền, tự chụp mỗi 10 giây, khi có lượt thoại hoặc thao tác micro/loa và khi kết luận (tối đa 100 ảnh/ca). Trạng thái hiển thị số ảnh đã lưu và giờ chụp gần nhất. Có thể dùng **Chụp ngay** bất kỳ lúc nào. Kết thúc chia sẻ bằng **Dừng chia sẻ**. Trình duyệt yêu cầu thao tác người dùng để cấp quyền chia sẻ; ứng dụng không tự vượt hộp quyền.
6. Nếu trình duyệt không hỗ trợ chia sẻ màn hình, chụp bằng công cụ có sẵn của máy và dùng **tải ảnh PNG**. Ảnh phải là PNG, tối đa 8 MB/ảnh, tối đa 100 ảnh/ca. Khi chọn toàn màn hình hoặc cửa sổ, ảnh lưu đúng nội dung nguồn bạn đã chọn.
7. Xem transcript, trạng thái đặt xe và ảnh. Dùng **Đối chiếu database** để xem số đơn và nội dung thực lưu. Khi kết luận, công cụ tự lưu thêm snapshot database. Tích checklist đã kiểm chứng, ghi kết quả thực tế, chọn PASS/FAIL/BLOCKED rồi **Lưu kết luận**.
8. **Tải gói bàn giao ZIP**. Đợt cũ có thể mở lại từ danh sách; ảnh và kết quả được đọc từ backend, không phụ thuộc localStorage.

5 ca manual cũng có thể chạy qua **Test manual bằng văn bản HTTP** trên trang nghiệm thu: tạo phiên văn bản riêng rồi nhập câu khách. Đây là lõi thật qua API, không kiểm tra micro/STT/TTS. Không chạy đồng thời phiên văn bản và cuộc gọi thoại trong cùng ca nếu muốn báo cáo có phạm vi rõ ràng.

## Test trong CLI

### Chạy tự động và tạo ảnh HTML/PNG, không cần web

```powershell
# Chạy đủ 5 ca manual + phần văn bản của 16 kịch bản thoại
.\run_demo.ps1 -AutoTest

# Chỉ chạy 5 ca manual hoặc một số ca
.\run_demo.ps1 -AutoTest -Cases manual -Tester "Nguyễn Văn Ước"
.\run_demo.ps1 -AutoTest -Cases "M01,M04,V13"

# Chạy nhanh, chỉ tạo HTML; tạo PNG sau mà không gọi lại LLM/map
.\run_demo.ps1 -AutoTest -NoImages
.\run_demo.ps1 -ReplayRun RUN_ID
```

Chế độ này sử dụng chính `SessionRunner` của CLI; giữ nguyên provider/map/RAG đang cấu hình trong `.env`. Chạy từng ca với database riêng, đẩy từng câu mẫu theo thứ tự và lưu nguyên văn lời khách, phản hồi bot, state, lỗi NLU và thời gian. Khi phiên terminal, không gửi tiếp câu sau. Nếu NLU lỗi, lưu lượt lỗi và đánh dấu BLOCKED; các ca tiếp theo dừng gọi dịch vụ để tránh lặp lỗi. Không tự trả lời thêm ngoài câu mẫu khi bot hỏi làm rõ, nên kịch bản cố định có thể chưa hoàn thành đặt xe; kết quả thực tế được giữ để đánh giá.

Không cần backend web, micro hoặc chia sẻ màn hình. Chrome/Edge cài trên máy chạy headless với profile riêng để chụp HTML tĩnh; không dùng profile đăng nhập của người dùng. Nếu renderer không chạy được, HTML/transcript vẫn còn và `render-manifest.json` ghi lỗi. Có thể chỉ định executable bằng `python -m src.testing.offline --render-only RUN_ID --browser "C:\path\to\chrome.exe"`.

Mở `reports/acceptance/RUN_ID/index.html` để xem danh sách ca và từng ảnh. Mỗi lượt có `CASE_ID/renders/turn-NN.html` và `turn-NN.png`; ZIP bao gồm toàn bộ HTML, PNG, transcript và database. Renderer sử dụng trực tiếp `src/web/static/index.html` và `css/style.css`, giữ nguyên DOM/SVG/CSS của màn hình cuộc gọi; điền transcript CLI vào phụ đề và tắt script gọi thoại. Header ghi `CLI replay`, nguồn/cấu hình/state được giữ trong metadata HTML và báo cáo. Đây không phải screenshot của cuộc gọi web thực tế. Các thao tác trong `[...]` (im lặng, micro, loa) được ghi là chưa kiểm chứng; V15/V16 sẽ BLOCKED cho phần âm thanh. Ca chạy xong bằng văn bản giữ RUNNING với sự kiện `EXECUTED_REVIEW_REQUIRED`, không tự đánh dấu PASS cho checklist chưa đánh giá. Dùng CLI `/finish` để kết luận dựa trên dữ liệu đã lưu.

Chạy từ thư mục gốc repo:

```powershell
# Xem danh sách 21 ca
.venv\Scripts\python.exe -m src.testing.cli list

# Tạo đợt test; lệnh in Run ID
.venv\Scripts\python.exe -m src.testing.cli new --tester "Tên người test"

# Thay RUN_ID bằng ID vừa tạo; chọn ca bất kỳ
.venv\Scripts\python.exe -m src.testing.cli run --run RUN_ID --case M01

# Xuất gói bàn giao sau khi test
.venv\Scripts\python.exe -m src.testing.cli export --run RUN_ID
```

Trong phiên: nhập lời khách; `/note nội dung` lưu ghi chú; `/finish` ghi kết luận và checklist; `/pause` hoặc Ctrl+C lưu bằng chứng và giữ trạng thái RUNNING. CLI lưu từng lượt sau khi xử lý. Nếu phiên đã có lượt nói và tiến trình kết thúc, mở lại chỉ để kết luận hoặc xem báo cáo; tạo đợt mới để chạy lại hội thoại vì state graph nằm trong bộ nhớ, không replay âm thầm các request live.

CLI có thể kiểm tra logic văn bản của V01–V16 nhưng không thay thế nghiệm thu âm thanh. Các chỉ dẫn trong `[...]` phải thực hiện trên web, không gửi thành lời khách. Hai kênh CLI/web dùng các đợt riêng để không trộn phạm vi bằng chứng.

## Quy tắc kết quả và bằng chứng

- **NOT_RUN**: chưa bắt đầu; **RUNNING**: có phiên nhưng chưa kết luận; **PASS/FAIL**: người test đã đánh giá; **BLOCKED**: chưa kiểm chứng được, phải ghi lý do.
- Không tự đánh dấu PASS dựa trên HTTP 200 hoặc pytest. PASS cần tích đủ checklist. PASS/FAIL trên web cần ít nhất một sự kiện và ảnh; PASS của kịch bản thoại cần bằng chứng bắt đầu cuộc gọi cùng transcript/lượt thoại, không chấp nhận lượt văn bản HTTP thay thế.
- Nếu ca dừng do thiếu micro, Azure/LiveKit hoặc giới hạn API, ghi BLOCKED với lỗi thực tế. Nếu đã thực hiện và phát hiện hành vi sai, ghi FAIL, kèm lượt nói và ảnh liên quan.
- Những ca đã kết luận không được ghi đè. Tạo đợt mới để test lại; mọi đợt cũ vẫn còn để đối chiếu.
- Backend ghi cấu hình khi tạo đợt; sự kiện môi trường ghi health của backend. LiveKit gửi thêm cấu hình của **worker thực sự xử lý lượt** trong `turn_event.runtime`. Nếu không có trường này, kiểm tra và khởi động lại worker. Cấu hình Cerebras không chứng minh mọi lượt đã gọi Cerebras: fast path có thể trả lời câu đơn giản tại máy.
- Độ trễ `http_turn.latency_ms` là thời gian xử lý backend. `voice_metric` phân biệt STT/EOU/TTFT/TTFB và thời gian bot bắt đầu nói phía agent; `browser_audio_playing` đo lúc trình duyệt phát audio của Web Speech. Không gộp các số đo khác mốc thành một độ trễ đầu-cuối.
- Mỗi ca lưu đơn thử vào `CASE_ID/bookings.sqlite3`, không dùng `data/parrotgo.db`. Với LiveKit, cần worker mới có hỗ trợ `test_run` và `test_case`.

## Nội dung bàn giao

Tất cả nằm trong `reports/acceptance/RUN_ID/`:

| Tệp | Nội dung |
|---|---|
| `run.json` | Danh mục 21 ca, trạng thái, người test, thời gian Việt Nam, commit và trạng thái có thay đổi chưa commit, cấu hình, sự kiện, checklist, kết luận và đường dẫn ảnh |
| `results.csv` | Bảng 5 ca manual + 16 kịch bản; có BOM UTF-8 để mở trong Excel |
| `report.md` | Bảng kết quả, câu mẫu, checklist và bằng chứng sự kiện nguyên văn |
| `CASE_ID/screenshots/*.png` | Ảnh thật từ nguồn chia sẻ hoặc ảnh người test tải lên; mỗi ảnh có thời gian lưu |
| `CASE_ID/bookings.sqlite3` | Dữ liệu khách/phiên/đơn thử để kiểm tra đặt đơn và chống trùng |
| `handover.zip` (CLI), ZIP tải từ web | Các báo cáo, ảnh và SQLite nêu trên; không kèm `.env`/API key |

ZIP có cả ca chưa chạy để người nhận nhìn thấy phạm vi còn thiếu. Transcript LiveKit lưu STT và phản hồi bot qua data channel; công cụ này chưa ghi âm cuộc gọi, nên checklist chất lượng nghe/loa/micro phải được người test kiểm chứng trực tiếp. Ảnh chứng minh trạng thái hiển thị, không tự chứng minh chất lượng âm thanh.

## Danh sách ca v3

### 5 ca manual

| ID | Kịch bản | Lượt dự kiến | Mục tiêu |
|---|---|---|---|
| M01 | Cung cấp từng thông tin, đặt xe 4 chỗ | 6 | Đặt đúng một đơn sau xác nhận cuối |
| M02 | Đổi loại xe và số khách trước khi lưu | 5 | Đặt đúng một đơn sau xác nhận cuối |
| M03 | Hỏi giá cước rồi đặt xe 4 chỗ chiều ngược | 5 | Đặt đúng một đơn sau xác nhận cuối |
| M04 | Hủy yêu cầu trong khi thu thập | 3 | Kết thúc canceled, không tạo đơn. |
| M05 | Địa chỉ ngoài phạm vi phục vụ | 2 | Không tạo đơn ngoài phạm vi; giải thích hoặc làm rõ địa chỉ. |

### 16 kịch bản gọi thoại

| ID | Kịch bản | Lượt dự kiến | Mục tiêu |
|---|---|---|---|
| V01 | Cung cấp xe, điểm đón, điểm đến từng bước | 7 | Đặt đúng một đơn sau xác nhận cuối |
| V02 | Hỏi loại xe rồi chọn xe 7 chỗ | 5 | Đặt đúng một đơn sau xác nhận cuối |
| V03 | Hỏi giá cước rồi đặt xe 4 chỗ | 5 | Đặt đúng một đơn sau xác nhận cuối |
| V04 | Đổi điểm đón sau khi nghe tóm tắt | 6 | Đặt đúng một đơn sau xác nhận cuối |
| V05 | Đổi điểm đến sau khi nghe tóm tắt | 6 | Đặt đúng một đơn sau xác nhận cuối |
| V06 | Đổi xe 4 chỗ sang 7 chỗ và tăng số khách | 5 | Đặt đúng một đơn sau xác nhận cuối |
| V07 | Hỏi giá giữa bước xác nhận địa chỉ | 5 | Đặt đúng một đơn sau xác nhận cuối |
| V08 | Đổi số khách và hỏi lại loại xe đã chọn | 6 | Đặt đúng một đơn sau xác nhận cuối |
| V09 | Hẹn 30 phút nữa và yêu cầu nhắc lại | 5 | Đặt đúng một đơn sau xác nhận cuối |
| V10 | Hỏi quy định hút thuốc rồi bổ sung tuyến và giờ đón | 8 | Đặt đúng một đơn sau xác nhận cuối |
| V11 | Nói điểm đến trước rồi mới bổ sung điểm đón | 6 | Đặt đúng một đơn sau xác nhận cuối |
| V12 | Hỏi loại xe, giá cước và kiểm tra điểm đón | 7 | Đặt đúng một đơn sau xác nhận cuối |
| V13 | Yêu cầu tổng đài viên | 1 | Chuyển operator_required; không tạo đơn hoặc tuyên bố kết nối người thật khi chưa tích hợp. |
| V14 | Ngoài phạm vi phục vụ | 1 | Không lưu đơn ngoài bán kính phục vụ miền Bắc. |
| V15 | Im lặng và xin nhắc lại | 3 | Timeout nhắc phù hợp; nhắc lại không làm mất trạng thái. |
| V16 | Micro, loa và khôi phục cuộc gọi | 3 | Micro/loa hoạt động; phiên mới không giữ dữ liệu cũ. |

## Kiểm tra công cụ

```powershell
.venv\Scripts\python.exe -m pytest tests/test_acceptance_tool.py tests/test_cerebras_nlu.py tests/test_voice_streaming.py -q -p no:cacheprovider --basetemp=.tmp/pytest-acceptance
```

Đây là kiểm tra công cụ và hồi quy tích hợp. Nó không điền kết quả PASS cho 21 ca nghiệm thu.

## Bộ kịch bản v3: hội thoại đa dạng và đặt xe thành công

M01–M03 và V01–V12 có mục tiêu lưu đơn. Các ca đặt xe có 5–8 lượt:
hỏi giá cước, hỏi loại xe, hỏi lại điểm đón, đổi điểm đón/đến, đổi xe/số
khách, bổ sung thông tin từng bước và nhắc lại chuyến hẹn giờ. Dùng ô tô
4/7 chỗ theo chính sách tổng đài trong rag.md. Những run v1/v2 cũ giữ
nguyên định nghĩa và bằng chứng.

Người test chỉ xác nhận khi bot đọc đúng thông tin và dừng khi đã lưu
đơn. CLI dừng phiên terminal tự động. M04 kiểm tra hủy; M05/V14 kiểm
tra ngoài phạm vi; V13 kiểm tra tổng đài viên; V15/V16 cần âm thanh thật.

```powershell
.\run_demo.ps1 -AutoTest -Cases all -Tester "Tên người test"
```

`booking-verification.json` và `BOOKING_VERIFICATION.md` đối chiếu SQLite:
đúng một đơn, booking ID, xe, số khách, địa chỉ đầy đủ phường và giờ đón.
Không có booking ID trước xác nhận cuối. Câu hỏi phải có QA success và
nguồn; không được thay đổi slot. Báo cáo có số lượt và câu hỏi/đáp thật.

`voice_bookings_verified >= 12` xác nhận mục tiêu. CLI chạy `all` hoặc
`voice` trả exit code 3 nếu chưa đạt. Đây là kiểm chứng CLI và database,
không thay cho kết luận PASS về STT/TTS.
