"""Capture raw E3 predictions from an explicitly authorized loopback backend."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import subprocess
from statistics import median
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from evaluate_dev import RELEASE, frozen_digest, score, summarize
from group_relations import read_jsonl
from import_legacy import jsonl
from inventory_sources import ROOT, digest, publish

MODELS = ("rule_based", "naive_rag", "modular_rag", "advanced_rag")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api_base(value):
    u = urlparse(value)
    if (u.scheme != "http" or u.hostname != "127.0.0.1" or not u.port or u.username or u.password
            or u.path.rstrip("/") != "/api/v1" or u.query or u.fragment):
        raise ValueError("Use an approved isolated http://127.0.0.1:<port>/api/v1 endpoint")
    return value.rstrip("/")


def validate_input(items):
    if (not items or any(set(q) != {"id", "question"} or not isinstance(q["question"], str)
                         or not 0 < len(q["question"]) <= 500 for q in items)
            or len({q["id"] for q in items}) != len(items)):
        raise ValueError("E3 requires unique IDs and question-only inputs")


def private_file(folder, filename):
    if folder.resolve().is_relative_to(ROOT):
        raise ValueError("Test files must be outside the repository")
    sums = {name: sha for sha, name in (line.split("  ", 1) for line in
            (folder / "checksums.sha256").read_text(encoding="utf-8").splitlines())}
    path = folder / filename
    if digest(path.read_bytes()) != sums.get(filename):
        raise ValueError("Frozen test file checksum mismatch")
    return path


def classify(status, payload):
    if not 200 <= status < 300:
        return "api_error", {}
    if not isinstance(payload, dict) or payload.get("success") is not True or not isinstance(payload.get("data"), dict):
        return "invalid_response", {}
    data = payload["data"]
    if data.get("answer_type") == "no_answer":
        return "no_answer", data
    if not isinstance(data.get("answer"), str) or not data["answer"].strip():
        return "invalid_response", data
    return "answered", data


def request_one(opener, base, q, model, provider, timeout):
    body = {"question": q["question"], "model": model, "llm_provider": provider}
    request = Request(base + "/qa/ask", data=json.dumps(body).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
    start = time.perf_counter()
    failure = None
    try:
        with opener.open(request, timeout=timeout) as response:
            status, raw = response.status, response.read()
    except HTTPError as exc:
        status, raw = exc.code, exc.read()
    except (URLError, TimeoutError, OSError) as exc:
        status, raw, failure = None, b"", type(exc).__name__
    elapsed = (time.perf_counter() - start) * 1000
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        payload = None
    outcome, data = classify(status, payload) if status is not None else ("transport_error", {})
    return dict(id=q["id"], latency_ms=elapsed, outcome=outcome, http_status=status,
                api_error_code=payload.get("error_code") if isinstance(payload, dict) else None,
                transport_error=failure, raw=payload if payload is not None else raw.decode("utf-8", "replace"),
                raw_sha256=digest(raw), qa_log_id=data.get("qa_log_id"),
                action="abstain" if outcome == "no_answer" else None,
                entity_ids=None, relations=None, citations=None, count=None)


def coverage(rows):
    latencies = sorted(q["latency_ms"] for q in rows)
    return dict(requests=len(rows), outcomes=dict(Counter(q["outcome"] for q in rows)),
                responses_with_qa_log_id=sum(q["qa_log_id"] is not None for q in rows),
                first_request_ms=rows[0]["latency_ms"],
                latency_ms_mean=sum(latencies) / len(latencies), latency_ms_p50=median(latencies),
                latency_ms_p95=latencies[math.ceil(.95 * len(latencies)) - 1])


def smoke_rows(dev, size):
    picked, provinces, types = [], set(), set()
    remaining = list(dev)
    while remaining and len(picked) < size:
        row = min(remaining, key=lambda q: (q["type"] in types, q["province"] in provinces))
        remaining.remove(row)
        picked.append(row)
        provinces.add(row["province"])
        types.add(row["type"])
    return picked


def run(args):
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    base = api_base(cfg["api_base"])
    out = args.output_dir.resolve()
    if (cfg["dataset_version"] != "v1.0" or args.model not in cfg["models"]
            or cfg["provider"] not in {"gemini", "cohere"} or cfg["context_mode"] != "question_only_no_oracle_scope"
            or type(cfg.get("seed")) is not int
            or not all(cfg.get(k) for k in ("runtime_confirmation", "write_approval_reference", "provider_approval_reference"))
            or not all(cfg.get("retrieval_snapshot", {}).get(k) for k in ("chunks", "legal_documents", "structured_lookup"))):
        raise ValueError("Confirm runtime, logging, provider and retrieval snapshot before running")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
    if revision != cfg["backend_git_commit"] or any(
            digest((ROOT / p).read_bytes()) != expected for p, expected in cfg["implementation_sha256"].items()):
        raise ValueError("Backend implementation differs from configuration")
    if not args.authorize_qa_logs:
        raise ValueError("Explicit qa_logs write authorization is required before POST")
    if args.split == "dev":
        if not out.is_relative_to(ROOT / "research/data"):
            raise ValueError("Dev output must use ignored research/data")
        gold = RELEASE / "qa_dev.jsonl"
        if frozen_digest(gold) != cfg["qa_dev_sha256"]:
            raise ValueError("Dev input does not match config")
        dev = read_jsonl(gold)
        if args.dev_smoke_size:
            dev = smoke_rows(dev, args.dev_smoke_size)
        samples = [{k: q[k] for k in ("id", "question")} for q in dev]
    else:
        if args.dev_smoke_size:
            raise ValueError("Smoke sampling is only available on dev")
        if cfg.get("status") != "locked" or not all(cfg.get(key) for key in (
                "dev_decision_reference", "test_write_approval_reference", "test_provider_approval_reference")):
            raise ValueError("Test needs a config locked after dev and explicit test logging/provider authorization")
        if not args.private_test_dir or out.is_relative_to(ROOT):
            raise ValueError("Test input and output must be private")
        candidate = private_file(args.private_test_dir, f"{args.split}_e3_input_only.jsonl")
        if digest(candidate.read_bytes()) != cfg.get("test_input_sha256", {}).get(args.split):
            raise ValueError("Test input does not match locked config")
        samples = read_jsonl(candidate)
    validate_input(samples)
    if out.exists():
        raise ValueError("Use a fresh run directory to avoid duplicate writes")
    opener = build_opener(ProxyHandler({}), NoRedirect)
    with opener.open(base + "/health", timeout=5) as response:
        health = json.load(response)
    if not health.get("success") or health.get("data", {}).get("db") != "connected":
        raise ValueError("Read-only health check failed")
    out.mkdir(parents=True, exist_ok=False)
    bound = {"split": args.split, "model": args.model, "input_rows": len(samples),
             "phase": "smoke" if args.dev_smoke_size else "batch", "client_retries": 0,
             "input_sha256": digest(jsonl(samples)), "config_sha256": digest(args.config.read_bytes())}
    publish(out, {"run_context.json": (json.dumps(bound, indent=2) + "\n").encode(),
                  "run_config.json": args.config.read_bytes()})
    rows = []
    with (out / "predictions_raw.jsonl").open("xb") as raw:
        for q in samples:
            row = request_one(opener, base, q, args.model, cfg["provider"], cfg["timeout_s"])
            raw.write(jsonl([row]))
            raw.flush()
            rows.append(row)
            if args.stop_on_api_error and row["outcome"] in {"api_error", "invalid_response", "transport_error"}:
                break
    summary = {**coverage(rows), "prediction_sha256": digest((out / "predictions_raw.jsonl").read_bytes())}
    if len(rows) != len(samples):
        summary.update(partial=True, expected_requests=len(samples))
    publish(out, {"coverage.json": (json.dumps(summary, indent=2) + "\n").encode()})
    print(f"Captured {len(rows)} outcomes; coverage.json distinguishes API errors and no_answer")
    if len(rows) != len(samples) or (args.stop_on_api_error and rows[-1]["outcome"] in
                                    {"api_error", "invalid_response", "transport_error"}):
        raise SystemExit("Run stopped on an API error; inspect local artifacts before re-authorizing")


def grade(args):
    run_dir = args.run_dir.resolve()
    bound = json.loads((run_dir / "run_context.json").read_text(encoding="utf-8"))
    cfg = json.loads((run_dir / "run_config.json").read_text(encoding="utf-8"))
    captured = json.loads((run_dir / "coverage.json").read_text(encoding="utf-8"))
    raw_file = run_dir / "predictions_raw.jsonl"
    if (bound["split"] != args.split or digest(raw_file.read_bytes()) != captured["prediction_sha256"]
            or digest((run_dir / "run_config.json").read_bytes()) != bound["config_sha256"]):
        raise ValueError("Captured run provenance mismatch")
    out = args.output_dir.resolve()
    if args.split == "dev":
        gold = RELEASE / "qa_dev.jsonl"
        if not out.is_relative_to(ROOT / "research/data") or frozen_digest(gold) != cfg["qa_dev_sha256"]:
            raise ValueError("Invalid dev scoring path or hash")
    else:
        if cfg.get("status") != "locked" or not args.private_test_dir or any(
                path.is_relative_to(ROOT) for path in (out, run_dir, args.annotations.resolve())):
            raise ValueError("Locked test scoring inputs and outputs must be private")
        gold = private_file(args.private_test_dir, f"{args.split}_qa_test.jsonl")
    raw = read_jsonl(raw_file)
    annotation_rows = read_jsonl(args.annotations)
    annotations = {row["id"]: row for row in annotation_rows}
    if len(annotations) != len(annotation_rows) or set(annotations) != {q["id"] for q in raw}:
        raise ValueError("Annotations must cover every outcome exactly once")
    predictions = []
    for item in raw:
        data = {k: annotations[item["id"]].get(k) for k in ("entity_ids", "relations", "action", "citations", "count")}
        if item["outcome"] in {"api_error", "invalid_response", "transport_error"} and any(
                value is not None for value in data.values()):
            raise ValueError("System errors must remain unscored")
        predictions.append({"id": item["id"], "latency_ms": item["latency_ms"], **data})
    references = read_jsonl(gold)
    if digest(jsonl([{k: row[k] for k in ("id", "question")} for row in references])) != bound["input_sha256"]:
        raise ValueError("Predictions do not correspond to this frozen input")
    details = score(references, predictions, "e2e")
    method = bound["model"]
    provenance = dict(protocol="e2e", dataset_version=cfg["dataset_version"], split=args.split, seed=cfg["seed"],
                      dataset_sha256=digest(gold.read_bytes()), context_mode=cfg["context_mode"],
                      condition_id=f"{bound['config_sha256']}/{args.split}", method=method,
                      method_version=(cfg["backend_git_commit"] if method == "rule_based" else
                                      cfg["provider_models"][cfg["provider"]]))
    summary = {**summarize(details, "e2e"), "system_and_coverage": captured,
               "config": provenance, "run_context": bound, "annotations_sha256": digest(args.annotations.read_bytes())}
    publish(out, {"evaluation.json": (json.dumps(summary, indent=2, ensure_ascii=False) + "\n").encode(),
                  "per_sample.jsonl": jsonl(details)})
    print(f"Scored {args.split} separately; coverage is reported with metrics")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    execute = sub.add_parser("run")
    scoring = sub.add_parser("grade")
    for cli in (execute, scoring):
        cli.add_argument("--split", choices=("dev", "main", "challenge"), required=True)
        cli.add_argument("--private-test-dir", type=Path)
        cli.add_argument("--output-dir", type=Path, required=True)
    execute.add_argument("--config", type=Path, required=True)
    execute.add_argument("--model", choices=MODELS, required=True)
    execute.add_argument("--authorize-qa-logs", action="store_true")
    execute.add_argument("--dev-smoke-size", type=int, choices=range(5, 11))
    execute.add_argument("--stop-on-api-error", action="store_true")
    scoring.add_argument("--run-dir", type=Path, required=True)
    scoring.add_argument("--annotations", type=Path, required=True)
    args = parser.parse_args()
    (run if args.command == "run" else grade)(args)


if __name__ == "__main__":
    main()
