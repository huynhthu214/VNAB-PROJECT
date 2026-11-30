"""Validate the confirmed E3 dev review and export aggregate tables and figures."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

MODELS = ("rule_based", "naive_rag", "modular_rag")
LABELS = ("Rule-based", "Naive RAG", "Modular RAG")
CRITERIA = ("Action", "Entity/count", "Relation", "Source text", "Source metadata", "Overall")
PROVINCES = ("Tỉnh An Giang", "Tỉnh Cà Mau", "Thành phố Cần Thơ", "Tỉnh Đồng Nai",
             "Tỉnh Đồng Tháp", "Tỉnh Tây Ninh", "TP. Hồ Chí Minh", "Tỉnh Vĩnh Long", "Ngoài phạm vi")
TYPES = tuple(f"T{i}" for i in range(1, 9))
NOTE_TAGS = {
    "synthetic_only_metadata": "metadata chỉ chứa nguồn synthetic nội bộ",
    "in_scope_refusal": "từ chối sai câu thuộc phạm vi",
    "missing_clarification": "không yêu cầu làm rõ",
    "incomplete_reverse_relation": "(1/3",
    "out_of_scope_message_narrow": "chưa phản ánh đủ phạm vi",
    "t6_relation_applicability": "nếu t6 không áp dụng s",
    "partial_relation_explicitness": "bắt buộc nêu rõ",
    "t1_t7_relation_wording": "cách nói “thuộc” được chấp nhận",
}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(blank, confirmed):
    require(len(blank) == len(confirmed) == 151, "Expected 150 review records")
    header = blank[0]
    require(len(header) == 23 and header == confirmed[0], "Headers differ")
    require(tuple(header[16:]) == ("action_ok", "entity_or_count_ok", "relation_coverage_ok",
                                   "source_text_ok", "source_metadata_ok", "overall_strict_ok", "notes"),
            "Q–W header mismatch")
    records = confirmed[1:]
    for pos, (original, row) in enumerate(zip(blank[1:], records), 2):
        require(len(row) == len(original) == 23 and row[:16] == original[:16], f"A–P mismatch at row {pos}")
        require(not any(original[16:]), f"Blank contains a grade at row {pos}")
        require(row[3].split("_")[0] in TYPES and row[2] in PROVINCES, f"Invalid category at row {pos}")
        action = row[7]
        require(action in ("answer", "clarify", "abstain"), f"Invalid target action at row {pos}")
        grades = row[16:22]
        require(all(v in ("", "0", "1") for v in grades), f"Invalid Q–V at row {pos}")
        if action == "answer":
            require(all(grades), f"Missing applicable grade at row {pos}")
            expected = all(v == "1" for v in grades[:5])
        else:
            require(grades[0] and grades[-1] and not any(grades[1:5]), f"Incorrect N/A at row {pos}")
            expected = grades[0] == "1"
        require(grades[-1] == str(int(expected)), f"Overall contradiction at row {pos}")
    pairs = Counter((r[1], r[4]) for r in records)
    ids = {k[0] for k in pairs}
    require(len(ids) == 50 and pairs == Counter((i, m) for i in ids for m in MODELS),
            "Incomplete or duplicate question/method pairs")
    return records


def summarize(records, selector=None, groups=("",)):
    for group in groups:
        for model in MODELS:
            subset = [r for r in records if r[4] == model and (selector is None or selector(r) == group)]
            for i, label in enumerate(CRITERIA, 16):
                counts = Counter(r[i] for r in subset)
                applicable = counts["0"] + counts["1"]
                yield (group, model, label, len(subset), applicable, counts["1"], counts["0"], counts[""],
                       round(counts["1"] * 100 / applicable, 4) if applicable else "")


def note_categories(row):
    note = row[22].lower()
    return [name for name, marker in NOTE_TAGS.items() if marker in note]


def export_csv(path, header, records):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(records)


def figures(out, overall, by_type, by_province):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = ("#205b73", "#b25f2d", "#69823d")
    fig, ax = plt.subplots(figsize=(9.2, 4.5), layout="constrained")
    for i, (model, label, color) in enumerate(zip(MODELS, LABELS, colors)):
        bars = [r for r in overall if r[1] == model]
        xs = [j + (i - 1) * .25 for j in range(len(bars))]
        ax.bar(xs, [r[-1] for r in bars], width=.23, label=label, color=color)
    ax.set(xticks=range(len(CRITERIA)), xticklabels=CRITERIA, ylim=(0, 108),
           ylabel="Tỷ lệ đạt / số trường hợp áp dụng (%)",
           title="E3 dev có cấp tỉnh — kết quả theo tiêu chí")
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.13), ncols=3, frameon=False)
    ax.grid(axis="y", alpha=.2)
    ax.set_axisbelow(True)
    fig.savefig(out / "e3_dev_criteria.png", dpi=220)
    plt.close(fig)

    for dataset, groups, label, filename in (
        (by_type, TYPES, "loại câu hỏi", "e3_dev_by_type.png"),
        (by_province, PROVINCES, "tỉnh/thành", "e3_dev_by_province.png"),
    ):
        fig, ax = plt.subplots(figsize=(8.8, 5.6), layout="constrained")
        lookup = {(r[0], r[1]): r for r in dataset if r[2] == "Overall"}
        values = [[lookup[g, m][-1] for m in MODELS] for g in groups]
        image = ax.imshow(values, vmin=0, vmax=100, cmap="Blues", aspect="auto")
        for y, group in enumerate(groups):
            for x, model in enumerate(MODELS):
                row = lookup[group, model]
                ax.text(x, y, f"{row[5]}/{row[4]}", ha="center", va="center",
                        color="white" if row[-1] >= 60 else "#142333")
        ax.set(xticks=range(len(MODELS)), xticklabels=LABELS, yticks=range(len(groups)), yticklabels=groups,
               title=f"E3 dev có cấp tỉnh — Overall theo {label}")
        fig.colorbar(image, ax=ax, label="Tỷ lệ đạt (%)")
        fig.savefig(out / filename, dpi=220)
        plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("blank", "suggested", "official", "out"):
        p.add_argument(f"--{name}", type=Path, required=True)
    args = p.parse_args()
    confirmed = args.suggested.read_bytes()
    records = verify(read(args.blank), read(args.suggested))
    # Avoid replacing a file that already matches the confirmed review.
    if not args.official.exists() or args.official.read_bytes() != confirmed:
        args.official.write_bytes(confirmed)
    require(args.official.read_bytes() == confirmed, "Official review differs from confirmed bytes")
    args.out.mkdir(parents=True, exist_ok=True)
    overall = list(summarize(records))
    by_type = list(summarize(records, lambda r: r[3].split("_")[0], TYPES))
    by_subtype = list(summarize(records, lambda r: r[3], ("T8_ambiguous", "T8_out_of_scope")))
    by_province = list(summarize(records, lambda r: r[2], PROVINCES))
    header = ("group", "model", "criterion", "total", "applicable", "pass", "fail", "not_applicable", "pass_pct")
    for name, stats in (("by_method", overall), ("by_type", by_type),
                        ("by_t8_subtype", by_subtype), ("by_province", by_province)):
        export_csv(args.out / f"{name}.csv", header, stats)
    tagged = [(r, note_categories(r)) for r in records]
    detail = [(r[0], r[1], r[4], r[3], r[2], ";".join(label for label, grade in zip(CRITERIA, r[16:22]) if grade == "0"),
               ";".join(tags), r[22]) for r, tags in tagged if "0" in r[16:22] or tags]
    export_csv(args.out / "notes_detail.csv",
               ("index", "id", "model", "type", "province", "failed_criteria", "note_tags", "notes"), detail)
    tags_count = Counter((r[4], tag) for r, tags in tagged for tag in tags)
    export_csv(args.out / "notes_by_category.csv", ("model", "note_tag", "count"),
               [(m, k, tags_count[m, k]) for k in NOTE_TAGS for m in MODELS])
    figures(args.out, overall, by_type, by_province)
    audit = dict(status="PASS", rows=len(records), per_method={m: 50 for m in MODELS},
                 verified=["A–P", "valid and applicable Q–V", "Overall", "unique ID/method"],
                 overall_rule="answer: Q AND R AND S AND T AND U; clarify/abstain: Q",
                 review_method="AI-assisted review checked and confirmed by Vi",
                 confirmation_client_date="2026-11-30",
                 official_sha256=hashlib.sha256(confirmed).hexdigest(),
                 blank_sha256=hashlib.sha256(args.blank.read_bytes()).hexdigest())
    (args.out / "review_validation.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PASS 150 confirmed rows, A–P unchanged, Q–V and Overall validated")


if __name__ == "__main__":
    main()
