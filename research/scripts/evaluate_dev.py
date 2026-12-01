"""Score frozen dev predictions for separate MRC and end-to-end protocols."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import unicodedata

from group_relations import read_jsonl
from inventory_sources import ROOT, digest, publish

RELEASE = ROOT / "research/handoff/v1.0"
METRICS = {"mrc": ("exact_match", "token_f1"),
           "e2e": ("entity_f1", "relation_f1", "action_exact", "citation_f1", "count_exact")}


def frozen_digest(path):
    expected = {name: checksum for checksum, name in
                (line.split("  ") for line in (RELEASE / "checksums.sha256").read_text().splitlines())}
    actual = digest(path.read_bytes())
    if actual != expected[path.name]:
        raise ValueError("Frozen development input checksum changed")
    return actual


def tokens(text):
    cleaned = "".join(" " if unicodedata.category(c).startswith("P") else c
                      for c in unicodedata.normalize("NFC", text).casefold())
    return cleaned.split()


def f1(left, right):
    if not left or not right:
        return float(not left and not right)
    overlap = sum((Counter(left) & Counter(right)).values())
    return 2 * overlap / (len(left) + len(right))


def expected_entities(q):
    if q["action"] != "answer":
        return []
    if q["type"] == "T6":
        return None
    return q["old_unit_ids"] if q["type"] == "T5" else q["new_unit_ids"]


def expected_citations(q):
    if not q["source_doc"] or q["action"] != "answer":
        return None
    article_clause = unicodedata.normalize("NFC", q["article_clause"] or "").casefold()
    article = re.search(r"điều\s+(\d+)", article_clause)
    clause = re.search(r"khoản\s+([\d,;\s]+)", article_clause)
    if not article:
        return [(q["source_doc"], None, None)]
    clauses = re.findall(r"\d+", clause[1]) if clause else []
    return [(q["source_doc"], int(article[1]), int(c)) for c in clauses] or [
        (q["source_doc"], int(article[1]), None)]


def end_to_end(q, p):
    relations = {(r["old_unit_id"], r["new_unit_id"], r["merge_type"]) for r in q["gold_relations"]}
    citations = expected_citations(q)
    if citations and p.get("citations") is not None:
        actual = {(r["source_doc"], r.get("article"), r.get("clause")) for r in p["citations"]}
        if citations[0][1] is None:
            actual = {(item[0], None, None) for item in actual}
        citation_score = f1(citations, list(actual))
    else:
        citation_score = None
    entities = expected_entities(q)
    return dict(entity_f1=f1(entities, list(set(p["entity_ids"]))) if entities is not None and
                p.get("entity_ids") is not None else None,
                relation_f1=f1(list(relations), list({(r["old_unit_id"], r["new_unit_id"], r["merge_type"])
                                for r in p["relations"]})) if p.get("relations") is not None and
                q["action"] == "answer" else None,
                action_exact=float(q["action"] == p["action"]) if p.get("action") is not None else None,
                citation_f1=citation_score,
                count_exact=float(str(p["count"]) == q["answer_text"]) if q["type"] == "T6" and
                p.get("count") is not None else None)


def score(qa, predictions, protocol):
    refs = {q["id"]: q for q in qa}
    preds = {p["id"]: p for p in predictions}
    if len(refs) != len(qa) or len(preds) != len(predictions) or set(refs) != set(preds) or not refs:
        raise ValueError("Prediction IDs must cover the reference exactly")
    details = []
    for key, q in refs.items():
        p = preds[key]
        if protocol == "mrc":
            prediction = tokens(p["text"])
            golds = [tokens(t) for t in q["answers"]["text"]]
            scores = dict(exact_match=max(float(g == prediction) for g in golds),
                          token_f1=max(f1(g, prediction) for g in golds))
        else:
            if "context" in p or p.get("action") not in {None, "answer", "clarify", "abstain"}:
                raise ValueError("Invalid E3 normalized prediction contract")
            scores = end_to_end(q, p)
        latency = p.get("latency_ms")
        if latency is not None and (not math.isfinite(latency) or latency < 0):
            raise ValueError("Invalid latency")
        details.append(dict(id=key, group_id=q.get("group_id", key), province=q["province"], type=q["type"],
                            context_origin=q["context_origin"], scores=scores, latency_ms=latency))
    return details


def summarize(rows, protocol):
    def flatten(items):
        result = {"rows": len(items)}
        for metric in METRICS[protocol]:
            values = [item["scores"][metric] for item in items if item["scores"][metric] is not None]
            result[metric] = {"value": sum(values) / len(values) if values else None,
                              "scored": len(values), "errors": sum(v < 1 for v in values)}
        latencies = sorted(item["latency_ms"] for item in items if item["latency_ms"] is not None)
        result["latency_ms"] = {"scored": len(latencies), "mean": sum(latencies) / len(latencies) if latencies else None,
                                "p95": latencies[math.ceil(.95 * len(latencies)) - 1] if latencies else None}
        return result

    result = {"overall": flatten(rows)}
    for field in ("province", "type", "context_origin"):
        groups = defaultdict(list)
        for row in rows:
            groups[row[field]].append(row)
        result[f"by_{field}"] = {name: flatten(items) for name, items in sorted(groups.items())}
    if protocol == "mrc":
        def group_macro(items):
            groups = defaultdict(list)
            for item in items:
                groups[item["group_id"]].append(item)
            per_group = [flatten(members) for members in groups.values()]
            return {"groups": len(groups), **{
                metric: sum(group[metric]["value"] for group in per_group) / len(per_group)
                if per_group else None for metric in METRICS["mrc"]}}
        result["group_macro"] = group_macro(rows)
        result["group_macro_by_type"] = {
            name: group_macro([item for item in rows if item["type"] == name])
            for name in result["by_type"]}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", choices=METRICS, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    target = args.output_dir.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / "research/data"):
        parser.error("Use a private output directory or ignored research/data")
    manifest = json.loads((RELEASE / "validation_report.json").read_text(encoding="utf-8"))
    gold = RELEASE / ("mrc_dev.jsonl" if args.protocol == "mrc" else "qa_dev.jsonl")
    expected = frozen_digest(gold)
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if (config.get("protocol") != args.protocol or config.get("dataset_version") != "v1.0" or
            config.get("split") != "dev" or config.get("dataset_sha256") != expected or
            config.get("source_fingerprint_sha256") != manifest["source_fingerprint_sha256"] or
            type(config.get("seed")) is not int or not config.get("method") or
            config.get("context_mode") != ("gold_context" if args.protocol == "mrc" else "question_only") or
            config.get("method_version") in {None, "", "UNSET"} or not config.get("condition_id") or
            not re.fullmatch(r"[0-9a-f]{40}", config.get("git_revision") or "")):
        raise ValueError("Invalid dev run provenance or protocol")
    predictions = read_jsonl(args.predictions)
    details = score(read_jsonl(gold), predictions, args.protocol)
    report = {"config": config, "predictions_sha256": digest(args.predictions.read_bytes()),
              **summarize(details, args.protocol)}
    from import_legacy import jsonl
    publish(target, {"evaluation.json": json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8") + b"\n",
                     "per_sample.jsonl": jsonl(details), "predictions_raw.jsonl": args.predictions.read_bytes()})
    print(f"PASS {args.protocol} dev evaluation rows={len(details)}")


if __name__ == "__main__":
    main()
