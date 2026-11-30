"""Compare two completed E3 grading sheets without modifying either."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

FIELDS = ("action_ok", "entity_or_count_ok", "relation_coverage_ok",
          "source_text_ok", "source_metadata_ok", "overall_strict_ok")
KEY = ("id", "model")


def load(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {**read_rows(stream)}


def read_rows(stream):
    result = {}
    for row in csv.DictReader(stream):
        key = tuple(row[k] for k in KEY)
        if key in result:
            raise ValueError(f"Duplicate key: {key}")
        for i, field in enumerate(FIELDS):
            allowed = {"0", "1"} if i in (0, 5) else {"", "0", "1"}
            if i not in (0, 5) and row["gold_action"] in ("clarify", "abstain"):
                allowed = {""}
            row[field] = row[field].strip()
            if row[field] not in allowed:
                raise ValueError(f"Invalid or incomplete grade: {key} {field}")
        result[key] = row
    if not result:
        raise ValueError("Empty grading sheet")
    return result


def compare(left, right):
    if left.keys() != right.keys():
        raise ValueError("Grading sheets have different keys")
    for key in left:
        if any(left[key][f] != right[key][f] for f in left[key] if f not in (*FIELDS, "notes")):
            raise ValueError(f"Rubric input fields differ: {key}")
    report, differences = {}, []
    for field in FIELDS:
        pairs = Counter((l[field], right[key][field]) for key, l in left.items())
        both_blank = pairs["", ""]
        only_one = sum(v for (a, b), v in pairs.items() if bool(a) != bool(b))
        n = len(left) - both_blank - only_one
        agree = pairs["0", "0"] + pairs["1", "1"]
        po = agree / n if n else None
        pe = sum(sum(pairs[c, x] for x in "01") * sum(pairs[x, c] for x in "01") for c in "01") / n**2 if n else None
        kappa = (po - pe) / (1 - pe) if pe is not None and pe < 1 else None
        report[field] = dict(paired=n, agreements=agree, agreement=po, kappa=kappa, both_blank=both_blank, one_blank=only_one)
        for key, l in left.items():
            r = right[key]
            if l[field] != r[field]:
                differences.append((*key, field, l[field], r[field], l["notes"], r["notes"]))
    return report, differences


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("vi", "thu", "out"):
        cli.add_argument(f"--{name}", type=Path, required=True)
    args = cli.parse_args()
    report, differences = compare(load(args.vi), load(args.thu))
    args.out.mkdir(parents=True)
    (args.out / "agreement.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (args.out / "disagreements.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((*KEY, "criterion", "vi", "thu", "vi_notes", "thu_notes"))
        writer.writerows(differences)


if __name__ == "__main__":
    main()
