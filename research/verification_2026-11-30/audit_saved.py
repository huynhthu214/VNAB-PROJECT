"""Read-only audit of saved E1/E2/E3 artifacts. No inference API or training."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
import statistics
import unicodedata
from collections import Counter
from pathlib import Path
from zipfile import ZipFile


def nfc(text):
    return unicodedata.normalize("NFC", text)


def norm(text, punctuation=False):
    text = nfc(text).lower()
    if punctuation:
        text = "".join(" " if unicodedata.category(c).startswith("P") else c for c in text)
    return " ".join(text.split())


def scores(pred, golds, punctuation=False):
    p = norm(pred, punctuation)
    pt = p.split()
    out = []
    for answer in golds:
        g = norm(answer, punctuation)
        gt = g.split()
        common = sum((Counter(pt) & Counter(gt)).values())
        f1 = 2 * common / (len(pt) + len(gt)) if pt or gt else 1.0
        out.append((int(p == g), f1))
    return tuple(map(max, zip(*out)))


def rows(text):
    return list(csv.DictReader(io.StringIO(text, newline="")))


def jsonl(text):
    return [json.loads(line) for line in text.splitlines() if line]


def ztext(zipfile, name):
    return zipfile.read(name).decode("utf-8-sig")


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def aggregate(values):
    return [round(statistics.mean(metric) * 100, 6) for metric in zip(*values)]


def score_saved(records):
    values = []
    normalized = []
    for r in records:
        golds = json.loads(r["gold_answers"]) if "gold_answers" in r else [r.get("gold", r.get("gold_answer"))]
        strict = scores(r["prediction"], golds)
        assert math.isclose(strict[0], float(r.get("em", r.get("exact_match"))), abs_tol=1e-9)
        assert math.isclose(strict[1], float(r["f1"]), abs_tol=1e-9)
        values.append(strict)
        normalized.append(scores(r["prediction"], golds, True))
    return {"n": len(records), "strict": aggregate(values), "normalized": aggregate(normalized)}


def training(z, prefix=""):
    status = json.loads(ztext(z, prefix + "training_status.json"))
    log = rows(ztext(z, prefix + "training_log.csv"))
    increments = Counter(int(r["epoch"]) for r in log if r["skipped"].lower() == "false")
    assert sum(increments.values()) == status["optimizer_updates"] == int(log[-1]["optimizer_updates"])
    return {**status, "updates_per_epoch": dict(increments), "log_step_attempts": len(log)}


def e1(reports):
    base = reports / "E1"
    with ZipFile(base / "E1_pilot_results.zip") as z:
        cfg = json.loads(ztext(z, "config.json"))
        records = rows(ztext(z, "predictions.csv"))
        assert cfg["pilot_ids"] == [r["id"] for r in records]
        split = {s: jsonl(ztext(z, s + ".jsonl")) for s in ("train", "validation")}
        pilot = score_saved(records)
        pilot["exported_split_sizes"] = {k: len(v) for k, v in split.items()}
    with ZipFile(base / "pilot/pilot_20261127_142715_results.zip") as z:
        pilot_ft = {k: score_saved(rows(ztext(z, k + "_dev_predictions.csv"))) for k in ("baseline", "best_checkpoint")}
        pilot_ft["training"] = training(z)
    stem = "full_20261127_143558"
    with ZipFile(base / "full" / (stem + "_official_results.zip")) as official, ZipFile(base / "full" / (stem + "_results.zip")) as dev:
        assert all(dev.read(n) == official.read(n) for n in dev.namelist())
        split = json.loads(ztext(official, "split_ids.json"))
        split["test"] = json.loads(ztext(official, "test_ids.json"))
        assert sum(len(v) for v in split.values()) == len(set().union(*map(set, split.values())))
        full = {}
        for suffix, ids in (("dev", split["validation"]), ("test", split["test"])):
            tags = ["baseline_dev", "best_checkpoint_dev", "epoch_1_dev", "epoch_2_dev", "epoch_3_dev"] if suffix == "dev" else ["before_test", "after_test"]
            pairs = []
            for tag in tags:
                records = rows(ztext(official, tag + "_predictions.csv"))
                assert ids == [r["id"] for r in records]
                pairs.append([(r["question"], r["gold"]) for r in records])
                full[tag] = score_saved(records)
                metrics = json.loads(ztext(official, tag + "_metrics.json"))
                assert abs(full[tag]["strict"][0] - metrics["EM_percent"]) < 1e-6
                assert abs(full[tag]["strict"][1] - metrics["F1_percent"]) < 1e-6
            assert all(p == pairs[0] for p in pairs)
        full["training"] = training(official)
        full["split_sizes"] = {k: len(v) for k, v in split.items()}
    return {"pilot": pilot, "pilot_finetuning": pilot_ft, "full": full}


def context_reader(context):
    """Return the first designation after the fixed cue, using context only."""
    cue = "co\u0301 te\u0302n go\u0323i la\u0300"
    text = nfc(context)
    pattern = re.escape(nfc(cue)).replace(r"\ ", r"\s+")
    match = re.search(pattern + r"\s+([^.;\n]+)", text, re.IGNORECASE)
    return match.group(1).strip() if match else ""


def e2(reports, release, release_sha):
    base = reports / "E2"
    mrc = {s: jsonl(ztext(release, f"mrc_{s}.jsonl")) for s in ("train", "dev")}
    split_ids = {s: [r["id"] for r in data] for s, data in mrc.items()}
    assert not set(split_ids["train"]) & set(split_ids["dev"])
    index = {r["id"]: (s, r) for s, data in mrc.items() for r in data}
    stem = "vnab_20261127_151306"
    result = {}
    with ZipFile(base / "full" / (stem + "_dev_results.zip")) as z, ZipFile(base / "full" / (stem + "_locked_results.zip")) as locked:
        differences = [n for n in z.namelist() if z.read(n) != locked.read(n)]
        assert json.loads(ztext(locked, "locked_manifest.json"))["test_loaded"] is False
        assert json.loads(ztext(z, "config.json"))["dataset_sha256"] == release_sha
        assert json.loads(ztext(z, "split_ids.json")) == split_ids
        result["shared_members_different"] = differences
        for tag in ("M1_dev", "M2_best_dev", "M2_epoch_1_dev", "M2_epoch_2_dev", "M2_epoch_3_dev"):
            saved = rows(ztext(z, tag + "_predictions.csv"))
            assert [r["id"] for r in saved] == split_ids["dev"]
            for r in saved:
                source = index[r["id"]][1]
                assert r["question"] == source["question"] and json.loads(r["gold_answers"]) == source["answers"]["text"]
                start, end = int(r["pred_start_nfc"]), int(r["pred_end_nfc_exclusive"])
                assert nfc(source["context"])[start:end] == r["prediction"]
            result[tag] = score_saved(saved)
            if tag == "M2_best_dev":
                result["fine_tuned_only_terminal_period_exact"] = sum(nfc(r["prediction"]) == nfc(r["gold"]) + "." for r in saved)
                result["fine_tuned_only_terminal_period_after_trim"] = sum(nfc(r["prediction"]).strip() == nfc(r["gold"]).strip() + "." for r in saved)
                result["fine_tuned_has_leading_space"] = sum(r["prediction"].startswith(" ") for r in saved)
        result["training"] = training(z, "M2_")
        audit = rows(ztext(z, "token_audit.csv"))
    rerun = rows((base / "colab_rerun/E2_v1_token_audit.csv").read_text(encoding="utf-8-sig"))
    result["audits"] = {}
    for label, entries in (("rerun", rerun), ("full", audit)):
        assert set(index) == {r["id"] for r in entries} and len(entries) == len(index)
        boundary = Counter()
        for row in entries:
            split, source = index[row["id"]]
            assert row["split"] == split
            context = source["context"]
            start, end = int(row["answer_start"]), int(row["answer_end_exclusive"])
            assert context[start:end] == row["gold"]
            assert (row["gold"], start) in zip(source["answers"]["text"], source["answers"]["answer_start"])
            a, b = (int(row[k]) for k in ("model_answer_start_nfc", "model_answer_end_nfc_exclusive"))
            assert nfc(context)[a:b] == nfc(row["gold"])
            exact = nfc(row["token_span_text"]).strip() == nfc(row["gold"]).strip()
            assert exact == (row["boundary_match_nfc_trim"].lower() == "true")
            boundary[(split, exact)] += 1
        result["audits"][label] = {s: {"exact_boundaries": boundary[s, True], "overhang": boundary[s, False]} for s in mrc}
    reader = {}
    for split, entries in mrc.items():
        predictions = [context_reader(r["context"]) for r in entries]
        reader[split] = {
            "n": len(entries), "coverage": sum(bool(p) for p in predictions),
            "strict": aggregate([scores(p, r["answers"]["text"]) for p, r in zip(predictions, entries)]),
            "normalized": aggregate([scores(p, r["answers"]["text"], True) for p, r in zip(predictions, entries)]),
            "types": dict(Counter(r["type"] for r in entries)),
        }
    result["context_only_reader"] = reader
    return result


def e3(root, release, release_sha, output):
    base = root / "research/reports/E3"
    run = base / "dev_20261128_101607_823441"
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    assert manifest["dataset_sha256"] == release_sha
    dev = {r["id"]: r for r in jsonl(ztext(release, "qa_dev.jsonl"))}
    assert set(manifest["ids"]) == set(dev) and len(manifest["ids"]) == len(dev) == 50
    pred = jsonl((run / "predictions.jsonl").read_text(encoding="utf-8"))
    flat = rows((run / "predictions.csv").read_text(encoding="utf-8-sig"))
    blank = base / "evaluation/E3_dev_review_blank.csv"
    review = rows(blank.read_text(encoding="utf-8-sig"))
    fields = ["action_ok", "entity_or_count_ok", "relation_coverage_ok", "source_text_ok", "source_metadata_ok", "overall_strict_ok", "notes"]
    assert list(review[0])[16:23] == fields
    assert len(pred) == len(flat) == len(review) == 150
    assert {(p["id"], p["model"]) for p in pred} == {(i, m) for i in dev for m in manifest["models"]}
    for p, f, r in zip(pred, flat, review):
        gold = dev[p["id"]]
        for k in ("id", "model", "question"):
            assert p[k] == f[k] == r[k]
        assert p["question"] == gold["question"]
        assert nfc(r["gold_answer"]) == nfc(gold["answer_text"] or "") and r["gold_action"] == gold["action"]
        for review_key, source_key in (("gold_entities", "gold_entities"), ("gold_relations", "gold_relations")):
            assert json.loads(r[review_key]) == gold[source_key]
        for review_key, source_key in (("gold_source_doc", "source_doc"), ("gold_article_clause", "article_clause")):
            assert nfc(r[review_key]) == nfc(gold[source_key] or "")
        assert p["answer"] == p["raw_response"]["data"]["answer"]
        assert nfc(p["answer"] or "") == nfc(r["answer"])
        for k, v in f.items():
            if isinstance(p[k], (list, dict)):
                assert json.loads(v) == p[k]
            else:
                assert v == ("" if p[k] is None else str(p[k]))
        assert not any(r[k] for k in fields)
    stats = {}
    for s in summary:
        subset = [r for r in pred if r["model"] == s["model"]]
        no_answer = sum(r["answer_type"] == "no_answer" for r in subset)
        errors = sum(r["http_status"] != 200 or not r["success"] for r in subset)
        assert (len(subset), len(subset) - errors, errors, no_answer) == tuple(s[k] for k in ("attempted","api_success","api_errors","no_answer"))
        times = [r["latency_ms"] for r in subset]
        stats[s["model"]] = {**s, "latency_mean_ms": statistics.mean(times), "p50_ms": statistics.median(times),
                             "p95_nearest_rank_ms": sorted(times)[math.ceil(.95 * len(times))-1],
                             "rows_with_tokens": sum(bool(r["input_tokens"] or r["output_tokens"]) for r in subset),
                             "scoped_rows": sum(r["province_code"] is not None and r["province_code"] != "" for r in subset)}
    result = {"methods": stats, "scope_policy": manifest["scope_policy"], "http_codes": dict(Counter(r["http_status"] for r in pred)),
              "distinct_log_ids": len({r["qa_log_id"] for r in pred if r["qa_log_id"] is not None}),
              "source_hash_matches": {p: sha((root / p).read_bytes()) == h for p,h in manifest["source_hashes"].items()},
              "runner_hash_matches": sha((root / "research/scripts/run_e3_dev.py").read_bytes()) == manifest["runner_sha256"],
              "runner_hash_matches_after_lf_conversion": sha((root / "research/scripts/run_e3_dev.py").read_bytes().replace(b"\r\n", b"\n")) == manifest["runner_sha256"],
              "gold_answers_requiring_nfc": sum(r["gold_answer"] != (dev[r["id"]]["answer_text"] or "") for r in review),
              "manifest_commit": manifest["git_commit"], "dirty": manifest["git_dirty"]}
    if output:
        with (output / "E3_dev_review_Vi.csv").open("xb") as target:
            target.write(blank.read_bytes())
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--worktree", required=True, type=Path)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--copy-blank", action="store_true")
    args = cli.parse_args()
    handoff = args.worktree / "research/handoff/v1.0/vnab-dataset-v1.0.zip"
    reports = args.worktree / "research/reports"
    with ZipFile(handoff) as release:
        release_sha = sha(handoff.read_bytes())
        result = {"dataset_sha256": release_sha, "e1": e1(reports), "e2": e2(reports, release, release_sha),
                  "e3": e3(args.worktree, release, release_sha, args.out if args.copy_blank else None)}
    with (args.out / "audit_results.json").open("x", encoding="utf-8") as file:
        json.dump(result, file, indent=2, ensure_ascii=False)
        file.write("\n")


if __name__ == "__main__":
    main()


