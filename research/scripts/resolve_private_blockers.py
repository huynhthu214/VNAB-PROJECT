"""Audit and revise blocked private test evidence without changing question content."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from build_pilot import content_hash, name_regex, passages, review_row, to_mrc
from build_private_test import RELEASE, compare
from evaluate_dev import frozen_digest
from group_relations import GROUPS, RAW, read_csv, read_jsonl, snapshot
from import_legacy import jsonl
from inventory_sources import (ROOT, S_CODE, S_DISTRICT, S_MERGE, S_NEW, S_NEW_PROVINCE,
                               S_OLD, S_PROVINCE, digest, norm, province_key, publish, workbook)
from prepare_dataset import require_reservation
from review_private_test import (DEST, UNIT_TYPE, attach, completeness, document_segment, ensure_private,
                                 repair_list_boundaries, spelling, supports, table)
from validate_pilot import validate

PUBLIC_LAW = "https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-quyet-so-1687-nq-ubtvqh15-sap-xep-cac-dvhc-cap-xa-cua-tinh-vinh-long-nam-2025-11925061621323394.htm"


def workbook_trace(row, source):
    data = (ROOT / row["source_file"]).read_bytes()
    checksum = digest(data)
    if checksum != source[row["source_file"]]:
        raise ValueError("Workbook differs from snapshot")
    wb = workbook(data)
    xa = dict(wb[row["source_sheet"]][1])[int(row["source_row"])]
    sheet = dict(wb["Sheet1"][1])[int(row["sheet1_row"])]
    fields = {"old_unit_name": S_OLD, "old_district": S_DISTRICT, "old_province": S_PROVINCE,
              "new_unit_name": S_NEW, "new_unit_code": S_CODE, "sheet1_merge_type_raw": S_MERGE,
              "old_unit_code": "Mã phường/xã cũ"}
    if any(norm(row[k]) != norm(sheet[column]) for k, column in fields.items()):
        raise ValueError("Sheet1 codes or pre-merger names differ")
    keyed = {"old_unit_name": "old_unit_name", "old_district": "old_parent", "new_unit_name": "new_unit_name",
             "new_province": "new_parent", "merge_type_raw": "merge_type", "source_doc": "decision_number"}
    if any(norm(row[k]) != norm(xa[column]) for k, column in keyed.items()) or (
            province_key(row["new_province"]) != province_key(sheet[S_NEW_PROVINCE])):
        raise ValueError("XaPhuong mapping differs from snapshot")
    pairs = [n for n, r in wb["Tinh"][1]
             if province_key(r["old_province_name"]) == province_key(row["old_province"])
             and province_key(r["new_province_name"]) == province_key(row["new_province"])]
    if len(pairs) != 1:
        raise ValueError("Province mapping could not be verified")
    return {"workbook_sha256": checksum, "xaphuong_excel_row": int(row["source_row"]),
            "sheet1_excel_row": int(row["sheet1_row"]), "tinh_excel_row": pairs[0],
            "old_code_count_in_sheet1": sum(norm(r["Mã phường/xã cũ"]) == norm(row["old_unit_code"])
                                           for _, r in wb["Sheet1"][1])}


def all_roles(row, doc):
    result = []
    bare = UNIT_TYPE.sub("", spelling(row["old_unit_name"]))
    pattern = name_regex(bare)
    # Article 1 contains the numbered reorganization and unchanged-unit list.
    for article, clause, start, excerpt in passages(doc["full_text"]):
        text = repair_list_boundaries(excerpt, row["old_unit_name"])
        normalized = spelling(text)
        if not pattern.search(normalized):
            continue
        unchanged = re.search(r"không\s+thực\s+hiện\s+sắp\s+xếp", text)
        dest = list(DEST.finditer(text))
        boundary = dest[-1].start() if dest else len(text)
        roles = []
        if unchanged and pattern.search(normalized[unchanged.end():]):
            roles.append("name_in_unchanged_list")
        if pattern.search(normalized[:boundary]):
            roles.append("name_in_source_or_other_text")
        if dest and pattern.search(normalized[boundary:]):
            roles.append("name_in_destination_or_trailing_text")
        result.append(dict(article=article, clause=clause, start=start, end=start + len(excerpt),
                           roles=roles, supports_this_mapping=supports(row, excerpt)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reservation", "input", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    for path in (args.reservation, args.input, args.output):
        ensure_private(path)
    if args.input.resolve() == args.output.resolve():
        parser.error("Use a fresh private output folder")
    raw, snapshot_manifest = snapshot()
    groups = read_jsonl(GROUPS / "relation_groups.jsonl")
    require_reservation(args.reservation, snapshot_manifest["source_fingerprint_sha256"], groups)
    private = json.loads(args.reservation.read_text(encoding="utf-8"))
    sources = {item["source_file"]: item["sha256"] for item in snapshot_manifest["sources"]}
    active = {mid for group in groups for mid in group["mapping_ids"]}
    mapping = {r["mapping_id"]: r for r in raw if r["mapping_id"] in active}
    docs = {d["doc_code"]: d for d in read_csv(RAW / "legal_documents.csv")}
    for split in ("train", "dev"):
        for kind in ("qa", "mrc"):
            frozen_digest(RELEASE / f"{kind}_{split}.jsonl")
    train_dev = [q for split in ("train", "dev") for q in read_jsonl(RELEASE / f"qa_{split}.jsonl")]
    base_main = read_jsonl(args.input / "main_qa_enriched.jsonl")
    challenge = read_jsonl(args.input / "challenge_qa_enriched.jsonl")
    blockers = {r["id"]: r for r in read_csv(args.input / "legal_evidence_blockers.csv")}
    if len(blockers) != 3:
        raise ValueError("Expected three blocker records")
    details, main_qa = [], []
    for q in base_main:
        if q["id"] not in blockers:
            main_qa.append(q)
            continue
        if q["review_status"] != "pending" or q["review"]["decision"] != "revise" or (
                content_hash(q) != blockers[q["id"]]["content_sha256"]):
            raise ValueError("Blocker review or hash changed")
        doc = docs[q["source_doc"]]
        payload = (ROOT / doc["source_file"]).read_bytes()
        if digest(payload) != doc["sha256"] or payload.decode("utf-8-sig") != doc["full_text"]:
            raise ValueError("TXT differs from frozen source")
        updated = attach(q, docs, mapping)
        segment = updated["provenance"]["evidence"]["legal_support"][0]
        excerpt = document_segment(doc, *(segment[k] for k in ("article", "clause", "start", "end")))
        mappings = []
        for mid in q["mapping_ids"]:
            row = mapping[mid]
            hits = all_roles(row, doc)
            if not any(h["clause"] == segment["clause"] and h["supports_this_mapping"] for h in hits):
                raise ValueError("No matching statutory source role")
            homonyms = [{k: other[k] for k in ("old_unit_id", "old_unit_code", "old_district", "old_province")}
                        for other in raw if spelling(other["old_unit_name"]) == spelling(row["old_unit_name"])
                        and other["old_unit_id"] != row["old_unit_id"]]
            mappings.append({"snapshot": row, "sheet_trace": workbook_trace(row, sources),
                             "same_name_other_ids": homonyms, "all_article_1_mentions": hits})
        old_header = {k: v for k, v in q.items() if k not in {"article_clause", "provenance", "review"}}
        new_header = {k: v for k, v in updated.items() if k not in {"article_clause", "provenance", "review"}}
        if old_header != new_header or content_hash(q) == content_hash(updated):
            raise ValueError("Non-evidence QA content changed or hash did not update")
        details.append({"id": q["id"], "question": q["question"], "answer": q["answer_text"],
                        "type": q["type"], "mappings": mappings, "new_article_clause": updated["article_clause"],
                        "before_sha256": content_hash(q), "after_sha256": content_hash(updated),
                        "original_review": q["review"], "segment": segment, "original_excerpt": excerpt,
                        "excerpt_utf8_sha256": digest(excerpt.encode("utf-8")), "official_public_url": PUBLIC_LAW,
                        "proposal": "keep_if_vi_confirms_new_hash"})
        main_qa.append(updated)
    if len(details) != 3:
        raise ValueError("Not all blockers were resolved")
    for pool, held, others in (("main", main_qa, challenge), ("challenge", challenge, main_qa)):
        mrc = [to_mrc(q, metadata=True) for q in held if q["answer_start"] is not None]
        validate(held, mrc, args.reservation, metadata=True, allowed_test_groups=set(private[f"{pool}_group_ids"]))
        for q in held:
            completeness(q, mapping)
            if compare(train_dev + others, q):
                raise ValueError("New evidence crosses published or held-out splits")
    pending = [review_row(q) for q in main_qa if q["id"] in blockers]
    headings = [
        "# Re-audit ba blocker pháp lý", "",
        "Khuyến nghị giữ cả ba nếu Vi xác nhận hash mới. Chưa khóa test. Không đổi nội dung QA.",
        f"Nguồn đối chiếu độc lập: {PUBLIC_LAW}", "",
        "Quét các khoản Điều 1, gồm danh sách đơn vị không sắp xếp; kiểm Điều 2–3 về hiệu lực và tổ chức thực hiện. "
        "Đối chiếu mã, huyện và tỉnh cũ từ Sheet1, mapping từ XaPhuong và cặp tỉnh từ Tinh. "
        "Bản nhận diện chỉ chèn khoảng trắng tại ranh giới token bị dính vào tên tương ứng; nguyên văn và offset giữ nguyên.", "",
    ]
    for item in details:
        s = item["segment"]
        headings += [f'## {item["id"]}', "", f'**Câu hỏi** {item["question"]}',
                     f'**Đáp án** {item["answer"]}', f'**Căn cứ** {item["new_article_clause"]}',
                     f'**Unicode** `[{s["start"]}, {s["end"]})` trong `{s["file"]}`',
                     f'**SHA-256 TXT** `{s["sha256"]}`', f'**SHA-256 đoạn UTF-8** `{item["excerpt_utf8_sha256"]}`',
                     f'**Hash trước/sau** `{item["before_sha256"]}` → `{item["after_sha256"]}`', "",
                     "```text", item["original_excerpt"].rstrip("\r\n"), "```", "",
                     "| Mapping | Đơn vị cũ, mã, huyện/tỉnh cũ | Đơn vị mới, mã | Nhãn Excel → chuẩn hóa | Dòng đối chiếu |",
                     "|---|---|---|---|---|"]
        for entry in item["mappings"]:
            r, t = entry["snapshot"], entry["sheet_trace"]
            headings.append(
                f'| `{r["mapping_id"]}` | {r["old_unit_name"]}, {r["old_unit_code"]}, {r["old_district"]}, {r["old_province"]} | '
                f'{r["new_unit_name"]}, {r["new_unit_code"]} | {r["merge_type_raw"]} → {r["merge_type"]} | '
                f'XaPhuong!{t["xaphuong_excel_row"]}, Sheet1!{t["sheet1_excel_row"]}, Tinh!{t["tinh_excel_row"]} |')
        headings += ["", "Các mapping của câu đều được khoản nêu là nguồn sắp xếp toàn bộ. "
                     "Tên trùng với đích vẫn có lượt xuất hiện riêng trong danh sách nguồn. "
                     "Không thuộc danh sách không sắp xếp. Đối chiếu từng lần xuất hiện và tên trùng khác ID trong JSON.",
                     "Đề xuất giữ. Trạng thái pending cho đến khi Vi xác nhận hash mới.", ""]
    public_stats = {"main": dict(Counter(q["review_status"] for q in main_qa)),
                    "challenge": dict(Counter(q["review_status"] for q in challenge)),
                    "new_pending_hashes": 3, "remaining_evidence_blockers": 0, "frozen": False, "evaluated": False}
    files = {
        "three_blocker_report.md": "\n".join(headings).encode("utf-8"),
        "three_blocker_evidence.json": (json.dumps(details, ensure_ascii=False, indent=2) + "\n").encode(),
        "three_blocker_review_pending.csv": table(pending),
        "main_qa_enriched.jsonl": jsonl(main_qa),
        "challenge_qa_enriched.jsonl": jsonl(challenge),
        "main_review_pending.csv": table([review_row(q) for q in main_qa if q["review_status"] == "pending"]),
        "challenge_review_pending.csv": table([review_row(q) for q in challenge if q["review_status"] == "pending"]),
        "validation_report.json": (json.dumps(public_stats, indent=2) + "\n").encode(),
    }
    files["checksums.sha256"] = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(files.items())).encode()
    publish(args.output, files)
    print(json.dumps(public_stats))


if __name__ == "__main__":
    main()
