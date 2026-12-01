"""Bind a validated embedding adapter and free Cohere dev quota to a new config."""
import argparse
import json
from pathlib import Path

from e3_embedding_cache import EXPORT, REVISION, frozen_inputs, load_cache
from inventory_sources import ROOT, digest, publish


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    choice = cli.add_mutually_exclusive_group(required=True)
    choice.add_argument("--cache", type=Path, help="Validated Colab vectors")
    choice.add_argument("--local-encoder", action="store_true", help="Pinned offline local encoder")
    cli.add_argument("--output-dir", type=Path, required=True)
    cli.add_argument("--free-quota-reference", required=True)
    cli.add_argument("--free-remaining", required=True, type=int)
    cli.add_argument("--attempt-cap", type=int, default=118)
    args = cli.parse_args()
    if (not args.output_dir.resolve().is_relative_to(ROOT / "research/data") or
            not 1 <= args.attempt_cap <= min(118, args.free_remaining) or not args.free_quota_reference.strip()):
        cli.error("Use an ignored output path and verified free quota covering the cap")
    cfg = json.loads((ROOT / "research/reports/e3_dev_proposal_2026-11-27.json").read_text(encoding="utf-8"))
    questions, qa_sha = frozen_inputs()
    if cfg["qa_dev_sha256"] != qa_sha:
        raise ValueError("The proposed config does not match frozen dev")
    if args.cache:
        load_cache(args.cache, questions, qa_sha)
    cfg.update(status="dev_only_unlocked", api_base="http://127.0.0.1:3102/api/v1",
               models=["naive_rag", "modular_rag"], embedding_revision=REVISION,
               embedding_mode="colab_precomputed_cache" if args.cache else "embedding_only_cpu",
               embedding_manifest_sha256=digest((args.cache / EXPORT).read_bytes()) if args.cache else None,
               provider_approval_reference=args.free_quota_reference,
               runtime_confirmation="Dev-only bootstrap must pass loopback adapter and clone role preflight",
               write_approval_reference="Vi authorized logging in E3-local clone only",
               quota={"free_remaining_before_run": args.free_remaining, "total_outbound_attempt_cap":args.attempt_cap,
                      "attempts_per_backend_request_max": 1, "sdk_retries": 0, "budget_usd": 0},
               test_input_sha256={})
    cfg["provider_settings"] = {"backend_retry_branch_can_wait": True, "sdk_max_retries": 0,
                                "outbound_attempts_per_backend_request": 1, "meter_spacing_ms": 3400}
    for filename in ("e3_rag_dev_bootstrap.cjs", "e3_cohere_meter.cjs", "e3_embedding_cache.py"):
        path = ROOT / "research/scripts" / filename
        cfg["implementation_sha256"][path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
    publish(args.output_dir, {"m2_m4_dev_config.json": (json.dumps(cfg, indent=2, ensure_ascii=False) + "\n").encode()})
    print("PASS config bound to dev, model revision and verified quota reference; no calls made")


if __name__ == "__main__":
    main()
