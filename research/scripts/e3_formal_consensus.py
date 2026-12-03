"""Compare completed private E3 reviews, then summarize explicit consensus."""

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile


KEY = ("split", "id", "method")
GRADES = ("action_ok", "entity_or_count_ok", "relation_coverage_ok",
          "source_text_ok", "source_metadata_ok")
EDITABLE = set(GRADES) | {"ASA", "LMSA", "Overall", "notes"}
MODELS = ("rule_based", "naive_rag", "modular_rag")
SPLITS = {"main": 76, "challenge": 24}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        required = {*KEY, *GRADES, "gold_action", "type", "notes"}
        need(fields and len(fields) == len(set(fields)) and required <= set(fields), "Invalid review header")
        rows = list(reader)
    need(all(None not in r and None not in r.values() for r in rows), "Malformed CSV record")
    data = {tuple(r[k] for k in KEY): r for r in rows}
    need(len(rows) == len(data) == 300, "Expected 300 unique split/id/method rows")
    need(len({(r["id"], r["method"]) for r in rows}) == 300, "Repeated ID/method across splits")
    for split, count in SPLITS.items():
        ids = {r["id"] for r in rows if r["split"] == split}
        need(len(ids) == count and all((split, i, m) in data for i in ids for m in MODELS),
             "Invalid split/method coverage")
    need(all(r["id"].strip() and r["type"].strip() and r["gold_action"] in ("answer", "clarify", "abstain")
             for r in rows), "Invalid question metadata")
    return fields, data


def immutable(fields, first, second):
    need(first.keys() == second.keys(), "Review keys differ")
    need(all(a[k] == second[key][k] for key, a in first.items() for k in fields if k not in EDITABLE),
         "Immutable review data differs")


def validate(rows, blank=False):
    for r in rows:
        applies = r["gold_action"] == "answer"
        for i, col in enumerate(GRADES):
            allowed = {""} if blank or (i and not applies) else {"0", "1"}
            need(r[col] in allowed, f"Missing or invalid label in {col}")
        for col in ("ASA", "LMSA", "Overall"):
            need(not r.get(col), f"Leave derived label {col} blank")
        if blank:
            need(not r["notes"], "Reference sheet must be blank")


def agreement(pairs):
    counts = Counter(pairs)
    n = sum(counts.values())
    same = sum(counts[x, x] for x in "01")
    expected = sum(sum(counts[x, y] for y in "01") * sum(counts[y, x] for y in "01") for x in "01")
    return n, same, 100 * same / n if n else None, (n * same - expected) / (n * n - expected) if n * n != expected else None


def compare(fields, left, right):
    output, disputes, draft = [], [], []
    for split in ("all", *SPLITS):
        keys = [k for k in left if split == "all" or k[0] == split]
        for col in GRADES:
            pairs = [(left[k][col], right[k][col]) for k in keys]
            n, same, pct, kappa = agreement((a, b) for a, b in pairs if a and b)
            output.append((split, col, n, same, pct, kappa, len(pairs) - n))
    for key, a in left.items():
        b = right[key]
        row = dict.fromkeys(fields, "")
        row.update({k: a[k] for k in fields if k not in EDITABLE})
        for col in GRADES:
            if a[col] == b[col]:
                row[col] = a[col]
            else:
                disputes.append((*key, col, a[col], b[col], a["notes"], b["notes"]))
        draft.append(row)
    return output, disputes, draft


def frozen_latency(main, challenge, manifest, rows):
    expected = json.loads(manifest.read_bytes())["zip_sha256"]
    result = {}
    for split, path in (("main", main), ("challenge", challenge)):
        need(hashlib.sha256(path.read_bytes()).hexdigest() == expected[split + ".zip"], "Frozen ZIP hash mismatch")
        with ZipFile(path) as z:
            need(z.testzip() is None, "Frozen prediction ZIP CRC failed")
            preds = [json.loads(line) for line in z.read("predictions.jsonl").splitlines()]
        for p in preds:
            key = (split, p["id"], p["model"])
            ms = p["latency_ms"]
            need(key in rows and key not in result and type(ms) in (int, float) and math.isfinite(ms) and ms >= 0,
                 "Invalid frozen prediction or latency")
            result[key] = ms
    need(result.keys() == rows.keys(), "Incomplete frozen prediction coverage")
    return result


def summarize(rows, latency):
    groups = defaultdict(list)
    failures = Counter()
    for key, r in rows.items():
        scores = [r[c] for c in GRADES]
        asa = int(all(x == "1" for x in scores[:4] if x))
        lmsa = asa * int(scores[4] != "0")
        for kind in ("all", r["type"]):
            group = (r["split"], r["method"], kind)
            groups[group].append((asa, lmsa, latency[key]))
            for col, grade in zip(GRADES, scores):
                if grade == "0":
                    failures[(*group, col)] += 1
    summary = []
    for group, values in sorted(groups.items()):
        asa, lmsa, latency_ms = zip(*values)
        n = len(values)
        summary.append((*group, n, sum(asa), sum(lmsa), 100 * sum(asa) / n, 100 * sum(lmsa) / n,
                        statistics.mean(latency_ms), statistics.median(latency_ms),
                        sorted(latency_ms)[math.ceil(.95 * n) - 1]))
    return summary, [(*k, v) for k, v in sorted(failures.items())]


def write(path, header, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode in ("compare", "summarize"):
        cmd = sub.add_parser(mode)
        for opt in (("blank", "vi", "thu", "out") if mode == "compare"
                    else ("blank", "consensus", "main-zip", "challenge-zip", "freeze-manifest", "out")):
            cmd.add_argument("--" + opt, required=True, type=Path)
    args = parser.parse_args()
    for path in (p.resolve() for p in vars(args).values() if isinstance(p, Path)):
        need(not any((d / ".git").exists() for d in (path, *path.parents)),
             "Keep inputs and outputs outside Git repositories")
    fields, blank = load(args.blank)
    validate(blank.values(), blank=True)
    if args.mode == "compare":
        reviews = []
        for path in (args.vi, args.thu):
            headers, data = load(path)
            need(headers == fields, "Review header differs from reference")
            immutable(fields, blank, data)
            validate(data.values())
            reviews.append(data)
        result, disputes, draft = compare(fields, *reviews)
        args.out.mkdir(parents=True, exist_ok=False)
        write(args.out / "agreement.csv", ("split", "criterion", "paired", "agreements", "agreement_pct", "kappa", "both_na"), result)
        write(args.out / "disagreements.csv", (*KEY, "criterion", "vi", "thu", "vi_notes", "thu_notes"), disputes)
        write(args.out / "consensus_draft.csv", fields, ([r[k] for k in fields] for r in draft))
    else:
        headers, data = load(args.consensus)
        need(headers == fields, "Consensus header differs from reference")
        immutable(fields, blank, data)
        validate(data.values())
        latency = frozen_latency(args.main_zip, args.challenge_zip, args.freeze_manifest, data)
        summary, failures = summarize(data, latency)
        args.out.mkdir(parents=True, exist_ok=False)
        write(args.out / "results.csv", ("split", "method", "type", "n", "asa_pass", "lmsa_pass", "asa_pct",
                                      "lmsa_pct", "mean_ms", "p50_ms", "p95_ms"), summary)
        write(args.out / "error_groups.csv", ("split", "method", "type", "failed_criterion", "count"), failures)


if __name__ == "__main__":
    main()
