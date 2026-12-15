"""Render metrics.json/results.jsonl to Markdown and an error-taxonomy CSV.

    python -m eval.address.report --run .tmp/eval/address-baseline --markdown out.md --taxonomy out.csv
"""

import argparse
import csv
import json
from pathlib import Path

METRICS = [
    ("source_recall_at_1", "Recall@1 nguồn (catalog/Vietmap)"),
    ("source_recall_at_5", "Recall@5 nguồn"),
    ("ranking_top1_accuracy", "Top-1 ranking"),
    ("ranking_top5_accuracy", "Top-5 ranking (đã trình bày)"),
    ("poi_category_mismatch_rate", "Sai loại POI"),
    ("house_number_mismatch_rate", "Sai số nhà"),
    ("entrance_mismatch_rate", "Sai cổng/lối vào"),
    ("false_confident_match_rate", "False Confident Match Rate"),
    ("unnecessary_clarification_rate", "Hỏi lại không cần thiết"),
    ("single_candidate_confirmation_rate", "Hỏi xác nhận 1 ứng viên đúng (thêm lượt)"),
    ("readback_missing_place_name_rate", "Đọc lại mất tên địa điểm"),
    ("e2e_verified_address_accuracy_simulated", "E2E (mô phỏng khách chọn đúng)"),
]

# Outcome -> pipeline layer (taxonomy). Flags refine the layer when present.
LAYER = {
    "retrieval_miss": "provider_retrieval", "ranking_error": "candidate_ranking",
    "false_confident_match": "verification_policy", "unnecessary_clarification": "verification_policy",
    "skipped_required_clarification": "verification_policy", "wrong_rejection": "verification_policy",
    "admin_unit_unresolved": "administrative_mapping", "missing_ground_truth": "dataset",
    "query_extraction_miss": "query_extraction", "wrong_candidate_proposed": "candidate_ranking",
}


def _cell(metric):
    if isinstance(metric, dict) and "denominator" in metric:
        if not metric["denominator"]:
            return "n/a (0 ca đánh giá được)" + (f"; không đánh giá được {metric['not_evaluable']}" if metric.get("not_evaluable") else "")
        text = f"{metric['value']:.2%} ({metric['numerator']}/{metric['denominator']})"
        return text + (f"; không đánh giá được {metric['not_evaluable']}" if metric.get("not_evaluable") else "")
    return str(metric)


def markdown(metrics: dict) -> str:
    meta = metrics["meta"]
    lines = [f"Commit `{(meta['git'].get('commit') or 'unknown')[:12]}`{' (có thay đổi chưa commit)' if meta['git'].get('dirty') else ''}; "
             f"mode {meta['mode']}; stage `{meta['stage']}`; dataset sha256 `{meta['dataset']['sha256'][:12]}` "
             f"({meta['dataset']['synthetic_cases']} ca synthetic, {len(meta['dataset']['invalid_rows'])} dòng không hợp lệ).", "",
             "| Chỉ số | Tổng | Development | Holdout (chỉ báo cáo) |", "|---|---|---|---|"]
    if meta.get("evaluation_mode") == "exploratory":
        lines[:0] = [f"> **{meta.get('disclaimer')}**", "", "> **Thăm dò (exploratory): nhãn do AI hỗ trợ, chưa người duyệt độc lập — "
                     "KHÔNG phải độ chính xác thực tế.**", ""]
    o, d, h = metrics["overall"], metrics["by_split"]["development"], metrics["by_split"]["holdout"]
    lines.append(f"| Số ca / có ground truth / thiếu | {o['cases']} / {o['with_ground_truth']} / {o['missing_ground_truth']} | "
                 f"{d['cases']} / {d['with_ground_truth']} | {h['cases']} / {h['with_ground_truth']} |")
    for key, label in METRICS:
        lines.append(f"| {label} | {_cell(o[key])} | {_cell(d[key])} | {_cell(h[key])} |")
    lines.append(f"| Lỗi trích xuất truy vấn (graph) | {o['query_extraction_errors']} | {d['query_extraction_errors']} | {h['query_extraction_errors']} |")
    lines.append(f"| Truy vấn provider làm mất số nhà | {o['query_dropped_house_number']} | {d['query_dropped_house_number']} | {h['query_dropped_house_number']} |")
    lines += ["", "Phân loại kết quả: " + ", ".join(f"`{k}` {v}" for k, v in sorted(o["outcomes"].items())), "",
              meta["confidence_note"]]
    return "\n".join(lines) + "\n"


def taxonomy_rows(records):
    for r in records:
        layers = [LAYER.get(r["outcome"])] if LAYER.get(r["outcome"]) else []
        if {"query_extraction_miss", "query_extraction_mismatch"} & set(r.get("flags", [])):
            layers.insert(0, "query_extraction")
        if r.get("readback_name_match") is False:
            layers.append("speech_presentation")
        if "query_dropped_house_number" in r.get("flags", []):
            layers.insert(0, "query_extraction_normalization")
        if "ranking_error" in r.get("flags", []):
            layers.append("candidate_ranking")
        if "retrieval_miss" in r.get("flags", []):
            layers.append("provider_retrieval")
        yield {"case_id": r["case_id"], "split": r["split"], "synthetic": r["synthetic"], "address_type": r["address_type"],
               "expected_outcome": r["expected_outcome"], "outcome": r["outcome"], "layers": "|".join(dict.fromkeys(layers)) or "none",
               "bot_status": r["bot_status"], "clarification_kind": r["clarification_kind"],
               "expected_rank": r.get("expected_rank"), "flags": "|".join(r.get("flags", []))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", required=True)
    parser.add_argument("--markdown")
    parser.add_argument("--taxonomy")
    args = parser.parse_args(argv)
    run = Path(args.run)
    metrics = json.loads((run / "metrics.json").read_text(encoding="utf-8"))
    records = [json.loads(line) for line in (run / "results.jsonl").read_text(encoding="utf-8").splitlines() if line]
    text = markdown(metrics)
    if args.markdown:
        Path(args.markdown).write_text(text, encoding="utf-8")
    else:
        print(text)
    if args.taxonomy:
        rows = list(taxonomy_rows(records))
        with open(args.taxonomy, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else ["case_id"])
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
