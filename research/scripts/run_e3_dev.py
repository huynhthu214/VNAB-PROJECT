"""Export question-only E3 requests or smoke-test an offline lookup on frozen dev."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import time

from evaluate_dev import RELEASE, frozen_digest
from group_relations import folded, read_csv, read_jsonl, snapshot
from import_legacy import jsonl
from inventory_sources import ROOT, digest, publish

MODELS = ("rule_based", "naive_rag", "modular_rag", "advanced_rag", "retriever_reader")
PROVINCE_CODES = dict(zip(("thanh pho ho chi minh", "tinh dong nai", "tinh tay ninh", "thanh pho can tho",
                           "tinh vinh long", "tinh dong thap", "tinh an giang", "tinh ca mau"),
                          ("HCM", "DN", "TN", "CT", "VL", "DT", "AG", "CM")))


def contains(needle, phrase):
    return bool(needle) and any(phrase[i:i+len(needle)] == needle for i in range(len(phrase) - len(needle) + 1))


def offline_index(rows):
    idx = defaultdict(list)
    for row in rows:
        if (row["old_unit_id"] and row["new_unit_id"] and row["merge_type"] in {"toan_bo", "mot_phan"}
                and not (row["merge_type"] == "toan_bo" and row["old_unit_name"] == row["new_unit_name"]
                         and row["source_doc"] == "1685/NQ-UBTVQH15"
                         and folded(row["old_unit_name"]) in {
                             folded(n) for n in ("Phường Thới Hòa", "Xã Long Sơn", "Xã Hòa Hiệp",
                                                 "Xã Bình Châu", "Xã Thạnh An")})):
            idx[row["old_unit_id"]].append(row)
    return list(idx.values())


def lookup(question, index):
    start = time.perf_counter()
    phrase = folded(question)
    candidates = []
    if not any(contains(folded(trigger), phrase) for trigger in ("bao nhiêu", "những đơn vị nào trước sắp xếp")):
        for rows in index:
            r = rows[0]
            district = folded(r["old_district"])
            if district and district[-1].isdigit() and "(" in r["old_district"]:
                district = district[:-1]
            if contains(folded(r["old_unit_name"]), phrase) and contains(district, phrase):
                candidates.append(rows)
    if len(candidates) == 1:
        rows = candidates[0]
        raw = {"answer": "; ".join(r["new_unit_name"] for r in rows)}
        normalized = dict(action="answer", entity_ids=sorted({r["new_unit_id"] for r in rows}),
                          relations=[{k: r[k] for k in ("old_unit_id", "new_unit_id", "merge_type")} for r in rows],
                          citations=None, raw=raw)
    else:
        normalized = dict(action=None, entity_ids=None, relations=None, citations=None,
                          raw={"status": "unsupported_or_unresolved"})
    return {**normalized, "latency_ms": (time.perf_counter() - start) * 1000}


def contract(question_rows, method, provider):
    for q in question_rows:
        province = q["province"]
        if province == "TP. Hồ Chí Minh":
            province = "Thành phố Hồ Chí Minh"
        body = {"question": q["question"]}
        code = PROVINCE_CODES.get(" ".join(folded(province)))
        if code:
            body["province_code"] = code
        if method != "retriever_reader":
            body["model"] = method
            body["llm_provider"] = provider
        yield {"id": q["id"], "request": body}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("smoke", "requests"), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--provider", choices=("gemini", "cohere"))
    parser.add_argument("--seed", type=int, default=20261129)
    args = parser.parse_args()
    if args.mode == "requests" and not args.provider:
        parser.error("Specify the common provider for dev requests")
    target = args.output_dir.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / "research/data"):
        parser.error("Use private or ignored research/data output")
    path = RELEASE / "qa_dev.jsonl"
    qa = [{"id": r["id"], "question": r["question"], "province": r["province"]} for r in read_jsonl(path)]
    import subprocess
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
    manifest = json.loads((RELEASE / "validation_report.json").read_text(encoding="utf-8"))
    config = dict(protocol="e2e", dataset_version="v1.0", split="dev", seed=args.seed,
                  dataset_sha256=frozen_digest(path), context_mode="question_only",
                  source_fingerprint_sha256=manifest["source_fingerprint_sha256"], git_revision=revision,
                  runner_sha256=digest(Path(__file__).read_bytes()))
    if args.mode == "requests":
        outputs = {}
        for method in MODELS:
            outputs[f"{method}_requests.jsonl"] = jsonl(contract(qa, method, args.provider))
            condition = f"dev-question+province/{args.provider}/snapshot-v1.0"
            actual = dict(config, method=method, method_version="UNSET", condition_id=condition, provider=args.provider)
            outputs[f"{method}_config.template.json"] = json.dumps(actual, indent=2).encode() + b"\n"
    else:
        raw, _ = snapshot()
        known_issues = {r["mapping_id"] for r in read_csv(ROOT / "research/reports/data_issues_release_v1.csv")}
        index = offline_index([r for r in raw if r["mapping_id"] not in known_issues])
        predictions = [{"id": q["id"], **lookup(q["question"], index)} for q in qa]
        outputs = {"predictions.jsonl": jsonl(predictions)}
        actual = dict(config, method="offline_lookup_smoke", method_version=digest(Path(__file__).read_bytes()),
                      condition_id="offline-mapping-smoke", provider=None)
        outputs["run_config.json"] = json.dumps(actual, indent=2).encode() + b"\n"
    publish(target, outputs)
    print(f"PASS dev {args.mode} rows={len(qa)} (no production requests)")


if __name__ == "__main__":
    main()
