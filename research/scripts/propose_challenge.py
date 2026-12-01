"""Propose whole challenge components, retaining the main reservation unchanged."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from build_pilot import PILOT
from group_relations import GROUPS, folded, matched_groups, read_jsonl, snapshot
from inventory_sources import ROOT, publish


def select(groups, by_mapping, main, pilot, limit):
    pilot_groups = {gid for sample in pilot for gid in sample["provenance"]["related_group_ids"]}
    pilot_content = [sample[field] for sample in pilot for field in ("question", "context", "answer_text")]
    entity_places = defaultdict(set)
    for row in by_mapping.values():
        for side in ("old", "new"):
            entity_places[folded(row[f"{side}_unit_name"])].add((side, row[f"{side}_unit_id"]))
    options, ranked = [], []
    for group in groups:
        gid = group["group_id"]
        if (gid in main | pilot_groups or group["touches_quarantine"]
                or "khong_sap_xep" in group["merge_counts"] or len(group["provinces"]) != 1):
            continue
        members = [by_mapping[mid] for mid in group["mapping_ids"]]
        names = {folded(row[f"{side}_unit_name"]) for row in members for side in ("old", "new")}
        if matched_groups(dict.fromkeys(names, {gid}), pilot_content):
            continue
        old, new = defaultdict(set), defaultdict(set)
        for row in members:
            old[row["old_unit_id"]].add(row["new_unit_id"])
            new[row["new_unit_id"]].add(row["old_unit_id"])
        partial = group["merge_counts"].get("mot_phan", 0)
        multi_target = sum(len(v) > 1 for v in old.values())
        multi_source = sum(len(v) > 1 for v in new.values())
        ambiguous = sum(len({entity_id for s, entity_id in entity_places[name] if s == side}) > 1
                        for name in names for side in ("old", "new"))
        if not (partial or multi_target or ambiguous or multi_source >= 2):
            continue
        row = {k: group[k] for k in ("group_id", "provinces", "old_count", "new_count", "mapping_count",
                                    "merge_counts", "historical_signals")}
        row.update(multi_target=multi_target, multi_source=multi_source, ambiguous_names=ambiguous)
        options.append(row)
    # First secure distinct challenge patterns, then add clean-first candidates with geographic balance.
    provinces = Counter()
    patterns = (lambda r: r["multi_target"], lambda r: r["merge_counts"].get("mot_phan", 0),
                lambda r: r["ambiguous_names"], lambda r: r["multi_source"] >= 2)
    while options and len(ranked) < limit:
        pattern = patterns[len(ranked) % len(patterns)]
        candidates = [r for r in options if pattern(r)] or options
        best = min(candidates, key=lambda r: (bool(r["historical_signals"]), provinces[r["provinces"][0]],
                                              -bool(r["multi_target"]), -bool(r["merge_counts"].get("mot_phan")),
                                              -r["ambiguous_names"], -r["multi_source"], r["group_id"]))
        ranked.append(best)
        provinces[best["provinces"][0]] += 1
        options.remove(best)
    return ranked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--main", type=Path, required=True)
    parser.add_argument("--private-output", type=Path, required=True)
    parser.add_argument("--pilot", type=Path, default=PILOT / "v1.1/qa_sample_candidates.jsonl")
    parser.add_argument("--limit", type=int, default=12, choices=range(10, 16))
    args = parser.parse_args()
    if any(p.resolve().is_relative_to(ROOT) for p in (args.main, args.private_output)):
        parser.error("Reservation paths must be outside the repository")
    private = json.loads(args.main.read_text(encoding="utf-8-sig"))
    rows, manifest = snapshot()
    groups = read_jsonl(GROUPS / "relation_groups.jsonl")
    main_ids = private["group_ids"]
    main = set(main_ids)
    if (len(main_ids) != 40 or len(main) != 40 or not main <= {g["group_id"] for g in groups}
            or private["source_fingerprint_sha256"] != manifest["source_fingerprint_sha256"]):
        raise ValueError("Expected the existing 40-group snapshot reservation")
    challenge = select(groups, {r["mapping_id"]: r for r in rows}, main, read_jsonl(args.pilot), args.limit)
    if len(challenge) != args.limit:
        raise ValueError("Insufficient challenge components")
    challenge_ids = [row["group_id"] for row in challenge]
    output = dict(status="proposed", source_fingerprint_sha256=manifest["source_fingerprint_sha256"],
                  main_group_ids=main_ids, challenge_group_ids=challenge_ids,
                  group_ids=main_ids + challenge_ids, challenge_groups=challenge)
    path = args.private_output.resolve()
    publish(path.parent, {path.name: (json.dumps(output, ensure_ascii=False, indent=2) + "\n").encode("utf-8")})
    print(json.dumps({
        "main": len(main), "challenge": len(challenge),
        "provinces": dict(Counter(row["provinces"][0] for row in challenge)),
        "partial_groups": sum("mot_phan" in row["merge_counts"] for row in challenge),
        "multi_target_groups": sum(bool(row["multi_target"]) for row in challenge),
        "multi_source_groups": sum(bool(row["multi_source"]) for row in challenge),
        "ambiguous_groups": sum(bool(row["ambiguous_names"]) for row in challenge),
        "historical_signal_groups": sum(bool(row["historical_signals"]) for row in challenge),
        "pilot_group_or_full_name_hits": 0,
    }, ensure_ascii=True))


if __name__ == "__main__":
    main()
