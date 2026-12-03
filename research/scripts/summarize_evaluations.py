"""Summarize comparable runs without mixing MRC and end-to-end scores."""
import argparse
import io
import json
from pathlib import Path

from evaluate_dev import METRICS
from inventory_sources import ROOT, csv_bytes, publish


def compare(runs):
    key = next(iter(runs))["config"]
    dimensions = ("protocol", "dataset_version", "dataset_sha256", "split", "seed", "context_mode", "condition_id")
    if any(any(r["config"][k] != key[k] for k in dimensions) for r in runs):
        raise ValueError("Evaluation conditions are not comparable")
    names = [r["config"]["method"] for r in runs]
    if len(set(names)) != len(names):
        raise ValueError("One run per method is required in a comparison")
    columns = ["method", "method_version", "rows", "latency_ms_mean", "latency_ms_p95", "latency_scored"]
    for metric in METRICS[key["protocol"]]:
        columns.extend((metric, f"{metric}_scored"))
    rows = []
    for run in runs:
        overall = run["overall"]
        row = {k: run["config"][k] for k in ("method", "method_version")}
        latency = overall["latency_ms"]
        row.update(rows=overall["rows"], latency_ms_mean=latency["mean"], latency_ms_p95=latency["p95"],
                   latency_scored=latency["scored"])
        for metric in METRICS[key["protocol"]]:
            item = overall[metric]
            row[metric], row[f"{metric}_scored"] = item["value"], item["scored"]
        rows.append(row)
    return rows, columns, key["protocol"]


def chart(rows, protocol):
    from matplotlib.figure import Figure
    figure = Figure(figsize=(9, max(2.3, .55 * len(rows) * len(METRICS[protocol]) + 1.1)))
    ax = figure.subplots()
    labels, values = [], []
    for row in rows:
        for metric in METRICS[protocol]:
            value = row[metric]
            if value is not None:
                labels.append(f'{row["method"]} · {metric} (n={row[f"{metric}_scored"]}/{row["rows"]})')
                values.append(value)
    if labels:
        ax.barh(labels, values, color="#246c8a")
        ax.invert_yaxis()
    ax.set(xlim=(0, 1), xlabel="Score on scored rows", title=f"{protocol.upper()} · dev")
    figure.tight_layout()
    b = io.BytesIO()
    figure.savefig(b, format="png", dpi=160)
    return b.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, nargs="+", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--chart", action="store_true")
    args = parser.parse_args()
    out = args.output_dir.resolve()
    if out.is_relative_to(ROOT) and not out.is_relative_to(ROOT / "research/data"):
        parser.error("Use private or ignored research/data output")
    rows, fields, protocol = compare([json.loads(p.read_text(encoding="utf-8")) for p in args.reports])
    files = {"comparison.csv": csv_bytes(rows, fields)}
    if args.chart:
        files["comparison_dev.png"] = chart(rows, protocol)
    publish(out, files)
    print(f"PASS {protocol} comparison methods={len(rows)}")


if __name__ == "__main__":
    main()
