"""Prepare pending held-out QA and leakage evidence outside the repository."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import unicodedata

from build_pilot import DESTINATION, legal_evidence, make_sample, mapping_context, name_regex, nfc, passages, review_row, to_mrc
from group_relations import GROUPS, LEGACY, RAW, folded, matched_groups, mention_index, read_csv, read_jsonl, snapshot
from import_legacy import jsonl
from inventory_sources import ROOT, csv_bytes, digest, publish
from prepare_dataset import evidence_for, natural_location, require_reservation, stats
from validate_pilot import validate

RELEASE = ROOT / "research/handoff/v1.0"
PART = re.compile(r"một\s+phần|phần\s+còn\s+lại", re.I)


def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).replace("đ", "d").replace("Đ", "D")


def evidence_segment(article, clause, start, text, document):
    return dict(article=article, clause=clause, start=start, end=start + len(text),
                sha256=document["sha256"], file=document["source_file"])


def supporting_clause(row, document):
    if row["merge_type"] == "toan_bo":
        match = legal_evidence(row, document)
        if match:
            text, _, _, article, clause, start = match
            return evidence_segment(article, clause, start, text, document)
        return None
    old, new = name_regex(row["old_unit_name"]), name_regex(row["new_unit_name"])
    matches = []
    for article, clause, start, original in passages(document["full_text"]):
        text = nfc(original)
        trigger = DESTINATION.search(text)
        if not trigger or not new.match(text, trigger.end()):
            continue
        source = text[:trigger.start()]
        partial = PART.search(source)
        if partial and old.search(source, partial.end()):
            matches.append(evidence_segment(article, clause, start, original, document))
    return matches[0] if len(matches) == 1 else None


def make_variants(group, rows, docs, fingerprint, challenge):
    by_old, by_new = defaultdict(list), defaultdict(list)
    for row in rows:
        by_old[row["old_unit_id"]].append(row)
        by_new[row["new_unit_id"]].append(row)
    gid = [group["group_id"]]
    options = []

    def mapping_question(kind, question, answer, relations):
        sample = make_sample(gid, kind, question, mapping_context(relations), answer, relations, fingerprint)
        segments = [supporting_clause(row, docs[row["source_doc"]]) for row in relations]
        if all(segments):
            unique = list({(item["file"], item["start"]): item for item in segments}.values())
            sample["provenance"]["evidence"]["legal_support"] = unique
            if len({r["source_doc"] for r in relations}) == 1:
                clauses = sorted({item["clause"] for item in unique})
                sample["article_clause"] = "Điều 1, khoản " + ", ".join(map(str, clauses))
        return sample

    for old in by_old.values():
        row = old[0]
        subject = natural_location(row)
        if len(old) == 1 and row["merge_type"] == "toan_bo":
            match = evidence_for(row, docs)
            if match:
                context, answer, evidence = match
                options.append(make_sample(gid, "T1", f"Nếu tra cứu {subject}, tên đơn vị hiện nay là gì?",
                                           context, answer, old, fingerprint, legal=evidence))
        if len(old) > 1:
            destinations = "; ".join(f'{r["new_unit_name"]} ({"một phần" if r["merge_type"]=="mot_phan" else "toàn bộ"})' for r in old)
            options.append(mapping_question("T2", f"Địa bàn {subject} được chuyển về những đơn vị nào và theo hình thức nào?",
                                            destinations, old))
        partial = [r for r in old if r["merge_type"] == "mot_phan"]
        if partial:
            options.append(mapping_question("T4", f"Đơn vị nào tiếp nhận một phần địa bàn của {subject}?",
                                            "; ".join(r["new_unit_name"] for r in partial), partial))
    for new in by_new.values():
        row = new[0]
        target = f'{row["new_unit_name"]} mới ở {row["new_province"]}'
        origins = "; ".join(f'{natural_location(r)} ({"một phần" if r["merge_type"]=="mot_phan" else "toàn bộ"})' for r in new)
        options.append(mapping_question("T5", f"Muốn tra ngược {target}, tôi cần xem những đơn vị cũ nào và phần địa bàn nào?",
                                        origins, new))
        options.append(mapping_question("T6", f"Có bao nhiêu đơn vị trước sắp xếp góp địa bàn lập {target}?",
                                        str(len({r["old_unit_id"] for r in new})), new))
    direct = next((q for q in options if q["type"] == "T1"), None)
    if direct:
        variant = next(r for r in rows if r["mapping_id"] in direct["mapping_ids"])
        prompt = plain(f"Cho toi hoi {natural_location(variant)} gio thuoc don vi nao?")
        options.append(make_sample(gid, "T7", prompt, direct["context"], direct["answer_text"], [variant], fingerprint,
                                   legal={"answer_start": direct["answer_start"], "article_clause": direct["article_clause"],
                                          "evidence": direct["provenance"]["evidence"]}))
    order = ("T2", "T4", "T5", "T6", "T7", "T1") if challenge else ("T1", "T5", "T6", "T7")
    rotation = int(group["group_id"][-6:], 16) % (3 if challenge else 4)
    if challenge:
        order = order[:3][rotation:] + order[:3][:rotation] + order[3:]
    else:
        order = ("T1",) + order[1:][rotation % 3:] + order[1:][:rotation % 3] if rotation != 3 else order[1:] + order[:1]
    return [q for kind in order for q in options if q["type"] == kind]


def segments(sample):
    proof = sample["provenance"]["evidence"]
    return ([proof] if proof.get("kind") == "txt_excerpt" else []) + proof.get("segments", []) + proof.get("legal_support", [])


def compare(reference, query):
    keys = ("old_unit_ids", "new_unit_ids", "mapping_ids")
    ref = {key: {value for item in reference for value in item[key]} for key in keys}
    ref["group"] = {gid for item in reference for gid in item["provenance"]["related_group_ids"]}
    qnorm = {folded(q["question"]) for q in reference}
    context = {folded(q["context"]) for q in reference}
    intervals = defaultdict(list)
    for item in reference:
        for s in segments(item):
            intervals[s["file"], s["sha256"]].append((s["start"], s["end"]))
    result = set()
    for key in keys:
        if set(query[key]) & ref[key]:
            result.add(key)
    if set(query["provenance"]["related_group_ids"]) & ref["group"]:
        result.add("group")
    if folded(query["question"]) in qnorm:
        result.add("question")
    if folded(query["context"]) in context:
        result.add("context")
    for s in segments(query):
        if any(s["start"] < end and start < s["end"] for start, end in intervals[s["file"], s["sha256"]]):
            result.add("legal_evidence")
    return result


def load_history():
    history = [q for path in sorted(LEGACY.glob("*.jsonl")) for q in read_jsonl(path)]
    if not any(q["version"] == "offical" for q in history) or not any(q["version"] == "cohere" for q in history):
        raise ValueError("Both historical benchmark imports are required")
    return history


def history_report(history, probes, rows, groups, split_ids, qa):
    vocab = mention_index([r for r in rows if ("old", r["old_unit_id"]) in groups
                           and ("new", r["new_unit_id"]) in groups], groups)
    history_norm = {folded(q["question"]) for q in history}
    sources = Counter()
    for p in probes:
        if split_ids.intersection(p["group_ids"]):
            sources[p["version"]] += 1
    # Try the extra legacy source_case field on previously unresolved rows.
    by_key = {(q["version"], q["question"]): q for q in history}
    unresolved = [p for p in probes if p["status"] == "unresolved"]
    extra = [matched_groups(vocab, (by_key.get((p["version"], p["question"]), {}).get("source_case"),))
             for p in unresolved]
    old_bags = [set(folded(q["question"])) for q in history]
    def near(q):
        bag = set(folded(q["question"]))
        return any(len(bag & b) / len(bag | b) >= .82 for b in old_bags if b)
    return dict(historical_rows_with_group_signals=dict(sources),
                exact_normalized_question_hits=sum(folded(q["question"]) in history_norm for q in qa),
                possible_near_question_hits=sum(near(q) for q in qa),
                historical_unresolved_input=len(unresolved), supplemental_matches=sum(bool(g) for g in extra),
                supplemental_hits_in_pool=sum(bool(g & split_ids) for g in extra),
                historical_still_unresolved=sum(not g for g in extra))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reservation", type=Path, required=True)
    parser.add_argument("--private-output", type=Path, required=True)
    parser.add_argument("--check-only", action="store_true", help="Read and verify an existing private export")
    args = parser.parse_args()
    target = args.private_output.resolve()
    if target.is_relative_to(ROOT):
        parser.error("Test output must be outside the repository")
    rows, source = snapshot()
    groups = read_jsonl(GROUPS / "relation_groups.jsonl")
    fingerprint = source["source_fingerprint_sha256"]
    require_reservation(args.reservation, fingerprint, groups)
    private = json.loads(args.reservation.read_text(encoding="utf-8"))
    by_id = {r["mapping_id"]: r for r in rows}
    docs = {d["doc_code"]: d for d in read_csv(RAW / "legal_documents.csv")}
    published = [q for split in ("train", "dev") for q in read_jsonl(RELEASE / f"qa_{split}.jsonl")]
    published_mrc = [q for split in ("train", "dev") for q in read_jsonl(RELEASE / f"mrc_{split}.jsonl")]
    validate(published, published_mrc, args.reservation, metadata=True)
    if args.check_only:
        listed = (target / "checksums.sha256").read_text(encoding="utf-8").splitlines()
        names = {"leakage_and_statistics.json"} | {
            f"{pool}_{suffix}" for pool in ("main", "challenge")
            for suffix in ("qa_candidates.jsonl", "mrc_candidates.jsonl", "review.csv", "manifest.csv")}
        checksums = {name: sha for sha, name in (line.split("  ", 1) for line in listed)}
        if set(checksums) != names or any(digest((target / name).read_bytes()) != sha
                                          for name, sha in checksums.items()):
            raise ValueError("Private file checksums do not match")
        prior = []
        historical_relations = read_jsonl(ROOT / "research/reports/legacy_relation_signals.jsonl")
        for pool in ("main", "challenge"):
            qa = read_jsonl(target / f"{pool}_qa_candidates.jsonl")
            mrc = read_jsonl(target / f"{pool}_mrc_candidates.jsonl")
            validate(qa, mrc, args.reservation, metadata=True,
                     allowed_test_groups=set(private[f"{pool}_group_ids"]))
            if any(q["review_status"] != "pending" or compare(published + prior, q) for q in qa):
                raise ValueError("Candidate status or split overlap failed")
            expected = [review_row(q) for q in qa]
            table = read_csv(target / f"{pool}_review.csv")
            manifest = read_csv(target / f"{pool}_manifest.csv")
            if csv_bytes(expected, list(expected[0])) != (target / f"{pool}_review.csv").read_bytes()[3:]:
                raise ValueError("Private review CSV changed")
            if len(table) != len(expected) or manifest != [
                    {k: row[k] for k in ("id", "group_id", "content_sha256")} for row in expected]:
                raise ValueError("Private manifest differs from candidate export")
            prior.extend(qa)
            print(f"PASS {pool}: QA={len(qa)} MRC={len(mrc)} pending and split isolation")
            used = {mid for q in qa for mid in q["mapping_ids"]}
            possible = Counter(row["version"] for row in historical_relations
                               if used.intersection(row["possible_mapping_ids"]))
            print(f"{pool} historical possible relation hits (aggregate): {dict(possible)}")
        return
    history = load_history()
    history_questions = {folded(q["question"]) for q in history}
    probes = read_jsonl(GROUPS / "historical_group_signals.jsonl")
    row_groups = {(side, by_id[mid][f"{side}_unit_id"]): g["group_id"]
                  for g in groups for mid in g["mapping_ids"] for side in ("old", "new")}
    files, report, prior = {}, {}, []
    for pool, limit in (("main", 76), ("challenge", 26)):
        ids = set(private[f"{pool}_group_ids"])
        rejected = Counter()
        candidates = []
        for group in (g for g in groups if g["group_id"] in ids):
            options = make_variants(group, [by_id[mid] for mid in group["mapping_ids"]], docs, fingerprint,
                                    pool == "challenge")
            seen = set()
            for q in options:
                if q["type"] in seen or len(seen) == 2:
                    continue
                conflicts = compare(published + prior, q)
                if conflicts:
                    rejected.update(conflicts)
                    continue
                if folded(q["question"]) in history_questions:
                    rejected["historical_question_exact"] += 1
                    continue
                if q["type"] in {"T2", "T4"} and not q["provenance"]["evidence"].get("legal_support"):
                    rejected["partial_evidence_missing"] += 1
                    continue
                seen.add(q["type"])
                candidates.append(q)
        if len(candidates) > limit:
            buckets = defaultdict(list)
            for q in candidates:
                buckets[q["province"]].append(q)
            candidates = [rows[index] for index in range(max(map(len, buckets.values())))
                          for _, rows in sorted(buckets.items()) if index < len(rows)][:limit]
        mrc = [to_mrc(q, metadata=True) for q in candidates if q["answer_start"] is not None]
        validate(candidates, mrc, args.reservation, metadata=True, allowed_test_groups=ids)
        for q in candidates:
            for segment in q["provenance"]["evidence"].get("legal_support", []):
                doc = docs[q["source_doc"]]
                assert (doc["source_file"], doc["sha256"]) == (segment["file"], segment["sha256"])
                assert any((a, c, start, start + len(t)) == (segment["article"], segment["clause"],
                           segment["start"], segment["end"]) for a, c, start, t in passages(doc["full_text"]))
        prior.extend(candidates)
        report[pool] = {**stats(candidates), "pending": len(candidates),
                        "with_legal_basis": sum(bool(q["article_clause"]) for q in candidates),
                        "blocked_candidate_signals": dict(rejected),
                        **history_report(history, probes, rows, row_groups, ids, candidates)}
        review = [review_row(q) for q in candidates]
        manifest = [{"id": q["id"], "group_id": q["group_id"], "content_sha256": r["content_sha256"]}
                    for q, r in zip(candidates, review)]
        files.update({f"{pool}_qa_candidates.jsonl": jsonl(candidates),
                      f"{pool}_mrc_candidates.jsonl": jsonl(mrc),
                      f"{pool}_review.csv": b"\xef\xbb\xbf" + csv_bytes(review, list(review[0])),
                      f"{pool}_manifest.csv": csv_bytes(manifest, ["id","group_id","content_sha256"])})
    files["leakage_and_statistics.json"] = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
    files["checksums.sha256"] = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(files.items())).encode()
    publish(target, files)
    print(json.dumps(report, ensure_ascii=True))


if __name__ == "__main__":
    main()
