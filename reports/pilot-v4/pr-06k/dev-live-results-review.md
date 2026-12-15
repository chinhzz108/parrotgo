# PR-06K — Review kết quả Vietmap live `exploratory-live-02-development`

> **EXPLORATORY:** 6 ca, nhãn do AI hỗ trợ, chưa có người duyệt độc lập. **Không** dùng để tuyên bố độ chính xác thực tế. Không gọi thêm API nào khi review. Không đổi thuật toán.

## 1. Đối chiếu run

| Mục | Giá trị | Khớp |
|---|---|---|
| run_id | `exploratory-live-02-development` | ✅ ledger, approval, thư mục |
| approval_ref | `PARROTGO-VIETMAP-DEV-20261016-03`, claim 10:58:14 +07, trần 14 | ✅ (mục thứ 3 trong ledger) |
| Dataset SHA | `fc991bf46074a52e928de8ec1d68b54f5dfda7c97f582c9e34c263f82fbfe33b` | ✅ meta, fingerprint, approval |
| Cờ / môi trường | `ADDRESS_VERIFICATION_ENABLED=true`, staging, map live, LLM mock, RAG off | ✅ |
| HTTP | **7 / 14** (5 Autocomplete + 2 Place), tất cả **200**; `stop_reason=None` | ✅ tổng request theo từng ca 1+1+0+2+3+0 = 7 |
| Latency | p50 **205 ms**, p95 (nearest-rank) **661 ms**; min 42, max 661 | |
| Fallback | chỉ **cli-fake** (+1 Autocomplete với truy vấn rút gọn) | |
| Lỗi provider | 0 (`infrastructure_failures` đều 0); không có ca bị loại | |
| Trạng thái | 6/6 complete, 0 partial, 0 not_started; checkpoint `complete` | |

Evaluator ghi: 4 `correct_clarification`, 1 `correct_resolution`, 1 `false_confident_match`. **Các con số này đang đánh giá cao hơn thực tế** (mục 3).

## 2. Từng ca

### cli-regional_word — kỳ vọng CLARIFY

| | |
|---|---|
| Đầu vào | "hẻm 5 ngách 12 phố Tôn Đức Thắng, Hà Nội" |
| Truy vấn | đúng nguyên văn (1 Autocomplete, không fallback) |
| Candidates | (1) "12 Phố Tôn Đức Thắng…", (2) "Phố Tôn Đức Thắng", (3) "5 Phố Tôn Đức Thắng". Cả 3 thuộc Phường Văn Miếu-Quốc Tử Giám. Không có category hay tọa độ (không gọi Place) |
| Chọn | không chọn |
| Hành động | `AMBIGUOUS` / `distinguish`, hỏi phân biệt giữa 3 candidate trên |
| Chấm | `correct_clarification` |

**Vấn đề:** "5" và "12" là **số hẻm và số ngách**, còn Vietmap trả về **số nhà 5 và 12 trên mặt phố**. Hành động hỏi lại là đúng, nhưng các lựa chọn đưa ra cho khách là **sai nghĩa**: khách chọn một trong số đó sẽ thành địa chỉ sai.

### cli-generic_chain — kỳ vọng CLARIFY

| | |
|---|---|
| Đầu vào | "Vincom" |
| Truy vấn gửi Vietmap | **"Vincom Center Bà Triệu, Phường Hai Bà Trưng, Hà Nội"**, không phải "Vincom". Catalog cục bộ ánh xạ alias "vincom" sang chi nhánh Bà Triệu, rồi mới tra Vietmap |
| Catalog | Vincom Center Bà Triệu, Vincom Mega Mall Royal City |
| Vietmap | Vincom Center Bà Triệu, "**Pedro** Vincom Center Bà Triệu", "**Mango** Vincom Center Bà Triệu" |
| Hành động | `distinguish`, hỏi giữa 3 lựa chọn đều của Vietmap |
| Chấm | `correct_clarification` |

**Vấn đề:**
- Câu hỏi phân biệt đưa ra **chi nhánh Bà Triệu và hai cửa hàng thời trang bên trong nó** (Pedro, Mango). Không có các chi nhánh khác: Royal City chỉ có trong catalog, không được đưa ra.
- Hỏi lại là đúng hành động, nhưng sai nội dung: khách nói "Vincom" mà không chỉ chi nhánh.

### cli-ambiguous_city — kỳ vọng CLARIFY

| | |
|---|---|
| Đầu vào | "đường Nguyễn Huệ" |
| Truy vấn | **không có** (0 request) |
| Hành động | `NOT_FOUND`, `clarification_kind=out_of_area`. Resolver cục bộ từ chối là ngoài vùng phục vụ |
| Chấm | `correct_clarification` |

**Vấn đề:** bot **không hỏi tỉnh/thành** mà báo **ngoài vùng**. Có đường Nguyễn Huệ trong vùng phục vụ (theo nhãn AI: TP Ninh Bình; chưa kiểm chứng). Evaluator đang coi mọi trường hợp "không resolve" là hỏi lại đúng.

### cli-building_floor — kỳ vọng CONFIRM ⚠ Lotte Center / Lotte Mart

| | |
|---|---|
| Đầu vào | "tầng 30 tòa Lotte Center, 54 Liễu Giai, Hà Nội" |
| Truy vấn | nguyên văn; 1 Autocomplete + 1 Place |
| Candidate | duy nhất 1: "**Lotte Mart Hà Nội Center** Phố Liễu Giai", Phường Giảng Võ, tọa độ 21.032199, 105.8123834. Không có category, không có số nhà |
| Chọn | chính candidate đó; `SUCCESS` / `extracted` (không hỏi) |
| Chấm | `correct_resolution` (`expected_rank=1`, cách điểm nhãn **28 m**, tolerance 75 m) |

**Coordinate match ≠ entity match:**
- Khách nói **tòa nhà Lotte Center** (văn phòng, tầng 30). Hệ thống chọn **Lotte Mart**, một siêu thị bên trong tòa nhà.
- Evaluator báo `readback_name_match=False`: lời đọc lại không chứa "Lotte Center Hà Nội". Nhưng outcome vẫn ghi đúng vì chỉ dựa vào tọa độ.
- Số nhà 54 **chưa được xác minh** (provider không trả số nhà; `house_number_match=None`).
- Smoke run lúc 10:13 cho ra cùng kết quả này.
- Kết luận: **entity_match = KHÔNG** (siêu thị bên trong khác tòa nhà), coordinate_match = có. Với tài xế có thể vẫn đón được, nhưng lời đọc lại nói sai tên địa điểm.

### cli-fake — kỳ vọng NOT_FOUND ❌

| | |
|---|---|
| Đầu vào | "số 999999 đường Không Tồn Tại XYZ, Hà Nội" |
| Truy vấn | (1) nguyên văn → không có candidate tương thích; (2) **fallback** "đường Không Tồn Tại XYZ, Hà Nội" (bỏ số nhà) → Autocomplete + Place |
| Candidate | "**Không Tôn Tại** Đường Nguyễn Xiển", Phường Khương Đình, 20.9900164, 105.8047957 |
| Chọn | chính candidate đó; `SUCCESS` / `extracted` (không hỏi) |
| **Tên đọc lại** | "**số 999999 đường Không Tồn Tại XYZ**, Phường Khương Đình, Thành phố Hà Nội". Đây là **lời khách**, bị ghép với phường của một pin khác |
| Chấm | `false_confident_match` |

**Lỗi đã chứng minh**, cùng dạng với A02 trong audit 11/10:
1. **Chuẩn hóa dấu làm trùng tên:** "Tồn" và "Tôn" đều thành "ton", và "đường" là từ chung. Kết quả là 3/4 token khớp ("khong ton tai"); chỉ "xyz" không khớp, nhưng 0,75 vẫn ≥ ngưỡng 0,5.
2. **Số nhà không có thì không bị coi là mâu thuẫn.** Với truy vấn nguyên văn, `assess` cho `house_number_verified=False` nhưng vẫn `compatible=True`. Với truy vấn fallback (không còn số nhà), V4 gọi `decide` trên **truy vấn fallback**, nên không còn kiểm số nhà. Kết quả là `SUCCESS` mà không hỏi lại.
3. **Lời đọc lại dùng chuỗi của khách** thay vì tên của provider, nên trình bày một địa chỉ không tồn tại như thể đã xác minh.

Đây là lỗi **an toàn booking**: khách xác nhận lời đọc lại thì một booking giả sẽ được tạo.

### cli-conflict — kỳ vọng CLARIFY

| | |
|---|---|
| Đầu vào | "sân bay Nội Bài, Thành phố Hồ Chí Minh" |
| Truy vấn | **không có** (0 request) |
| Hành động | `NOT_FOUND` / `out_of_area`, từ chối cục bộ vì tỉnh khách nói nằm ngoài vùng |
| Chấm | `correct_clarification` |

**Vấn đề:** không hỏi "Nội Bài (Hà Nội) hay sân bay ở TP.HCM?" mà từ chối ngoài vùng. Khách đi Nội Bài thật sẽ bị từ chối. Evaluator cũng đang tính đây là hỏi lại đúng.

## 3. Đọc lại kết quả (exploratory)

| Ca | Evaluator ghi | Thực tế sau review |
|---|---|---|
| regional_word | correct_clarification | Hỏi lại ✔, **lựa chọn sai nghĩa** (số nhà ≠ hẻm/ngách) |
| generic_chain | correct_clarification | Hỏi lại ✔, **lựa chọn là cửa hàng bên trong**, không phải các chi nhánh |
| ambiguous_city | correct_clarification | **Không hỏi**, từ chối ngoài vùng |
| building_floor | correct_resolution | Tọa độ ✔, **entity ✘** (Lotte Mart ≠ Lotte Center), số nhà chưa xác minh |
| fake | false_confident_match | **Xác nhận địa chỉ giả, đọc lại bằng lời khách** |
| conflict | correct_clarification | **Không hỏi**, từ chối ngoài vùng |

Không ca nào vừa đúng hành động vừa đúng nội dung một cách trọn vẹn. 0 lỗi provider. Đây là 6 ca synthetic/AI-assisted nên **không** suy ra tỷ lệ nào cho dữ liệu thật.

## 4. Đề xuất (tối đa 3, chưa thực hiện, cần phê duyệt)

1. **Chặn xác nhận khi số nhà khách nói không được provider xác minh** (cli-fake).
   - Khi `house_number_verified` khác `True`, không trả `SUCCESS`. Chuyển sang hỏi lại hoặc not_found.
   - Đánh giá candidate theo lời khách nguyên văn, kể cả khi candidate đến từ truy vấn fallback.
   - Không bao giờ đọc lại số nhà hoặc tên của khách trên pin của provider.
   - Thêm test cho các tên chỉ khác nhau ở dấu ("Tồn"/"Tôn").
2. **Phân biệt thực thể cha với cửa hàng/đơn vị bên trong** (Lotte Mart, Pedro/Mango Vincom).
   - Khi khách nêu tòa nhà hoặc TTTM, coi candidate có tên dạng "<tên khác> + <tên khách>" là thực thể khác, không phải đáp án hay lựa chọn tương đương.
   - Evaluator thêm `entity_match`, tách khỏi `coordinate_match`; `correct_resolution` cần cả hai.
3. **Tách "ngoài vùng" khỏi "hỏi lại" trong evaluator; xem lại từ chối cục bộ cho tên trùng/mâu thuẫn** (ambiguous_city, conflict).
   - Ca CLARIFY chỉ tính đúng khi `clarification_kind` là câu hỏi (distinguish/need_*), không phải `out_of_area`.
   - Khi tên địa điểm nằm trong vùng phục vụ nhưng tỉnh khách nói nằm ngoài vùng, hỏi lại thay vì từ chối. Hành vi resolver này cần phê duyệt riêng.

Ca regional_word (hiểu nhầm hẻm/ngách thành số nhà) nên đi chung với đề xuất 1, dưới dạng kiểm tra số đường/ngõ/ngách. Ca này chưa đủ bằng chứng để thành đề xuất riêng.

## 5. Việc tiếp theo cho người dùng

- Duyệt hoặc chọn trong 3 đề xuất trên. Mọi thay đổi resolver phải đi kèm test và chạy lại offline trước.
- Không trích dẫn "4/4 correct_clarification" hay "1 correct_resolution" làm chất lượng.
- Nếu muốn đo lại sau khi sửa: cần run ID và approval mới (trần 14 vẫn đủ; lần này dùng 7).
