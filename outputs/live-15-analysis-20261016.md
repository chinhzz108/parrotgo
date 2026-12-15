# Phân tích 15 ca FAIL live

Đối chiếu ngày 16/10/2026 từ bộ 50 ca tổng hợp `model-v2-live-six-causes-v2`. Không gọi API mới, không sử dụng transcript khách. Kết quả gốc giữ nguyên **35 PASS / 15 FAIL**.

## Kết luận

**15 ca cùng vướng một điểm nghẽn địa chỉ ở prelude; chưa có bằng chứng đây là 15 lỗi NLU.** Cả 15 lần model đưa đúng `destination = "12 Cầu Giấy, Hà Nội"`, giữ đúng source. Cả 15 lần resolver đưa địa chỉ này về trạng thái `needs_clarification / need_place`, định dạng chỉ còn `Phường Cầu Giấy, Thành phố Hà Nội`. Trường `raw` vẫn giữ địa chỉ gốc; thông tin không bị xóa khỏi toàn bộ state, nhưng chưa được giải quyết thành địa chỉ dùng để đặt xe.

- **5 ca** chạy câu mục tiêu trong ngữ cảnh cần làm rõ địa chỉ, khác ngữ cảnh `destination_pending` yêu cầu. Các kiểm tra riêng ở lượt mục tiêu đều không lỗi.
- **10 ca** dừng ở trình trả lời kiểm thử trước câu mục tiêu: 4 ca cần địa chỉ đến đã xác nhận và 6 ca cần xác nhận toàn chuyến.
- Không có `nlu_error` trong các lượt đã chạy của 15 ca. Mọi snapshot SQLite trong trace đều có 0 booking; không thấy đặt xe sai ở đây. Điều này không chứng minh an toàn của các bước chưa chạy.

## Chuỗi nguyên nhân đã có bằng chứng

1. Model hiểu câu `Tôi muốn đến 12 Cầu Giấy, Hà Nội.` thành intent `provide_info`, slot destination đầy đủ. Điểm lệch không nằm ở extraction này.
2. [Map resolver](../src/services/map_resolver.py) gọi `simplify_search_address(raw)`. [Driver address](../src/services/driver_address.py) bỏ số nhà đầu chuỗi: `12 Cầu Giấy, Hà Nội` → `Cầu Giấy, Hà Nội`.
3. Cả 15 cassette ghi nhận Autocomplete HTTP 200 cho truy vấn đã rút gọn đó. Ứng viên đầu là **Phường Cầu Giấy**. Đây là phản hồi hợp lệ nhưng không đủ cụ thể; chưa có bằng chứng provider sẽ trả gì nếu gửi nguyên địa chỉ. Không thể quy hết lỗi cho Vietmap.
4. [Vietmap V4](../src/services/vietmap_v4.py) gọi `input_level(query, candidates[0])` bằng **chuỗi tìm kiếm đã rút gọn**, rồi trả `AMBIGUOUS / need_place` trước Place API vì chuỗi khớp tên phường. Probe offline bằng chính components đã ghi cho kết quả: input gốc là `place`, input rút gọn là `ward`.
5. Resolver chỉ gọi `result_to_driver_address(result, raw, role)` ở nhánh `SUCCESS`; nhánh này không chạy. Cơ chế giữ chi tiết số nhà ở đó không cứu được tình huống hiện tại.
6. AddressBridge thêm provenance `NEEDS_CLARIFICATION`, giữ kết quả nền. Nó không phải nơi đầu tiên biến địa chỉ thành cấp phường; bật bridge không tự giải quyết lỗi này.
7. Bot hỏi tên địa điểm/đường tại phường thay vì tiến tới xác nhận địa chỉ. Hỏi lại khi chưa đủ bằng chứng địa lý là đúng về an toàn, nhưng câu hỏi chưa phản ánh rõ khách đã cung cấp số nhà/tên đường và hệ thống đang gặp nhập nhằng đường–phường.

## Đối soát đủ 15 ca

“Chạy lệch cảnh” = đã chạy câu mục tiêu, chỉ có lỗi context. “Chưa chạy” = driver dừng ở câu trả lời prelude; không đánh giá được ý định mục tiêu.

| Nhóm mục tiêu | destination_pending | destination_confirmed | trip_confirmation | Tổng |
|---|---|---|---|---:|
| Hủy (`semantic_cancel`) | Chạy lệch cảnh | Chưa chạy | Chưa chạy | 3 |
| Nói lại + đổi xe (`correction_09`) | Chạy lệch cảnh | Chưa chạy | Chưa chạy | 3 |
| Hỏi sức chứa + chọn xe (`correction_10`) | Chạy lệch cảnh | Chưa chạy | Chưa chạy | 3 |
| Nghe lại thông tin (`confirmation_10`) | Chạy lệch cảnh | Chưa chạy | Chưa chạy | 3 |
| Xã giao có ngày (`qa_08`) | Chạy lệch cảnh | Không có trong slice | Chưa chạy | 2 |
| Đổi giờ thành đi ngay (`correction_06`) | Không FAIL trong slice | Không có trong slice | Chưa chạy | 1 |
| **Tổng FAIL** | **5** | **4** | **6** | **15** |

ID đầy đủ là tên nhóm ghép `_` với tên cột; danh sách, số event và mã lỗi từng ca nằm trong [đối soát JSON](../reports/live-15-analysis-20261016.json).

Năm lượt mục tiêu quan sát được:

| Ca | Model/state thực tế | Giới hạn kết luận |
|---|---|---|
| `semantic_cancel_destination_pending` | Intent cancel, action confirm_cancel, state cancel_pending | Chưa ở destination_pending đúng kỳ vọng |
| `correction_09_destination_pending` | repeat_request + change_info, control repeat, vehicle oto_7_cho; phản hồi đọc xe mới rồi nhắc câu đang hỏi | Chưa ở destination_pending đúng kỳ vọng |
| `correction_10_destination_pending` | ask_question + provide_info, giữ câu hỏi xe 4 chỗ, vehicle oto_7_cho; có trả lời sức chứa | Chưa ở destination_pending đúng kỳ vọng |
| `confirmation_10_destination_pending` | repeat_request/control repeat, không trích xuất địa chỉ mới | Chưa ở destination_pending đúng kỳ vọng |
| `qa_08_destination_pending` | chit_chat, không có slot update; kiểm tra giữ nguyên thời gian đạt | Chưa ở destination_pending đúng kỳ vọng |

## Vì sao bộ kiểm thử làm điểm nghẽn lan thành 15 FAIL

[Sandbox](../src/testing/robustness/engine.py) offline nạp `map_fixtures.json` với địa chỉ tổng hợp đã đánh dấu verified. Live không nạp fixture đó và phải giải địa chỉ bằng provider. Prelude dùng cùng một destination cho nhiều nhóm, nên một vấn đề địa chỉ che mất nhiều mục tiêu NLU độc lập. Kết quả offline không xác nhận địa chỉ này sẽ đạt cùng state khi dùng bản đồ thật.

Ở 10 ca dừng sớm, `_safe_answer` xử lý cả `clarify_address` như tình huống có thể trả lời “Đúng rồi”. Nó kiểm tra formatted chứa `12 Cầu Giấy`, không thấy và ném `Refuse to confirm incorrect address candidate`. Dừng là phù hợp để tránh đồng ý bừa, nhưng mã `dialogue:incorrect_confirmation_candidate` dễ làm người đọc nghĩ bot đã yêu cầu xác nhận một ứng viên sai. Trace thực tế là bot **đang hỏi thêm địa điểm**, không yêu cầu xác nhận phường làm điểm đến. Đây là hạn chế phân loại/điều khiển của harness, bên cạnh lỗi resolver.

## Đề xuất sửa theo thứ tự

1. **Resolver: giữ riêng input gốc và truy vấn tìm kiếm.** Không dùng truy vấn đã bỏ số nhà để quyết định khách chỉ cung cấp phường. Tìm nguyên địa chỉ trước; nếu cần truy vấn giản lược, giữ nguyên vai trò/chi tiết khách đã nói. Khi chỉ có ứng viên hành chính, tiếp tục xác minh đường/địa điểm hoặc hỏi rõ nhập nhằng. Không ép `extracted`, tự ghép số nhà vào phường hay lấy tâm phường làm địa chỉ đã xác minh. Thêm regression từ cassette cho cả địa chỉ nhà–đường và câu chỉ nêu phường, có/không bridge.
2. **Harness: phân biệt hỏi bổ sung với hỏi xác nhận.** Với `need_place`, không trả “Đúng rồi”. Cho phép bước bổ sung được khai báo trước từ dữ liệu tổng hợp độc lập; không đủ thông tin thì dừng setup với lý do rõ. Tách `setup_failed`, `target_not_run`, `target_assertion_failed`; giữ nguyên kết quả gốc và kỳ vọng nghiệp vụ. Không đổi FAIL thành PASS vì nhận ra lỗi setup.
3. **Dữ liệu nghiệm thu: giảm phụ thuộc vào một địa chỉ.** Chuẩn bị nhiều prelude tổng hợp đã kiểm tra bằng provider, có cả tên đường trùng tên hành chính. Tách báo cáo NLU/state dùng SDK fixture được review khỏi báo cáo tích hợp bản đồ live. Không thêm verified fixture vào live để lách resolver.
4. **Chạy lại sau sửa:** replay cassette để kiểm tra hồi quy và guard trước, sau đó live các ca bị ảnh hưởng trong đúng context. Truy vấn mới chỉ được replay khi cassette khớp; nếu chưa có phản hồi thì ghi NOT_RUN hoặc chạy live có ngân sách, không mượn phản hồi truy vấn cũ. Vẫn cần kiểm tra đầy đủ xác nhận/SQLite; chưa kết luận 139 ca cũ đã hết lỗi.

## Kiểm chứng của lần phân tích

Chạy `.venv\Scripts\python.exe -X utf8 .tmp/analyze_live_15.py`: đạt các assertion đối chiếu 15 trace/cassette, source/slot nguyên gốc, phân loại gốc–rút gọn, HTTP 200, trạng thái clarification, 5 lượt mục tiêu/10 lượt chưa chạy, không booking và không nlu_error trong trace. Kết quả [JSON](../reports/live-15-analysis-20261016.json). Chặn socket connect trong probe, không gọi API mới. Lần chạy script đầu thiếu đường dẫn import `src`; đã sửa sys.path rồi chạy thành công. Không chạy lại suite ứng dụng vì chỉ phân tích và thêm tài liệu/bằng chứng; không sửa code runtime.

Nguồn gốc: [summary](../reports/robustness/model-v2-live-six-causes-v2/summary.json), [results](../reports/robustness/model-v2-live-six-causes-v2/results.jsonl), trace/cassette dưới thư mục `cases` của cùng run. Không đổi kết quả hay oracle lịch sử.
