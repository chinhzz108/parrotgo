# PR-06C — Partial evaluation and checkpoint design

## Partial result from PR-06B

- Completed: 10 synthetic development cases.
- Partial case: case thứ 11 bị dừng khi budget đã là 20/20.
- Not evaluated: 5 case còn lại của development split.
- Completed outcomes: 3 `correct_resolution`, 6 `false_confident_match`, 1 `retrieval_miss`.
- Các case chưa hoàn thành không được tính vào accuracy; metrics chỉ tính record không có outcome `NOT_EVALUATED`.

## Cơ chế mới

`eval/address/evaluate.py` hiện có:

- `RequestBudget` atomic dưới concurrency; reserve thất bại không gọi HTTP và không retry.
- Preflight `estimate_request_budget()` không import/call provider; normal path ước lượng 2 request/case và conservative 3 để dành fallback.
- Checkpoint `checkpoint.json` ghi từng case sau khi hoàn tất, gồm `case_id`, outcome, `evaluation_status`, provider event metadata, request count và latency.
- Khi budget cạn, giữ records đã ghi, thêm `NOT_EVALUATED` cho case còn lại và loại chúng khỏi metrics accuracy.
- `--resume` bỏ qua case đã có record hoàn chỉnh; không replay request của case đó.
- `--dry-run` chỉ ghi estimate/checkpoint, không tạo provider call.

## Hướng dẫn offline

```bash
.venv/bin/python -m eval.address.evaluate \
  --cases eval/address/cases.example.jsonl \
  --out .tmp/address-preflight \
  --split development --dry-run
```

Resume chỉ dùng sau khi có checkpoint hợp lệ trong cùng output directory và cùng dataset/configuration đã được xác minh:

```bash
.venv/bin/python -m eval.address.evaluate \
  --cases eval/address/cases.example.jsonl \
  --out .tmp/address-live-approved \
  --split development --resume --max-requests APPROVED_LIMIT
```

Lệnh trên không phải phê duyệt live; PR-06C không gọi live. Một run tương lai phải được phê duyệt ceiling mới trước khi dùng `--live`; không dùng lại giới hạn 20 như mặc định.
