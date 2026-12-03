"""Create a review queue for actual M1 dev outputs and calculate audited accuracy."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from e3_http_batch import coverage
from evaluate_dev import RELEASE, frozen_digest
from group_relations import read_csv, read_jsonl
from inventory_sources import ROOT, csv_bytes, digest, publish

SYSTEM = {"api_error", "invalid_response", "transport_error"}
GRADES = {"correct", "partially_correct", "incorrect", "no_answer", "system_error"}
CITATIONS = {"correct", "partial", "missing", "wrong", "not_applicable"}


def excel_text(text):
    return "'" + text if isinstance(text, str) and re.match(r"^[\s]*[=+\-@]", text) else text


def action_signal(result, answer):
    if result["outcome"] == "no_answer":
        return "abstain"
    if result["outcome"] != "answered":
        return None
    lower = answer.casefold()
    if "vui lòng" in lower and re.search(r"cho biết|bổ sung|chọn tab tỉnh", lower):
        return "clarify"
    if "vui lòng" in lower or result["raw"]["data"].get("suggested_provinces"):
        return None
    return "answer"


def queue(dev, raw):
    refs = {q["id"]: q for q in dev}
    if len(raw) != len(refs) or len(refs) != 50 or {r["id"] for r in raw} != set(refs):
        raise ValueError("Input must cover the 50 frozen dev IDs exactly")
    items = []
    for r in raw:
        q = refs[r["id"]]
        data = r["raw"].get("data") or {} if isinstance(r["raw"], dict) else {}
        answer = data.get("answer") or ""
        action = action_signal(r, answer)
        if r["outcome"] in SYSTEM:
            grade = "system_error"
        elif r["outcome"] == "no_answer":
            grade = "correct" if q["action"] == "abstain" else "no_answer"
        else:
            grade = ""
        sources = data.get("sources") or []
        items.append(dict(id=q["id"], raw_sha256=r["raw_sha256"], type=q["type"], province=q["province"],
                          question=excel_text(q["question"]), expected_answer=excel_text(q["answer_text"]),
                          returned_answer=excel_text(answer), outcome=r["outcome"], http_status=r["http_status"],
                          api_error_code=r["api_error_code"], latency_ms=r["latency_ms"], qa_log_id=r["qa_log_id"],
                          expected_action=q["action"], action_signal=action, expected_doc=q["source_doc"],
                          expected_clause=q["article_clause"], expected_review_note=excel_text(q.get("review", {}).get("note", "")),
                          returned_source_candidates=json.dumps(sources, ensure_ascii=False),
                          expected_entities=json.dumps(q["gold_entities"], ensure_ascii=False),
                          expected_relations=json.dumps(q["gold_relations"], ensure_ascii=False),
                          answer_grade=grade, entity_review="", relation_review="",
                          citation_review="", reviewed_action="", reviewer_note=""))
    return items


def apply(items, reviewed):
    original = {row["id"]: row for row in items}
    revised = {row["id"]: row for row in reviewed}
    if len(revised) != len(reviewed) or set(original) != set(revised):
        raise ValueError("Review IDs must cover all rows")
    for sid, previous in original.items():
        item = revised[sid]
        editable = {"answer_grade", "entity_review", "relation_review", "citation_review",
                    "reviewed_action", "reviewer_note"}
        stable = {k: "" if v is None else str(v) for k, v in previous.items() if k not in editable}
        normalized = lambda s: s.replace("\r\n", "\n").replace("\r", "\n")
        if item["raw_sha256"] != previous["raw_sha256"] or (
                item["answer_grade"] and item["answer_grade"] not in GRADES) or (
                previous["outcome"] in SYSTEM and item["answer_grade"] != "system_error") or (
                item["citation_review"] and item["citation_review"] not in CITATIONS) or (
                item["reviewed_action"] and item["reviewed_action"] not in {"answer", "clarify", "abstain"}) or any(
                k not in item or normalized(item[k]) != normalized(v) for k, v in stable.items()):
            raise ValueError("Invalid review decision or stale raw hash")
    return reviewed


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run-dir", type=Path, required=True)
    cli.add_argument("--output-dir", type=Path, required=True)
    cli.add_argument("--reviewed-csv", type=Path)
    args = cli.parse_args()
    out = args.output_dir.resolve()
    if not out.is_relative_to(ROOT / "research/data"):
        raise ValueError("Keep raw dev review output in ignored research/data")
    path = RELEASE / "qa_dev.jsonl"
    frozen_digest(path)
    bound = json.loads((args.run_dir / "run_context.json").read_text(encoding="utf-8"))
    stored = json.loads((args.run_dir / "coverage.json").read_text(encoding="utf-8"))
    raw_file = args.run_dir / "predictions_raw.jsonl"
    if ((bound["split"], bound["model"], bound["phase"]) != ("dev", "rule_based", "batch")
            or digest(raw_file.read_bytes()) != stored["prediction_sha256"]):
        raise ValueError("Expected the checksummed E3 M1 full dev capture")
    raw = read_jsonl(raw_file)
    items = queue(read_jsonl(path), raw)
    if args.reviewed_csv:
        items = apply(items, read_csv(args.reviewed_csv))
    counts = Counter(r["answer_grade"] or "pending_review" for r in items)
    responses = dict(coverage(raw), answer_grades=dict(counts), accuracy_denominator=len(items),
                     accuracy=(counts["correct"] / len(items) if not counts["pending_review"] else None),
                     docs_metadata_coverage=sum(r["returned_source_candidates"] != "[]" for r in items),
                     article_metadata_coverage=sum(any(x.get("section") for x in json.loads(r["returned_source_candidates"]))
                                                   for r in items))
    if args.reviewed_csv:
        for column in ("citation_review", "reviewed_action", "entity_review", "relation_review"):
            responses[column] = dict(Counter(r[column] or "pending_review" for r in items))
    publish(out, {"m1_dev_review.csv": b"\xef\xbb\xbf" + csv_bytes(items, list(items[0])),
                  "m1_dev_review_summary.json": (json.dumps(responses, ensure_ascii=False, indent=2) + "\n").encode()})
    print(json.dumps(responses, ensure_ascii=True))


if __name__ == "__main__":
    main()
