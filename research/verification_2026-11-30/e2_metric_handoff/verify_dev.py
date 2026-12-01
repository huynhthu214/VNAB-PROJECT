"""Reproduce the frozen E2 metrics offline using only released train/dev."""
import argparse
import ast
from collections import Counter
import csv
import hashlib
import inspect
import io
import json
import math
from pathlib import Path
import statistics
import subprocess
from zipfile import ZipFile

from context_only import context_reader, nfc
from e2_metrics import norm, scores

COMMIT = "1b5121cb7dce19c410bb0ef0825fc78dd3663236"
SOURCE = "research/verification_2026-11-30/audit_saved.py"
ROOT = Path(__file__).resolve().parents[3]
RESEARCH = ROOT / "research"


def git_show(path):
    return subprocess.check_output(
        ["git", "-c", f"safe.directory={ROOT.as_posix()}", "-C", str(ROOT), "show", f"{COMMIT}:{path}"]
    ).decode("utf-8-sig")


def verify_original():
    source = git_show(SOURCE)
    definitions = {n.name: n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}
    for fn in (nfc, context_reader, norm, scores):
        assert inspect.getsource(fn).rstrip("\n") == ast.get_source_segment(source, definitions[fn.__name__])
    return source


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run():
    verify_original()
    audit = json.loads(git_show("research/verification_2026-11-30/audit_results.json"))
    release_path = RESEARCH / "handoff/v1.0/vnab-dataset-v1.0.zip"
    assert sha(release_path) == audit["dataset_sha256"]
    with ZipFile(release_path) as z:
        data = {s: [json.loads(row) for row in z.read(f"mrc_{s}.jsonl").splitlines()] for s in ("train", "dev")}
    archive = RESEARCH / "reports/E2/full/vnab_20261127_151306_dev_results.zip"
    with ZipFile(archive) as z:
        stored = {tag: list(csv.DictReader(io.StringIO(z.read(f"{tag}_predictions.csv").decode("utf-8-sig"), newline="")))
                  for tag in ("M1_dev", "M2_best_dev")}
        reports = {tag: json.loads(z.read(f"{tag}_metrics.json")) for tag in stored}

    grader = (RESEARCH / "scripts/grade_e2_test.py").read_text(encoding="utf-8-sig")
    notebook = json.loads((RESEARCH / "05_E2_AdminQA_Independent_Test.ipynb").read_text(encoding="utf-8-sig"))
    cells = ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]
    book_source = "\n".join(c for c in cells if "def score_one(" in c or "def normalize_answer(" in c)

    def load_defs(source, names):
        nodes = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name in names]
        assert {node.name for node in nodes} == set(names)
        namespace = dict(unicodedata=__import__("unicodedata"), Counter=Counter,
                         collections=__import__("collections"), nfc=nfc)
        exec(compile(ast.Module(body=nodes, type_ignores=[]), "<isolated metric definitions>", "exec"), namespace)
        return namespace

    book = load_defs(book_source, {"score_one", "normalize_answer"})["score_one"]
    script = load_defs(grader, {"norm", "score"})["score"]

    def compare(prediction, golds):
        for gold in golds:
            assert scores(prediction, [gold]) == book(prediction, gold) == script(prediction, gold)

    def summarize(pairs, legacy):
        metrics = {}
        for label, punctuation in (("strict", False), ("normalized", True)):
            per_row = [scores(p, g, punctuation) for p, g in pairs]
            full = [statistics.mean(column) * 100 for column in zip(*per_row)]
            assert [round(value, 6) for value in full] == legacy[label]
            metrics[label] = {"em_percent": full[0], "f1_percent": full[1]}
            if label == "strict":
                metrics["strict_exact"] = sum(r[0] for r in per_row)
        return {"n": len(pairs), **metrics}

    fixtures = [
        (" Prefix CO\u0301  TE\u0302N GO\u0323I LA\u0300 Xa\u0303 A. End", "X\u00e3 A"),
        ("c\u00f3 t\u00ean g\u1ecdi l\u00e0 A; c\u00f3 t\u00ean g\u1ecdi l\u00e0 B.", "A"),
        ("marker absent", ""),
        ("c\u00f3 t\u00ean g\u1ecdi l\u00e0 A\nB", "A"),
    ]
    for context, expected in fixtures:
        assert context_reader(context) == expected
    examples = [
        ("", [""], (1, 1.0), (1, 1.0)),
        ("", ["X"], (0, 0.0), (0, 0.0)),
        ("A A", ["A"], (0, 2 / 3), (0, 2 / 3)),
        (" X\u00e3 A.", ["Xa\u0303 A"], (0, 0.5), (1, 1.0)),
        ("Xa A", ["X\u00e3 A"], (0, 0.5), (0, 0.5)),
        ("A\u2014B + C", ["a b + c"], (0, 4 / 7), (1, 1.0)),
        ("a b", ["a", "A B"], (1, 1.0), (1, 1.0)),
    ]
    for pred, golds, strict, normalized in examples:
        assert scores(pred, golds) == strict and scores(pred, golds, True) == normalized
        compare(pred, golds)
    assert scores("anything", []) == ()

    context_results = {}
    for split, expected in (("train", 126), ("dev", 37)):
        entries = data[split]
        prediction = [context_reader(row["context"]) for row in entries]
        pairs = list(zip(prediction, (row["answers"]["text"] for row in entries)))
        result = summarize(pairs, audit["e2"]["context_only_reader"][split])
        assert result["n"] == result["strict_exact"] == expected
        context_results[split] = result

    model_results = {}
    for tag, predictions in stored.items():
        assert len(predictions) == len(data["dev"]) == 37
        pairs = []
        for p, row in zip(predictions, data["dev"]):
            assert p["id"] == row["id"] and p["question"] == row["question"]
            golds = json.loads(p["gold_answers"])
            assert golds == row["answers"]["text"]
            strict = scores(p["prediction"], golds)
            assert all(math.isclose(a, float(p[k]), abs_tol=1e-9) for a, k in zip(strict, ("em", "f1")))
            compare(p["prediction"], golds)
            pairs.append((p["prediction"], golds))
        result = summarize(pairs, audit["e2"][tag])
        for metric, saved in (("em_percent", "EM_percent"), ("f1_percent", "F1_percent")):
            assert math.isclose(result["strict"][metric], reports[tag][saved], abs_tol=1e-12)
        model_results[tag] = result
    return dict(status="PASS", commit=COMMIT, source=SOURCE, release_sha256=sha(release_path),
                prediction_zip_sha256=sha(archive), context_only=context_results, dev=model_results,
                comparisons=dict(exact_source_functions=4, saved_model_predictions=74,
                                 notebook05_and_grader_strict_equivalent=True,
                                 reader_fixtures=len(fixtures), metric_fixtures=len(examples) + 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write JSON to a new file")
    args = parser.parse_args()
    output = json.dumps(run(), indent=2) + "\n"
    if args.output is None:
        print(output, end="")
    else:
        with args.output.open("x", encoding="utf-8", newline="\n") as f:
            f.write(output)


if __name__ == "__main__":
    main()
