"""Record Vi's confirmed reservation in the private research directory."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from build_pilot import PILOT
from group_relations import GROUPS, read_jsonl, snapshot
from inventory_sources import ROOT, publish
from validate_pilot import validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposal", required=True, type=Path)
    parser.add_argument("--main", required=True, type=Path)
    parser.add_argument("--private-dir", required=True, type=Path)
    args = parser.parse_args()
    if any(path.resolve().is_relative_to(ROOT) for path in (args.main, args.proposal, args.private_dir)):
        parser.error("All reservation paths must be outside the repository")
    content = args.proposal.read_bytes()
    value = json.loads(content)
    original = json.loads(args.main.read_text(encoding="utf-8-sig"))
    _, manifest = snapshot()
    fingerprint = manifest["source_fingerprint_sha256"]
    known = {g["group_id"] for g in read_jsonl(GROUPS / "relation_groups.jsonl")}
    main_ids, challenge, combined = (value[k] for k in ("main_group_ids", "challenge_group_ids", "group_ids"))
    if (value["status"] != "proposed" or value["source_fingerprint_sha256"] != fingerprint
            or original["source_fingerprint_sha256"] != fingerprint or main_ids != original["group_ids"]
            or len(main_ids) != 40 or len(challenge) != 12 or combined != main_ids + challenge
            or len(set(combined)) != 52 or not set(combined) <= known):
        raise ValueError("Proposal does not match the confirmed 40+12 components")
    for subdir, filenames in (("v1.1", ("qa_sample_candidates.jsonl", "mrc_sample_candidates.jsonl")),
                               ("approved_v1", ("qa_sample.jsonl", "mrc_sample.jsonl"))):
        qa, mrc = (read_jsonl(PILOT / subdir / name) for name in filenames)
        validate(qa, mrc, args.proposal)
    approved = {k: value[k] for k in ("source_fingerprint_sha256", "main_group_ids",
                                      "challenge_group_ids", "group_ids")}
    approved.update(status="approved", approval_version="v1",
                    confirmed_by="Vi", confirmed_at=datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"))
    target = args.private_dir / "reservation_approved_v1.json"
    if target.exists():
        prior = json.loads(target.read_bytes())
        approved["confirmed_at"] = prior["confirmed_at"]
    publish(args.private_dir, {"reservation_combined_proposal_v1.json": content,
                               target.name: (json.dumps(approved, ensure_ascii=False, indent=2) + "\n").encode("utf-8")})
    print("PASS approved reservation main=40 challenge=12 distinct=52; pilot overlap=0")


if __name__ == "__main__":
    main()
