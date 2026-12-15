# PR-06F — Review AI-assisted labels

Nguồn: `eval/address/labeling-batch-01.filled.csv`, 30 ca. Đây là AI-assisted label review, không phải verified ground truth.

## Tổng hợp

| Trạng thái exploratory | Số ca |
|---|---:|
| READY_EXPLORATORY | 16 |
| NEEDS_EVIDENCE | 10 |
| AMBIGUOUS | 4 |
| INVALID | 0 |

Validator chính thức: **0 valid ground truth**, **0 verified**, **0 holdout**, `live_ready=false`, 30 rows có lỗi do các action/status AI (`confirm_place`, `ai_draft`, v.v.) không thuộc schema trusted. Không sửa reviewer và không nâng status.

## Bảng 30 ca

| case_id | exploratory status | nhận xét chính |
|---|---|---|
| cli-house | READY_EXPLORATORY | Có ref audit; chưa là ground truth |
| cli-alley | READY_EXPLORATORY | Có ref audit; cần kiểm chứng ngõ/số nhà |
| cli-fraction | READY_EXPLORATORY | Có ref audit; cần kiểm chứng số nhà phân số |
| cli-typo | READY_EXPLORATORY | Có ref audit; cần kiểm chứng sửa lỗi |
| cli-range_house | READY_EXPLORATORY | Có ref audit; cần kiểm chứng dải số |
| cli-regional_word | NEEDS_EVIDENCE | Thiếu evidence_ref |
| cli-industrial | NEEDS_EVIDENCE | Cổng số 2 chưa có evidence cổng độc lập |
| cli-airport | NEEDS_EVIDENCE | Sảnh/tầng chưa có evidence cổng độc lập |
| cli-hospital | NEEDS_EVIDENCE | Cổng cấp cứu chưa có evidence cổng độc lập |
| cli-university | NEEDS_EVIDENCE | Cổng Trần Đại Nghĩa chưa có evidence cổng độc lập |
| cli-apartment | NEEDS_EVIDENCE | Sảnh R1 chưa có evidence cổng độc lập |
| cli-park | NEEDS_EVIDENCE | Thiếu ref và evidence cổng |
| cli-old_admin | READY_EXPLORATORY | Có ref web; cần đối chiếu đơn vị hành chính |
| cli-new_admin | READY_EXPLORATORY | Có ref web; cần đối chiếu đơn vị hành chính |
| cli-old_province | READY_EXPLORATORY | Có ref web; action cần review lại |
| cli-historical_alias | READY_EXPLORATORY | Có ref web; cần xác minh alias/địa chỉ |
| cli-generic_chain | AMBIGUOUS | Đúng dạng cần phân biệt chi nhánh |
| cli-coffee_chain | AMBIGUOUS | Đúng dạng cần phân biệt chi nhánh |
| cli-ambiguous_city | AMBIGUOUS | Thiếu tỉnh/thành |
| cli-duplicate_ward | NEEDS_EVIDENCE | Thiếu evidence_ref cho tên xã trùng |
| cli-hospital_branch | READY_EXPLORATORY | Có ref web; cần xác minh cơ sở và số nhà |
| cli-number_name | NEEDS_EVIDENCE | Chỉ general knowledge, thiếu ref |
| cli-bus_station | READY_EXPLORATORY | Có ref web; cần kiểm chứng địa chỉ độc lập |
| cli-mall | READY_EXPLORATORY | Có ref audit; cần kiểm chứng POI/điểm đón |
| cli-building_floor | READY_EXPLORATORY | Có tọa độ/ref; tầng là ghi chú, không phải gate |
| cli-lake | READY_EXPLORATORY | Có tọa độ/ref; điểm đón cần phân biệt với POI |
| cli-relative | NEEDS_EVIDENCE | “đối diện cổng” chưa chứng minh cổng/điểm đón |
| cli-intersection | READY_EXPLORATORY | Có ref audit; cần xác minh điểm giao thực tế |
| cli-fake | READY_EXPLORATORY | Có ref audit; exploratory NOT_FOUND, chưa là ground truth |
| cli-conflict | AMBIGUOUS | Thông tin địa điểm mâu thuẫn |

`READY_EXPLORATORY` chỉ nghĩa là đủ metadata tối thiểu để chạy thăm dò; không có nghĩa đáp án đúng. Đặc biệt các ca cổng/sảnh/tầng vẫn phải tách POI khỏi điểm đón.

## Holdout và tuning

File hiện tại không có holdout (`holdout=0`). Không được dùng bất kỳ ca nào trong file này để tune ranking/threshold nếu chưa gán split rõ ràng và tách holdout trước.

## Request preflight

16 ca READY + 4 ca AMBIGUOUS có thể chạy exploratory nếu được chuyển thành exploratory cases: 20 ca × 2 request expected = **40 HTTP requests**, conservative 60 nếu fallback phát sinh. 10 ca NEEDS_EVIDENCE chưa nên chạy. Đây chỉ là ước lượng; chưa có live request mới.

## Thao tác thủ công

1. Đối chiếu evidence_ref từng dòng với nguồn độc lập; bổ sung ref cho 10 ca NEEDS_EVIDENCE.
2. Xác định split development/holdout; hiện chưa có holdout.
3. Xác minh riêng số nhà/ngõ và cổng/sảnh; `UNVERIFIED` nếu không có bằng chứng cổng.
4. Quyết định rõ exploratory sample và request budget mới. Không dùng `labeling-batch-01.filled.csv` để mở live official gate.

## Lệnh exploratory/dry-run

```bash
.venv/bin/python -m eval.address.exploratory \
  --csv eval/address/labeling-batch-01.filled.csv \
  --out .tmp/pr06f-ai-review.jsonl
```

Sau khi có exploratory JSONL đã được phê duyệt nội bộ, chạy preflight offline qua evaluator với dataset cases tương ứng:

```bash
.venv/bin/python -m eval.address.evaluate \
  --cases .tmp/pr06f-exploratory.cases.jsonl \
  --out .tmp/pr06f-preflight --split development --dry-run
```

Không dùng `--live`; chưa có approval mới.

## Kết luận

**STOP / NO-GO cho live và official accuracy.** Exploratory readiness chỉ là 16/30 ở mức metadata; không có verified ground truth và không được tuyên bố real-world accuracy.
