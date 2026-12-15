# PR-06N — Kết quả kiểm thử

## Đỏ trước, xanh sau (`tests/test_metric_integrity_pr06n.py`, 15 test)

- Trước sửa: **15 failed** (`red-before-fix.log`): thiếu `decision`, `resolution`, `rescore_record`, và quy tắc cũ chấm đúng sai.
- Sau sửa: **15 passed** (`green-after-fix.log`).
- Bao phủ:
  - Lotte Center/Lotte Mart (live-02 và smoke);
  - Vincom/Pedro/Mango;
  - fake (số nhà chỉ có trong lời đọc lại);
  - ngõ/ngách thành số nhà;
  - Nguyễn Huệ ngoài vùng;
  - Nội Bài + TP.HCM;
  - run 401;
  - hai POI cùng tọa độ khác danh tính;
  - alias xác minh độc lập (place_id và `entity_names`);
  - provider không có category;
  - lỗi xác thực;
  - CLARIFY có lựa chọn đúng;
  - CLARIFY có lựa chọn sai;
  - nhãn thiếu bằng chứng danh tính;
  - OUT_OF_AREA vẫn đúng với nhãn reject.

## Test có sẵn được điều chỉnh (`tests/test_address_eval.py`)

| Test | Thay đổi | Lý do |
|---|---|---|
| helper `case()` (mặc định) | thêm `name_tokens: ["Hồ Gươm"]` vào **fixture** | nhãn chỉ có tọa độ không còn đủ chứng minh danh tính (quy tắc 9) |
| `test_wrong_poi_category_is_measured_separately` | thêm `name_tokens` vào fixture; assertion giữ nguyên | như trên |
| `test_same_place_different_provider_id_matches_by_location` | thêm `name_tokens` vào fixture; assertion giữ nguyên | như trên; id khác không phải bằng chứng khác nơi |
| `test_resolver_stage_detects_fixed_house_number_query` | thêm `name_tokens` vào fixture; assertion giữ nguyên | như trên |
| `test_multiple_gates_of_one_poi_score_identity_and_entrance_separately` | **assertion đổi theo hướng chặt hơn**: cổng sai trước là `correct_resolution`, nay là `false_confident_match` kèm `entrance_mismatch`; `entity_match` vẫn `True` | PR-06N: cổng được yêu cầu mà sai thì không phải resolution đúng |

`test_holdout_cannot_be_used_for_tuning_and_is_reported_separately` dùng helper mặc định nên đi theo dòng đầu; assertion không đổi. Bản gốc của file: `test_address_eval.before-pr06n.py` trong scratchpad của phiên.

## Regression

| Bộ | Kết quả |
|---|---|
| evaluator / ground truth / exploratory / provider failure / gate / auth / PR-06M address safety / PR-06 reliability (9 file) | **195 passed** |
| Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06n-full` | **855 passed, 0 failed, 0 skipped** (nền 840 + 15) |
| `git diff --check` | đạt |
| Artifact và ledger (19 file, SHA trước/sau) | khớp |

Không gọi provider live; không đổi `.env`.
