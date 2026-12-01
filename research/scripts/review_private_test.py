"""Validate, prepare and eventually freeze reviewed test files outside the repository."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re

from build_pilot import WHOLE, content_hash, name_regex, nfc, passages, review_row, to_mrc
from build_private_test import PART, RELEASE, compare, history_report, load_history
from evaluate_dev import frozen_digest
from group_relations import GROUPS, RAW, read_csv, read_jsonl, snapshot
from import_legacy import jsonl
from import_pilot_review import apply_reviews
from inventory_sources import ROOT, csv_bytes, digest, publish
from prepare_dataset import require_reservation
from validate_pilot import validate

POOLS = ("main", "challenge")
NOTE_COORDINATES = re.compile(r"file=([^,]+),\s*start=(\d+),\s*end=(\d+),\s*SHA-256 nguồn=([0-9a-f]{64})", re.I)
NOTE_CLAUSE = re.compile(r"Điều\s+(\d+)\s*,\s*khoản\s+(\d+)", re.I)
DEST = re.compile(r"\b(?:có\s+tên\s+gọi\s+là|thành)\s+", re.I)
UNIT_TYPE = re.compile(r"^(?:xã|phường|thị trấn|huyện|đặc khu)\s+", re.I)


class UnsupportedCitation(ValueError):
    """Coordinates are correct, but one or more mappings lack support."""


def spelling(text):
    text = nfc(text).casefold()
    for before, after in (("oà", "òa"), ("oá", "óa"), ("oả", "ỏa"), ("oã", "õa"), ("oạ", "ọa"),
                          ("uỳ", "ùy"), ("uý", "úy"), ("uỷ", "ủy"), ("uỹ", "ũy"), ("uỵ", "ụy"),
                          ("oè", "òe"), ("oé", "óe"), ("oẻ", "ỏe"), ("oẽ", "õe"), ("oẹ", "ọe")):
        text = text.replace(before, after)
    return text


def repair_list_boundaries(excerpt, old_name):
    # Repair only separators immediately adjacent to the expected name.
    # The actual evidence string and its Unicode coordinates stay untouched.
    text = nfc(excerpt).casefold()
    bare = UNIT_TYPE.sub("", nfc(old_name).casefold())
    name = r"\s+".join(re.escape(word) for word in bare.split())
    if name:
        text = re.sub(r"\bvà(?=" + name + r"\b)", "và ", text)
        text = re.sub(r"(?<!\w)(" + name + r")(?=thành\s+(?:xã|phường|đặc\s+khu)\b)", r"\1 ", text)
    return text


def supports(row, excerpt):
    text = repair_list_boundaries(excerpt, row["old_unit_name"])
    names = spelling(text)
    destination = name_regex(spelling(row["new_unit_name"]))
    target = next((m for m in reversed(list(DEST.finditer(text))) if destination.match(names, m.end())), None)
    if target is None:
        return False
    source = text[:target.start()]
    partial = PART.search(source)
    whole = WHOLE.search(source)
    if row["merge_type"] == "toan_bo" and whole:
        area = source[whole.end():partial.start() if partial else len(source)]
    elif row["merge_type"] == "mot_phan" and partial:
        area = source[partial.end():]
    else:
        return False
    area = spelling(area)
    old = spelling(row["old_unit_name"])
    if name_regex(old).search(area):
        return True
    # Plural lists can introduce the unit type once, then enumerate bare names.
    prefix = UNIT_TYPE.match(old)
    if not prefix or not name_regex(prefix[0].strip()).search(area):
        return False
    words = re.findall(r"[^\W_]+", old[prefix.end():])
    bare = r"[\s\-–—]+".join(map(re.escape, words))
    return bool(bare and re.search(r"(?<!\w)" + bare + r"(?!\w)", area))


def document_segment(doc, article, clause, start, end):
    text = doc["full_text"]
    if not 0 <= start < end <= len(text):
        raise ValueError("Evidence offsets outside original Unicode text")
    excerpt = text[start:end]
    if not any((a, c, segment) == (article, clause, excerpt.strip())
               and (pos, pos + len(segment)) == (start + len(excerpt) - len(excerpt.lstrip()),
                                                 end - len(excerpt) + len(excerpt.rstrip()))
               for a, c, pos, segment in passages(text)):
        raise ValueError("Evidence offsets do not identify the stated clause")
    return excerpt


def attach(sample, docs, mappings):
    note = nfc(sample["review"]["note"])
    coords = NOTE_COORDINATES.findall(note)
    clauses = NOTE_CLAUSE.findall(note)
    if len(coords) != 1 or len(clauses) != 1 or sample["context_origin"] != "mapping":
        raise ValueError("Reviewer note must identify a single clause and an exact source range")
    path, start, end, sha = coords[0]
    article, clause = map(int, clauses[0])
    doc = docs[sample["source_doc"]]
    if sample["source_doc"] not in note or (path, sha) != (doc["source_file"], doc["sha256"]):
        raise ValueError("Reviewer note document or source hash differs from snapshot")
    start, end = int(start), int(end)
    excerpt = document_segment(doc, article, clause, start, end)
    if not all(supports(mappings[mid], excerpt) for mid in sample["mapping_ids"]):
        raise UnsupportedCitation("The cited clause does not support every required mapping")
    q = {k: v for k, v in sample.items() if k != "review"}
    proof = {**sample["provenance"]["evidence"], "legal_support": [{
        "file": path, "start": start, "end": end, "sha256": sha, "article": article, "clause": clause}]}
    q["article_clause"] = f"Điều {article}, khoản {clause}"
    q["provenance"] = {**sample["provenance"], "evidence": proof}
    return q


def completeness(q, mappings):
    selected = [mappings[mid] for mid in q["mapping_ids"]]
    if q["type"] == "T6":
        key = "old_unit_id" if "góp địa bàn lập" in q["question"] else "new_unit_id"
        if q["answer_text"] != str(len({r[key] for r in selected})):
            raise ValueError("Count differs from mappings")
    if q["type"] in {"T5", "T6"}:
        new = {r["new_unit_id"] for r in selected}
        if {r["mapping_id"] for r in mappings.values() if r["new_unit_id"] in new} != set(q["mapping_ids"]):
            raise ValueError("Reverse/count mappings are incomplete")
    if q["type"] in {"T1", "T2", "T4", "T7"}:
        old = {row["old_unit_id"] for row in selected}
        applicable = [r for r in mappings.values() if r["old_unit_id"] in old and
                      (q["type"] != "T4" or r["merge_type"] == "mot_phan")]
        if {r["mapping_id"] for r in applicable} != set(q["mapping_ids"]):
            raise ValueError("Forward/partial mappings are incomplete")
    if q["type"] in {"T2", "T4", "T5"}:
        field = "old_unit_name" if q["type"] == "T5" else "new_unit_name"
        if not all(name_regex(r[field]).search(nfc(q["answer_text"])) for r in selected):
            raise ValueError("An expected entity is missing from the answer")


def table(rows):
    return b"\xef\xbb\xbf" + csv_bytes(rows, list(rows[0]))


def ensure_private(path):
    if path.resolve().is_relative_to(ROOT):
        raise ValueError("Test and review paths must be outside the repository")


def verify_manifest(folder):
    for line in (folder / "checksums.sha256").read_text(encoding="utf-8").splitlines():
        sha, name = line.split("  ", 1)
        if Path(name).name != name or digest((folder / name).read_bytes()) != sha:
            raise ValueError("Private input artifact checksum mismatch")


def final_decisions(folder, pool, qa, audit_rows, prefixes, docs, mappings):
    current = {q["id"]: q for q in qa}
    original = {q["id"]: q for q in audit_rows}
    if len(current) != len(qa) or len(original) != len(audit_rows) or set(current) != set(original):
        raise ValueError("Final and original review IDs differ")
    expected_blockers = set()
    if pool == "main":
        blocker_rows = read_csv(folder / "three_blocker_review_pending.csv")
        if len(blocker_rows) != 3 or len(set(prefixes)) != 3:
            raise ValueError("Exactly three distinct blocker confirmations are required")
        for prefix in prefixes:
            matched = [q["id"] for q in qa if q["id"].startswith(prefix)]
            if len(matched) != 1:
                raise ValueError("Unknown or ambiguous blocker prefix")
            expected_blockers.add(matched[0])
        if {r["id"] for r in blocker_rows} != expected_blockers:
            raise ValueError("Confirmed full blocker IDs do not match review CSV")
        proof = json.loads((folder / "three_blocker_evidence.json").read_text(encoding="utf-8"))
        if len(proof) != 3 or {p["id"] for p in proof} != expected_blockers:
            raise ValueError("Blocker evidence does not cover the confirmed IDs")
        for item in proof:
            q = current[item["id"]]
            doc = docs[q["source_doc"]]
            segment = item["segment"]
            excerpt = document_segment(doc, *(segment[k] for k in ("article", "clause", "start", "end")))
            if (item["before_sha256"], item["after_sha256"]) != (
                    content_hash(original[q["id"]]), content_hash(q)) or (
                    excerpt != item["original_excerpt"] or digest(excerpt.encode("utf-8")) != item["excerpt_utf8_sha256"]
                    or [segment] != q["provenance"]["evidence"].get("legal_support")
                    or (segment["file"], segment["sha256"]) != (doc["source_file"], doc["sha256"])
                    or any(not supports(mappings[mid], excerpt) for mid in q["mapping_ids"])):
                raise ValueError("A blocker fails exact evidence or hash verification")
    else:
        blocker_rows = []

    suggestions = read_csv(folder / f"{pool}_review_pending_suggested.csv")
    if len(suggestions) != (28 if pool == "main" else 5) or any(r["review_decision"] != "approve" for r in suggestions):
        raise ValueError("Unexpected final suggested approval counts")
    if expected_blockers & {r["id"] for r in suggestions}:
        raise ValueError("Blocker IDs also present in suggestions")
    for sid, q in current.items():
        old = original[sid]
        if old["review"]["content_sha256"] != content_hash(old):
            raise ValueError("Previous review hash changed")
        if old["review_status"] == "verified":
            if q != old:
                raise ValueError("Previous verified content or audit changed")
        elif (q["review_status"] != "pending" or old["review"]["decision"] != "revise"
              or attach(old, docs, mappings) != q or content_hash(old) == content_hash(q)):
            raise ValueError("Final candidate differs beyond the verified legal metadata")
    return suggestions + [{**row, "review_decision": "approve",
                            "reviewer_note": "Vi xác nhận sau kiểm tra ID/hash, nguyên văn, tọa độ và đủ mapping."}
                           for row in blocker_rows]


PRIVATE_README = """# VNAB test v1.0 — lưu riêng

Chỉ dùng bản input-only của đúng giao thức sau khi khóa checkpoint, prompt, cấu hình và seed trên dev.
MRC nhận id, question và context cung cấp sẵn. E3 nhận id và question.
Giữ gold và audit ở vùng riêng của người chấm; không cung cấp cho quá trình suy luận.
Đối chiếu SHA-256 trong checksums.sha256 và giữ dự đoán thô theo id.

MRC báo EM và token F1 theo câu và macro nhóm. Chuẩn hóa NFC, casefold và dấu câu; giữ dấu tiếng Việt.
MRC chính có 29 câu T1/T7 thuộc 23 nhóm. Challenge dùng Full QA.
E3 báo thực thể, quan hệ, hành động, căn cứ, coverage và độ trễ. Báo main và challenge riêng.
Không so trực tiếp MRC có gold context với E3 question-only.

110 lượt lịch sử chưa nhận diện nhóm; challenge có tín hiệu lịch sử.
Review có hỗ trợ AI, do Vi xem xét và xác nhận. Chưa có đánh giá độc lập bởi nhiều chuyên gia.
Không dùng test để chỉnh cấu hình hoặc chọn checkpoint.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("check-only", "prepare", "freeze"))
    parser.add_argument("--reservation", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--reviewed-at", required=True)
    parser.add_argument("--prior-audit", type=Path, help="Use confirmed review CSVs and compare exact earlier audit")
    parser.add_argument("--confirm-prefix", action="append", default=[])
    parser.add_argument("--validation-only", action="store_true", help="Run the entire freeze in memory without writing")
    args = parser.parse_args()
    for path in (args.input, args.reservation, args.output, args.prior_audit):
        if path is not None:
            ensure_private(path)
    if not args.reviewer.strip() or datetime.fromisoformat(args.reviewed_at).tzinfo is None:
        parser.error("Provide reviewer and ISO 8601 timestamp with timezone")
    if args.stage != "check-only" and not args.validation_only and (
            args.output is None or args.output.resolve() == args.input.resolve()):
        parser.error("A distinct private output directory is required")
    if (args.prior_audit or args.validation_only) and args.stage != "freeze":
        parser.error("Final audit and validation-only apply to freeze")
    if args.prior_audit:
        verify_manifest(args.input)
        verify_manifest(args.prior_audit)
    raw, manifest = snapshot()
    groups = read_jsonl(GROUPS / "relation_groups.jsonl")
    require_reservation(args.reservation, manifest["source_fingerprint_sha256"], groups)
    private = json.loads(args.reservation.read_text(encoding="utf-8"))
    docs = {d["doc_code"]: d for d in read_csv(RAW / "legal_documents.csv")}
    for doc in docs.values():
        source_bytes = (ROOT / doc["source_file"]).read_bytes()
        if digest(source_bytes) != doc["sha256"] or source_bytes.decode("utf-8-sig") != doc["full_text"]:
            raise ValueError("Original TXT differs from snapshot or checksum")
    active = {mid for group in groups for mid in group["mapping_ids"]}
    mappings = {r["mapping_id"]: r for r in raw if r["mapping_id"] in active}
    for split in ("train", "dev"):
        for kind in ("qa", "mrc"):
            frozen_digest(RELEASE / f"{kind}_{split}.jsonl")
    train_dev = [q for split in ("train", "dev") for q in read_jsonl(RELEASE / f"qa_{split}.jsonl")]
    published_mrc = [q for split in ("train", "dev") for q in read_jsonl(RELEASE / f"mrc_{split}.jsonl")]
    validate(train_dev, published_mrc, args.reservation, metadata=True)
    for line in (ROOT / "research/reports/handoff_archives.sha256").read_text(encoding="utf-8").splitlines():
        sha, path = line.split("  ", 1)
        if digest((ROOT / path).read_bytes()) != sha:
            raise ValueError("Frozen handoff ZIP checksum mismatch")
    history = load_history()
    probes = read_jsonl(GROUPS / "historical_group_signals.jsonl")
    registry = {(side, mappings[mid][f"{side}_unit_id"]): g["group_id"]
                for g in groups for mid in g["mapping_ids"] for side in ("old", "new")}
    linked_history = read_jsonl(ROOT / "research/reports/legacy_relation_signals.jsonl")
    prior, report, files, before_after, blocked, audit = [], {}, {}, [], [], []
    for pool in POOLS:
        filename = f"{pool}_qa_{'enriched' if args.stage == 'freeze' else 'candidates'}.jsonl"
        qa = read_jsonl(args.input / filename)
        original = {}
        if args.prior_audit:
            audit_rows = read_jsonl(args.prior_audit / f"{pool}_qa_review_imported.jsonl")
            original = {q["id"]: q for q in audit_rows}
            suggestions = final_decisions(args.input, pool, qa, audit_rows, args.confirm_prefix, docs, mappings)
        else:
            suggestions = read_csv(args.input / f"{pool}_review_{'confirmed' if args.stage == 'freeze' else 'suggested'}.csv")
        expected = {"approve": 45 if pool == "main" else 19, "revise": 31 if pool == "main" else 5}
        if args.stage != "freeze" and Counter(r["review_decision"] for r in suggestions) != expected:
            raise ValueError("Review decision totals differ from confirmation")
        if args.stage == "freeze" and ({r["id"] for r in suggestions} !=
                                       {q["id"] for q in qa if q["review_status"] == "pending"}
                                      or any(r["review_decision"] != "approve" for r in suggestions)):
            raise ValueError("Freeze requires fresh approvals of every pending new hash")
        try:
            imported = apply_reviews(qa, suggestions, args.reviewer, args.reviewed_at)
        except ValueError:
            # The exception from review tooling may include a private sample ID.
            raise ValueError(f"{pool} review content, ID or hash mismatch") from None
        if args.stage == "check-only":
            print(f"PASS {pool} review check-only rows={len(qa)}")
            continue
        prepared, blocked_ids = [], set()
        for sample in imported:
            if args.stage == "prepare" and sample["review"]["decision"] == "revise":
                try:
                    q = attach(sample, docs, mappings)
                except UnsupportedCitation:
                    blocked_ids.add(sample["id"])
                    blocked.append({"pool": pool, "id": sample["id"], "content_sha256": content_hash(sample),
                                    "reason": "named_destination_does_not_verify_all_old_sources",
                                    "reviewer_note": sample["review"]["note"]})
                    q = sample
                before, after = content_hash(sample), content_hash(q)
                if (before == after) != (sample["id"] in blocked_ids) or {k: v for k, v in sample.items()
                    if k not in {"provenance", "article_clause", "review"}} != {
                    k: v for k, v in q.items() if k not in {"provenance", "article_clause", "review"}}:
                    raise ValueError("Revision changed fields beyond legal metadata")
                before_after.append({"pool": pool, "id": q["id"], "before_sha256": before, "after_sha256": after,
                                     "before_article_clause": sample["article_clause"],
                                     "after_article_clause": q["article_clause"],
                                     "before_legal_support": json.dumps(sample["provenance"]["evidence"].get("legal_support", [])),
                                     "after_legal_support": json.dumps(q["provenance"]["evidence"].get("legal_support", [])),
                                     "result": "blocked" if sample["id"] in blocked_ids else "updated_pending",
                                     "reviewer_note": sample["review"]["note"]})
                prepared.append(q)
            else:
                prepared.append(sample)
        mrc = [to_mrc(q, metadata=True) for q in prepared if q["answer_start"] is not None]
        validate(prepared, mrc, args.reservation, metadata=True, allowed_test_groups=set(private[f"{pool}_group_ids"]))
        for q in prepared:
            completeness(q, mappings)
            if compare(train_dev + prior, q):
                raise ValueError(f"Evidence or split overlap detected in {pool}")
            proof = q["provenance"]["evidence"]
            if q["context_origin"] == "mapping" and q["id"] not in blocked_ids:
                excerpts = []
                for s in proof.get("legal_support", []):
                    doc = docs[q["source_doc"]]
                    if (s["sha256"], s["file"]) != (doc["sha256"], doc["source_file"]):
                        raise ValueError("Mapping evidence provenance mismatch")
                    excerpts.append(document_segment(doc, s["article"], s["clause"], s["start"], s["end"]))
                if not excerpts or any(not any(supports(mappings[mid], text) for text in excerpts)
                                       for mid in q["mapping_ids"]):
                    raise ValueError("Incomplete mapping legal support")
        prior.extend(prepared)
        ids = set(private[f"{pool}_group_ids"])
        used = {mid for q in prepared for mid in q["mapping_ids"]}
        report[pool] = {"qa": len(prepared), "mrc": len(mrc), "qa_groups": len({q["group_id"] for q in prepared}),
                        "mrc_groups": len({q["group_id"] for q in mrc}),
                        "mrc_type": dict(Counter(q["type"] for q in mrc)),
                        "evidence_blocked": len(blocked_ids),
                        "status": dict(Counter(q["review_status"] for q in prepared)),
                        "historical": history_report(history, probes, list(mappings.values()), registry, ids, prepared),
                        "historical_possible_mapping_rows": dict(Counter(row["version"] for row in linked_history
                                                                       if used.intersection(row["possible_mapping_ids"])))}
        if args.stage == "prepare":
            files.update({f"{pool}_qa_review_imported.jsonl": jsonl(imported),
                          f"{pool}_qa_enriched.jsonl": jsonl(prepared),
                          f"{pool}_review_pending.csv": table([review_row(q) for q in prepared
                                                             if q["review_status"] == "pending" and q["id"] not in blocked_ids])})
            if mrc:
                files[f"{pool}_mrc_reviewed.jsonl"] = jsonl(mrc)
        else:
            if any(q["review_status"] != "verified" for q in prepared):
                raise ValueError("Freeze rejected unverified samples")
            files[f"{pool}_qa_test.jsonl"] = jsonl(prepared)
            files[f"{pool}_e3_input_only.jsonl"] = jsonl([{k: q[k] for k in ("id", "question")} for q in prepared])
            if mrc:
                files[f"{pool}_mrc_test.jsonl"] = jsonl(mrc)
                files[f"{pool}_mrc_input_only.jsonl"] = jsonl([{k: q[k] for k in ("id", "question", "context")} for q in mrc])
                files[f"{pool}_mrc_gold.jsonl"] = jsonl([{k: q[k] for k in ("id", "answers")} for q in mrc])
            files[f"{pool}_gold.jsonl"] = jsonl([{k: q[k] for k in ("id", "answer_text", "gold_entities",
                                                                   "gold_relations", "action", "source_doc",
                                                                   "article_clause")} for q in prepared])
            entries = [{"id": q["id"], "group_id": q["group_id"], "content_sha256": content_hash(q)}
                       for q in prepared]
            files[f"{pool}_manifest.csv"] = csv_bytes(entries, list(entries[0]))
            audit.extend({"pool": pool, "id": q["id"], "content_sha256": content_hash(q), "review": q["review"],
                          "prior_revision": original[q["id"]]["review"] if q["id"] in original and
                          original[q["id"]]["review"]["decision"] == "revise" else None}
                         for q in prepared)
    if args.stage == "check-only":
        return
    if args.stage == "prepare":
        if len(before_after) != 36:
            raise ValueError("Expected exactly 36 fresh revisions")
        files["legal_metadata_before_after.csv"] = table(before_after)
        if blocked:
            files["legal_evidence_blockers.csv"] = table(blocked)
    else:
        if (report["main"]["qa"], report["main"]["mrc"], report["challenge"]["qa"],
                report["challenge"]["mrc"], len(audit)) != (76, 29, 24, 0, 100):
            raise ValueError("Final frozen counts differ from the confirmed scope")
        files["review_audit.jsonl"] = jsonl(audit)
        files["README.md"] = PRIVATE_README.encode("utf-8")
    files["test_statistics.json"] = (json.dumps(report, indent=2) + "\n").encode()
    validation = dict(status="PARTIAL_EVIDENCE_BLOCKED" if blocked else "PASS",
                      version="v1.1-candidate" if args.stage == "prepare" else "v1.0",
                      snapshot_sha256=manifest["source_fingerprint_sha256"], historical_unresolved=110,
                      frozen_at=args.reviewed_at if args.stage == "freeze" else None, evaluated=False)
    files["validation_report.json"] = (json.dumps(validation, indent=2) + "\n").encode()
    files["checksums.sha256"] = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(files.items())).encode()
    if args.validation_only:
        print("PASS freeze check-only, no files written")
        print(json.dumps(report, ensure_ascii=True))
        return
    publish(args.output, files)
    print(json.dumps(report, ensure_ascii=True))


if __name__ == "__main__":
    main()
