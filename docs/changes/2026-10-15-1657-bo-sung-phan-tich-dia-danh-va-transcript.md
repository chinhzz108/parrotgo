# Bổ sung phân tích hiểu địa danh, trả lời đón/đến và lịch sử STT

Thời điểm bắt đầu đối chiếu: 15/10/2026 16:57, Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Đối chiếu ba hiện tượng người dùng nêu với [báo cáo audit trước](2026-10-15-1551-kiem-toan-ai-agent-cuoc-goi-thuc-te.md): câu hỏi vị trí rồi sửa tên/địa bàn và trả lời đón/đến không được ghi nhận; lịch sử hiện nhiều bản lời nói chưa đầy đủ; khả năng bỏ lời thừa so với mất đầu vào khi ngắt lời. Phân tích bổ sung, chưa sửa runtime hoặc triển khai.

Ảnh được dùng để xác định kiểu hiện tượng, không chép nguyên cuộc hội thoại, thời điểm từng câu, địa chỉ khách hoặc hình ảnh vào repo. Các ca tái hiện dùng mẫu tổng hợp với địa danh công khai, DB thử riêng và provider stub. Không đọc database hoặc transcript vận hành.

## Hành vi trước và sau

Hành vi ứng dụng giữ nguyên. Báo cáo trước **chưa phân tích đủ nguyên nhân riêng của ba hiện tượng**. F12 nói về focus câu hỏi đầu; F04 nói về phần đầu chưa commit; F01 nói về partial mất final; F15 nói về callback audio. Chúng liên quan nhưng không thay thế các phát hiện dưới đây.

| Hiện tượng | Mức bao phủ của báo cáo trước | Kết quả bổ sung |
|---|---|---|
| Sửa tên địa danh, thêm khu vực, trả lời đi đến nơi vừa nhắc nhưng vẫn xác nhận cũ | Một phần, chưa có nguyên nhân trực tiếp | S01/S02/S05: local rule giữ sai phần dẫn, mẫu vai trò quá hẹp, phản bác phụ thuộc dấu câu |
| Lời khách thành nhiều dòng tạm rồi mới đầy đủ | Chưa phân tích lỗi gom dòng | S03: ID thiếu được thay bằng ID mới mỗi sự kiện; DB/UI không thể gộp |
| Có lúc bỏ lời thừa, có lúc dường như không nghe | Đã có vài cơ chế lọc/ngắt nhưng chưa phân biệt các tầng | S04: STT, controller, extraction và commit là các tầng riêng; lịch sử ghi trước controller |

### S01 — Local rule giữ cả phần dẫn lời thành địa danh, có thể đi trước LLM

Vị trí: [short_address](../../src/services/address_inputs.py#L11), [thứ tự extraction](../../src/services/nlu/extractor.py#L27), [clean_address_detail](../../src/services/address_refinement.py#L10), [resolver](../../src/services/map_resolver.py#L94).

`short_address` tìm tên trong danh sách KNOWN_PLACES ở bất kỳ vị trí nào của câu. Nếu thấy một tên và chưa xác định vai trò, nó giữ gần như cả câu thành `address_role_needed`; nếu đang hỏi một địa chỉ cụ thể, nó có thể giữ cả câu làm value/raw_full. Bộ bỏ từ đầu/cuối chỉ xử lý một tập EDGE_NOISE, không có mẫu “ý tôi là”. Hàm clean_address_detail phía resolver cũng chưa có mẫu này.

Tái hiện bằng địa danh Lăng Bác: mẫu có phần dẫn đính chính được giữ nguyên trong câu hỏi vai trò. Khi đã focus destination, phần dẫn vẫn tồn tại trong **query thực truyền vào map adapter**. Cùng hành vi xảy ra ở LLM_MODE=mock và groq vì local rule trả trước, không gọi LLM. Do đó không thể giải thích chung rằng LLM đã bỏ được mọi lời thừa.

Cấu trúc “tên địa danh ở khu vực” cũng được giữ nguyên, chưa tách thành tên và qualifier có kiểu. Khi chưa có vai trò, bot có thể hỏi đón/đến trên cả cụm. Giữ khu vực trong query không tự nó là lỗi — khu vực thường cần để phân biệt địa điểm. Thiếu sót là chưa phân biệt phần dẫn hội thoại với tên thật, chưa quản lý quan hệ địa danh/khu vực và ý định sửa câu hỏi vừa hỏi. Không nên sửa bằng cách xóa mọi từ sau tên địa danh, vì sẽ mất thông tin hữu ích.

**Riêng câu hỏi vị trí ban đầu chưa xác định được nguyên nhân thất bại từ ảnh.** Có đường QA tìm địa điểm. Probe câu hỏi về Hồ Tây đi đúng `ask_question`, không cập nhật booking slots, gọi map với query chỉ gồm tên địa danh và trả thành công khi map stub trả dữ liệu hợp lệ. Chưa chứng minh map live lần đó trả gì, lỗi provider hay transcript/context ban đầu khác. Cũng không kết luận đơn giản hệ thống không hỗ trợ hỏi địa điểm.

Một lần QA tra không ra rồi khách sửa tên không có trạng thái riêng “đang sửa truy vấn hỏi vị trí trước đó”. Câu sửa không còn dấu hỏi có thể vào nhánh thu thập địa chỉ/đặt xe theo focus hiện tại. Đây là ranh giới ngữ cảnh còn thiếu, khác với F12 chỉ nói focus lời chào.

Hướng sửa cần kiểm chứng: parser câu dẫn đính chính và truy vấn QA đang chờ; phân biệt sửa câu hỏi vị trí với sửa booking; giữ tên, khu vực và nguồn khách riêng; không cho local fast path giữ nguyên câu rõ ràng chứa lời dẫn/ý phủ định chưa được phân giải.

### S02 — Câu trả lời đón/đến bị giới hạn bởi regex và mất liên kết với địa danh vừa nhắc

Vị trí: [nhận vai trò](../../src/services/address_inputs.py#L15), [pending phrase reducer](../../src/core/nodes/state_reducer.py#L269), [policy confirm_booking](../../src/core/nodes/action_policy.py#L152), [test cũ](../../tests/test_voice_upgrade.py#L209).

Khi đang chờ vai trò, rule local chỉ nhận một số cách nói. Probe trên code hiện tại:

| Mẫu tổng hợp | Nhận vai trò bằng rule local |
|---|---|
| `điểm đến` | Có |
| `Đi đến đó` | Có |
| `Đi đến đó.` | Không |
| `Đi đến đấy.` | Không |
| `đón tại đó` | Không |
| `đón ở đó.` | Có |

Nhánh destination dùng `re.fullmatch` nhưng không có đuôi dấu câu như nhánh pickup. Cách nói “đấy” cũng không nằm trong mẫu “đó”. Test roundtrip hiện chỉ dùng `điểm đến`, nên không phát hiện các biến thể này. “Không nhận bằng rule local” chưa đồng nghĩa chắc chắn không được toàn hệ thống nhận: sau đó còn mock/provider. Nhưng hệ thống đã bỏ lỡ đường gắn chắc chắn câu trả lời với `pending_address_phrase`.

Đã tái hiện **có điều kiện** việc quay lại xác nhận cũ: tạo booking hợp lệ, giữ một địa danh mới chờ chọn vai trò, rồi stub NLU trả confirm và không có slot update. Reducer giữ slots cũ; policy thấy ready nên chọn confirm_booking cho thông tin cũ, dù pending phrase mới chưa được giải quyết. Rule policy chưa coi pending phrase là một quyết định bắt buộc phải giải quyết trước khi tiếp tục.

Điều này giải thích một đường code có thể tạo biểu hiện trong ảnh, nhưng chưa chứng minh provider của cuộc gọi thực đã trả đúng nhãn confirm. Nếu controller coi lời chen ngang là unclear/chit_chat mà không có slot, [recovery](../../src/services/voice_controller.py#L358) cũng có thể đọc lại câu đang chờ. Cần trace accepted input → NLU result → reducer → policy → playback để phân biệt hai đường; không gán nguyên nhân provider/recovery chỉ từ ảnh.

Hướng sửa: chuẩn hóa dấu câu và biến thể “đó/đấy/chỗ đó/tại đó”; liên kết câu trả lời với địa danh đang chờ theo response/revision/delivery; giữ quyết định này cho đến khi được giải quyết hoặc hủy rõ. Không mặc định giữ địa chỉ cũ khi câu trả lời vai trò chưa phân giải.

### S03 — STT phát bản tạm là bình thường, lưu mỗi bản thành dòng lịch sử riêng là lỗi nhận diện utterance

Vị trí: [worker transcript callback](../../src/livekit_agent.py#L264), [DAL upsert](../../src/db/dashboard_store.py#L269), [UI merge theo row id](../../src/web/static/js/dashboard.js#L251), [UI hiển thị tạm](../../src/web/static/js/dashboard.js#L296).

STT streaming gửi interim tăng dần rồi final là hành vi dự kiến. Agent không cần đợi cuối cả cuộc gọi mới hiện lời khách. Tuy nhiên một câu đang nói nên được cập nhật trong cùng mục hiển thị.

Trong SDK LiveKit local 1.8.6, `AgentActivity.on_interim_transcript` và `on_final_transcript` tạo `UserInputTranscribedEvent` không gán item_id; model event mặc định item_id=None. Worker dùng `event.item_id or 'user-'+time_ns()`, nên mỗi bản tạm nhận một ID khác. `append_transcript` chỉ cập nhật khi cùng room/track/item_id; vì ID khác, mọi bản thành hàng mới. Frontend merge theo row id rồi render từng hàng nên không có cơ sở gộp các bản này thành một câu. Hàng tạm cũ còn is_final=0 kể cả khi một hàng final mới đã được thêm.

Probe chạy **body callback thật lấy từ AST của worker**, dùng SQLite thật và bốn event tổng hợp:

- item_id=None như event SDK đang xét: **4 hàng**, gồm 3 interim và 1 final.
- Cùng một item_id trong cả utterance: **1 hàng final**, nội dung được cập nhật đủ.

Nhánh transcript riêng sau khi operator tiếp quản đã có biến UUID giữ đến final trong [DashboardVoice.transcribe](../../src/services/dashboard_voice.py#L100). Vì vậy không kết luận toàn bộ mọi nhánh transcript đều có lỗi như nhau.

Hướng sửa: adapter tạo và giữ stable utterance ID theo track/speaker và lifecycle nhận dạng, thay ID khi segment kết thúc; interim cập nhật cùng hàng và final chốt hàng. Có thể giữ event thô riêng cho debug, còn lịch sử hội thoại hiển thị một câu. Không gộp mọi hàng gần thời gian nhau hoặc giống prefix một cách mù quáng vì có thể nhập nhầm hai lượt thật.

### S04 — Bot có lọc lời thừa có giới hạn; có chữ trong lịch sử chưa chứng minh core đã xử lý chữ đó

Các tầng hiện tại:

1. Audio/VAD/STT nhận tiếng và tạo bản chữ. Thiếu final có thể gây F01; ngắt/phân đoạn có thể gây F04.
2. Controller có [backchannel/stop/content](../../src/services/voice_controller.py#L42), [echo heuristic](../../src/services/voice_controller.py#L71) và [kiểm tra transcript](../../src/services/voice_controller.py#L208). Tiếng đệm khi chồng bot, echo dài khớp nguyên văn, event lặp hoặc controller đã đóng có thể không được đưa vào core.
3. NLU có local rules bỏ vài từ đệm, [fast path](../../src/services/fast_extract.py), [làm sạch địa chỉ](../../src/services/address_refinement.py#L10), và LLM trích slot/câu hỏi khi đến được nhánh live. LLM được yêu cầu chọn dữ liệu nghiệp vụ trong toàn lượt, nhưng không bảo đảm bỏ đúng mọi nội dung phụ. Local rule có thể chặn trước như S01/S05.
4. Core có thể nhận input nhưng không tạo update, hoặc kết quả prepare bị hủy/không commit. Nhánh recovery sau chen ngang có thể giữ dữ liệu cũ và đọc câu đang chờ.

Probe xác nhận mẫu EDGE_NOISE được bỏ ở hai đầu; lời đệm overlapping được phân loại backchannel; cụm dài khớp lời bot được heuristic nhận như echo. Đây là cơ chế cụ thể, không phải khả năng hiểu hoàn hảo mọi câu lộn xộn.

Đặc biệt worker **lưu transcript dashboard trước khi gọi controller**. Probe một final được callback lưu vào DB dù controller đang closed và không gọi prepare. Vì vậy:

- Dòng `tạm` chỉ cho biết đã có bản chữ chưa chốt; không chứng minh đã có lượt nghiệp vụ.
- Dòng final cho thấy STT đã có bản chữ cuối của segment; vẫn chưa chứng minh controller đã chấp nhận, NLU đã trích đúng hoặc reducer đã commit.
- Nếu final có đủ ý nhưng bot không đổi đúng dữ liệu, không nên quy ngay thành micro không nghe. Cần xem lý do controller bỏ qua, slot update, turn token và commit.

Hướng chẩn đoán/sửa: có trace theo utterance_id/turn_id/response_id với các trạng thái final_received, accepted/discarded và lý do, extracted, prepared, committed/canceled. Không log thêm transcript hoặc thông tin khách vào log vận hành chỉ để có trace.

### S05 — Phản bác dạng câu hỏi có thể bị hiểu thành địa chỉ nếu STT đặt dấu chấm

Vị trí: [_has_question](../../src/services/nlu/rules.py#L72), [short_address](../../src/services/address_inputs.py#L21), [kiểm tra phủ định chỉ đầu chuỗi](../../src/services/address_inputs.py#L46), [question_clauses](../../src/services/utterance.py#L80).

Mẫu tổng hợp nhắc AEON Mall trong một câu phản bác “khu vực không có địa điểm ấy à” cho kết quả khác nhau chỉ vì dấu cuối:

- Dấu chấm: local rule nhận tên quen, tạo destination update/augment, value còn chứa nội dung phủ định và khu vực.
- Dấu hỏi: đi ask_question, không cập nhật slot.

Khách nói qua micro không kiểm soát dấu câu STT gán. Đây là lỗi phân loại ngữ nghĩa, không phải khách thiếu lịch sự hoặc nói không đúng cú pháp bot yêu cầu. Khi câu phản bác bị đem tra lại như địa chỉ hoặc chỉ được xử lý như FAQ rồi quay về câu hỏi cũ, bot có thể có cảm giác phớt lờ ý nghi ngờ của khách.

Hướng sửa: nhận dạng câu nghi vấn/phản bác theo cấu trúc lời nói và ngữ cảnh, không phụ thuộc dấu `?`; hỏi lại ý địa điểm hoặc xác minh mâu thuẫn, không âm thầm augment cụm phủ định vào địa chỉ. Cần giữ trường hợp câu hỏi thông tin không tự biến thành deny/confirm booking.

## File/module đã thay đổi

- Báo cáo bổ sung mới này; báo cáo audit trước được giữ nguyên.
- [Bằng chứng riêng](../../reports/agent-followup-20261015/): 19 probe, kết quả JSON/log, script tái hiện và kiểm tra báo cáo.
- Không sửa các module runtime, test hiện có, snapshot địa lý, seed hoặc cấu hình. Script tạm và DB thử nằm ở `.tmp/agent-followup-20261015/`. Bảo toàn file chưa theo dõi từ tác vụ trước và thư mục outputs có sẵn.

## Quyết định kỹ thuật và lý do

Tách việc nhận chữ, hiểu ý và commit để không kết luận “ngắt lời không nghe” từ một ảnh. Dùng probe đối chiếu rule/QA/provider stub, callback worker thật qua AST và SQLite thật; không giả lập toàn SDK/LiveKit rồi coi là nghiệm thu production.

Ưu tiên S01/S02/S05 cho sự đúng đắn của hội thoại, S03 cho lịch sử dễ hiểu và khả năng truy vết, S04 cho việc phân biệt bỏ có chủ đích với mất lời. Không tự sửa regex ngay trong tác vụ phân tích: cần xử lý đồng thời pending role, query QA đang chờ, phản bác và delivery/turn guard để tránh sửa một câu rồi làm sai xác nhận.

## Kiểm thử

Trước import đặt `PYTHONUTF8=1`, `PYTHONPATH=E:/ParrotGo`, `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `APP_ENV=local`, `DASHBOARD_ENABLED=false`, `CUSTOMER_AUTH_ENABLED=false`; booking/admission DB riêng dưới `.tmp/agent-followup-20261015/`. Ca groq dùng fake key và extraction stub hoặc local rule, không gọi provider. Không dùng dữ liệu cuộc gọi thật.

Lệnh cuối:

```powershell
.\.venv\Scripts\python.exe -m pytest .tmp/agent-followup-20261015/test_followup_probes.py tests/test_bot_conversation_fixes.py tests/test_voice_upgrade.py tests/test_dashboard_store.py tests/test_voice_controller.py -q -p no:cacheprovider --basetemp=.tmp/agent-followup-20261015/pytest-final
```

- Vòng đầu: **148 passed**, 10,24 giây, gồm 16 probe và 132 test hiện có; [log](../../reports/agent-followup-20261015/pytest.txt).
- Sau thêm ba ca query có tiền tố/phản bác phụ thuộc dấu câu: **151 passed, 0 failed**, 22,15 giây, gồm **19 probe + 132 test hiện có**; [log cuối](../../reports/agent-followup-20261015/pytest-final.txt), [kết quả probe](../../reports/agent-followup-20261015/probes.json).
- Assertion của probe ghi nhận hành vi đang tồn tại, không có nghĩa các lỗi đã được sửa. [Script bàn giao](../../reports/agent-followup-20261015/test_followup_probes.py) có thể chạy từ root repo với cùng env; pytest temp file và bản bàn giao có nội dung giống nhau.
- Không chạy lại toàn suite vì không sửa runtime/test hiện có; toàn suite 464 passed của lượt audit trước là bằng chứng lịch sử, không dùng thay số test vừa chạy.
- Chưa gọi LiveKit/Azure/LLM/Vietmap live, chưa kiểm tra VPS/version SDK production, chưa đối chiếu trace/audio của phiên trong ảnh. Riêng nguyên nhân map lookup đầu tiên thất bại và nhãn NLU cụ thể khi khách trả lời vai trò còn chưa xác định. Validation báo cáo/liên kết/whitespace/diff tại [validation.json](../../reports/agent-followup-20261015/validation.json).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay HTTP/import/lệnh chạy, state/schema/database vận hành, provider/model, feature flag hay admission. Không commit/push/deploy. Dữ liệu tổng hợp chỉ nằm trong thư mục audit mới. Không chép ảnh hoặc transcript khách vào báo cáo/bằng chứng.

## Hạn chế còn lại và cách hoàn tác

Các vấn đề chưa được sửa. Source chứng minh các đường xử lý có lỗi và probe tái hiện có kiểm soát; không chứng minh mọi lần bot quay lại địa chỉ cũ có cùng nguyên nhân. Có thể thêm lỗi provider/STT hoặc khác version triển khai, nhưng chưa có bằng chứng để quy trách nhiệm.

Hoàn tác riêng tác vụ bằng cách bỏ báo cáo bổ sung và các artifact mới trong `reports/agent-followup-20261015/`; không có thay đổi runtime/migration cần đảo. Giữ nguyên báo cáo, bằng chứng và outputs có sẵn của các tác vụ trước.
