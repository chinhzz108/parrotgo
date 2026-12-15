# Kiểm tra mức độ khắc phục lỗi cuộc gọi hiện tại

Thời điểm: 16/10/2026 10:49, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Đối chiếu mã nguồn trong working tree hiện tại với các nhóm lỗi của `parrotgo_data_user`, chạy lại kiểm thử để đánh giá đã sửa được đa số lỗi hay chưa. Đây là tác vụ kiểm tra; không triển khai bản vá nghiệp vụ.

Kết luận: đã có hiệu quả rõ trên nhiều cơ chế lỗi hẹp, với **5/6 cơ chế được probe đạt kỳ vọng mới**. Tuy nhiên, chưa đủ cơ sở xác nhận đa số sự cố trong cuộc gọi thực tế đã hết. Các tình huống hội thoại còn lỗi tái hiện được trên code hiện tại, bao gồm một lỗi phân loại sửa xe thành địa chỉ xảy ra trước model.

Kiểm kê lại 7 CSV và SHA-256 khớp toàn bộ [kiểm kê trước](../../outputs/call-analysis-20261015/metrics.json): 90 phiên, 1.127 dòng transcript, 260 audit, 7 booking, 33 tin nhắn chữ, 23 gap, không có booking audit. Transcript gồm 316 customer final, 504 bot final, 3 operator final; không tính interim thành lượt độc lập. Đối chiếu snapshot đã lọc thông tin riêng của C047/C068/C072/C074/C079/C082 và tái sử dụng [phân tích diễn biến](../../outputs/call-analysis-20261015/analysis.md) cùng [phân tích cơ chế](../../outputs/call-analysis-20261015/safe-remediation.md) sau khi xác minh nguồn không đổi. Mã Cxxx theo thứ tự `calls.csv`, không phải định danh khách.

## Hành vi trước và sau

Các thay đổi ứng dụng trong bảng là code đã có trước tác vụ kiểm tra này.

| Nhóm lỗi lịch sử | Kết quả đối chiếu code và kiểm thử hiện tại | Mức kết luận |
|---|---|---|
| Chọn xe ngắn, C074/C082 | `fast_extract.py:37` nhận 4/7/bốn/bảy theo focus vehicle_type; test kiểm tra không áp dụng nhầm ở focus địa chỉ | Đã sửa cơ chế cụ thể |
| Đồng ý ngập ngừng, C048/C049 | `reply_polarity.py`, address dialogue và fast path nhận biến thể đồng ý mà không sinh địa chỉ; delivery guard vẫn còn | Đã sửa biến thể đã tái hiện; không bảo đảm mọi cách nói |
| Kẹt ngoài vùng, C068/C079 | `map_resolver.py:131` bỏ augment với địa chỉ bị bác ngoài vùng; truy vấn mới tới map, không giữ tỉnh cũ. Reducer theo dõi tiến triển và đề nghị hỗ trợ sau ba lượt | Đã sửa cơ chế giữ tỉnh cũ; chưa nghiệm thu nguyên cuộc gọi bằng provider thật |
| Chọn đặt mới kèm yêu cầu, C056/C080/C086/C088 | `resume_choice` tách lựa chọn/phần nội dung; endpoint xử lý phần sau một lần sau khi chọn thành công | Đã sửa cơ chế cụ thể |
| Yêu cầu sửa chuyến chưa xong, C047/C072 | `pending_address_edits` trong reducer chặn xác nhận chuyến cũ và readiness; test sửa địa chỉ cùng đổi xe đạt | Đã có guard quan trọng; chưa đủ đóng toàn nhóm mất/giảm chi tiết địa chỉ |
| POI sai ngữ cảnh, C025/C046/C047/C051/C084 | Có AddressBridge và xác nhận ứng viên. Nhưng `session_city` vẫn không được dùng như gợi ý trong resolver gốc; còn nhánh lấy ứng viên đầu tại `map_resolver.py:172,183` | Còn thiếu; bật Bridge không chứng minh chọn đúng POI |
| Giá/khoảng cách/hành lý, C014/C031/C081/C082 | Cách hỏi km đã vào route tool; có trả lời rõ chưa có tổng cước; vali được chuyển sang FAQ hành lý | Sửa routing và minh bạch hơn; chưa có tính tổng cước, chưa đánh giá FAQ production trong lần này |
| Yêu cầu người hỗ trợ, C068/C075/C080/C082 | NLU ưu tiên yêu cầu gặp người rõ ràng, policy chuyển operator_required | Sửa nhận intent; chưa kiểm chứng thời gian chờ hoặc kết nối nhân viên thực tế |
| Rate limit, C088 | Có cooldown, giữ câu hỏi/state, thông báo retry_after; test SDK mock đạt | Sửa phục hồi; không chứng minh hết HTTP 429 hoặc tăng hạn mức provider |
| STT, ngắt lời, lời bot bị cắt | Có guard và test mô phỏng; snapshot không có audio/delivery đủ để replay tương đương | Chưa thể đánh giá chất lượng âm thanh thực tế |

## File/module đã thay đổi

Chỉ bổ sung bằng chứng và báo cáo, không sửa source ứng dụng hoặc test có sẵn:

- [Kết quả sáu probe cơ chế và hai đối chứng](../../reports/call-fix-review-20261016-probes.json), [script tái hiện](../../reports/call-fix-review-20261016-probe.py).
- [Probe phân biệt mock và routing trước provider](../../reports/call-fix-review-20261016-routing.json), [script UTF-8](../../reports/call-fix-review-20261016-routing.py).
- [JUnit toàn suite](../../reports/call-fix-review-20261016-pytest.xml).
- [1.000 ca mới](../../reports/robustness/call-fix-review-20261016-on/index.html), [nhóm lỗi](../../reports/robustness/call-fix-review-20261016-on/failures.md).
- [15 ca bổ sung](../../reports/robustness/call-fix-review-20261016-supplemental/index.html).
- [So sánh status/fingerprint với baseline](../../reports/call-fix-review-20261016-comparison.json).
- Báo cáo mới này; file tạm riêng trong `.tmp/call-fix-review-20261016/`.

## Quyết định kỹ thuật và lý do

Không dùng số pytest PASS để suy ra tỷ lệ khách gọi thành công. Bộ 1.000 ca là 100 mẫu hành vi nhân 10 ngữ cảnh, không phải replay 1.000 cuộc gọi khách. Sáu probe chỉ là sáu cơ chế hẹp: đồng ý ngập ngừng, số chọn xe, resume kèm nội dung, thay địa chỉ ngoài vùng, routing khoảng cách và gợi ý thành phố phiên. Năm probe đầu đạt; gợi ý thành phố chưa đạt. Hai đối chứng về focus/delivery đạt. Không quy 5/6 thành phần trăm lỗi thực tế đã sửa.

Những lỗi còn tái hiện trong đợt mới:

- `correction_09_fresh`: câu tổng hợp yêu cầu nói lại rồi đổi xe bảy chỗ làm thay điểm đón, không đổi xe. Sau khi tách điều khiển, `focused_reply` tại `address_dialogue.py:33` nhận cụm đổi sang quá rộng, trước fast path xe. Probe đặt mode Groq nhưng chặn `extract_live` vẫn thấy lỗi này với 0 lần gọi provider: không chỉ là chất lượng model hay parser mock.
- `confirmation_10_fresh`: yêu cầu nghe lại thông tin bị mock ghi vào pickup; toàn nhóm có 10 ca đổi pickup/destination ngoài ý định.
- `qa_08_fresh`: câu xã giao có từ chỉ ngày làm thay slot thời gian trong mock. Nhóm này có 10 ca.
- `correction_06_fresh`: yêu cầu đổi giờ sang ngay bây giờ đi thành hỏi đáp trong mock. Nhóm có 4 ca; probe mode Groq đi tới provider nên chưa thể kết luận provider thật sẽ sai tương tự.
- Supplemental vẫn lỗi một cách diễn đạt hủy yêu cầu và chuỗi nhiễu bị coi là địa chỉ.

Ngoài lỗi đổi xe nêu trên, probe mode Groq cho yêu cầu nghe lại và câu nhiễu đi tới provider đã chặn; không có câu trả lời model để đánh giá. Không diễn giải các lỗi mock này là bằng chứng live mắc cùng lỗi.

Đã đọc lại kết quả cũ: stress 55.119 PASS/44.868 FAIL/13 BLOCKED; live 34 PASS/16 FAIL/30 NOT_RUN. Đây là bằng chứng lịch sử, không chạy lại trong tác vụ này. Live có các prelude/ứng viên không khớp kỳ vọng; không coi 16 ca là 16 nguyên nhân hoặc lỗi commit độc lập. Không dùng tỷ lệ stress/live này làm tỷ lệ lỗi cuộc gọi khách đã sửa.

## Kiểm thử

Dùng `.venv/Scripts/python.exe -X utf8`. Trước import đặt `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH` và `ADMISSION_DB_PATH` riêng dưới `.tmp/call-fix-review-20261016/`. Pytest pin `ADDRESSBRIDGE_MODE=off`; robustness chọn on rõ ràng, DB/cache riêng từng ca và chặn mạng. Provider trong probe/pytest bị mock; không gọi API live.

1. `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/call-fix-review-20261016/pytest --junitxml=reports/call-fix-review-20261016-pytest.xml`: **657 PASS, 0 FAIL**, 121,89 giây; hai deprecation warning từ dependency Google/Chroma.
2. `python .tmp/call-fix-review-20261016/probe.py`: **5/6 cơ chế đạt, 1 chưa đạt; 2/2 đối chứng đạt**, 7/7 hash/số dòng nguồn khớp. Script bản bàn giao ở `reports/call-fix-review-20261016-probe.py`; mã exit 0 chỉ cho biết probe chạy xong, không có nghĩa mọi quan sát đạt.
3. `python -m src.testing.robustness run --profile regression --addressbridge on --run-id call-fix-review-20261016-on --output reports/robustness`: **861 PASS/139 FAIL/1.000**, 0 request mạng, exit 1 đúng vì còn FAIL. Trong 139 ca, 100 ca không tới prelude cancel_pending; 39 ca lỗi nằm ngoài nhóm đó. Toàn bộ 1.000 status/fingerprint khớp baseline `regression-current-v11`; không thiếu/thừa ca. Không gọi 139 FAIL là 139 nguyên nhân độc lập.
4. `python -m src.testing.robustness run --profile regression --input src/testing/robustness/supplemental.v1.jsonl --addressbridge on --run-id call-fix-review-20261016-supplemental --output reports/robustness`: **13 PASS/2 FAIL/15**, 0 request mạng, exit 1.
5. `python .tmp/call-fix-review-20261016/routing.py`: 8 quan sát, bốn câu tổng hợp trong hai mode; mọi đường provider bị chặn. Lần thử trước qua stdin PowerShell làm sai mã hóa tiếng Việt, đã loại khỏi kết luận và giữ riêng `reports/call-fix-review-20261016-routing-invalid-input.json`. Chạy lại bằng file UTF-8 và lưu input trong JSON để kiểm tra; không thay oracle hoặc assertion.

Không chạy lại 100.000 biến thể vì 1.000 ca mới đã tái hiện đầy đủ fingerprint baseline, không có bản vá mới cần stress thêm. Không chạy provider/audio/VPS vì nhiệm vụ là kiểm tra source local, không yêu cầu gọi dịch vụ thật. Không đo p95 âm thanh: cả 260 audit lịch sử không có latency; timestamp transcript không thay được số đo đó.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi ứng dụng, HTTP API, schema, seed, `.env`, cấu hình provider hoặc image vận hành. Không đọc/xuất key hoặc đưa transcript/PII vào bằng chứng mới. Bảy CSV nguồn không đổi. Các câu trong probe và trace mới là dữ liệu tổng hợp của bộ test.

Bảo toàn các sửa đổi/untracked đã có trong working tree. Không commit, push, triển khai hoặc thay branch protection. Kết luận áp dụng cho source local đã kiểm tra; chưa xác minh process/VPS hiện chạy đúng snapshot này. Bảy booking lịch sử đều `dispatch_status=not_integrated`, không chứng minh có tài xế nhận chuyến.

## Hạn chế còn lại và cách hoàn tác

Ưu tiên sửa tiếp: chặn nhánh địa chỉ nhận lệnh đổi xe; bảo toàn slot với nghe lại/nhiễu/hủy rõ ràng và sửa nhiều ý; kiểm thử gợi ý thành phố theo từng đầu chuyến cùng POI mơ hồ. Sau đó cần nghiệm thu provider/audio/handoff thật với trace thích hợp để đánh giá số lượt lặp, thời gian chờ và tính đúng địa chỉ.

Không có nhãn lỗi đầy đủ theo từng lượt, audio và phiên bản runtime của toàn bộ cuộc gọi cũ, nên không tính được tỷ lệ sự cố lịch sử đã khắc phục. Không replay nguyên văn transcript khách hoặc gửi dữ liệu khách sang provider. Không khẳng định đã sửa hết nhóm giảm độ cụ thể địa chỉ hay các biến thể đồng nghĩa vô hạn.

Hoàn tác tác vụ kiểm tra bằng xóa riêng báo cáo này, các file `reports/call-fix-review-20261016-*`, hai thư mục run mới `reports/robustness/call-fix-review-20261016-on/` và `reports/robustness/call-fix-review-20261016-supplemental/`, cùng thư mục tạm riêng. Không cần hoàn tác code hoặc database vận hành; giữ toàn bộ bằng chứng và thay đổi có trước.
