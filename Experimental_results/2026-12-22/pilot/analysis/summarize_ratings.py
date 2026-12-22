#!/usr/bin/env python3
"""Summarize N/V/R subjective ratings and preference for the pilot/main study.

Inputs follow the templates in ../forms/:
  rating_template.csv:
    subject_id,date,condition,condition_order,block_number,
    tlx_mental,tlx_physical,tlx_temporal,tlx_performance,tlx_effort,
    tlx_frustration,tlx_mean,awareness_1to5,distance_perception_1to5,
    unpleasantness_1to5,comment
  preference_template.csv:
    subject_id,date,rank1_condition,rank2_condition,rank3_condition,
    reason_rank1,reason_rank3,liked_wanted_note

Outputs (optional --out-dir):
  ratings_summary.csv   per condition and metric: n, mean, sd, median, q1, q3, min, max
  rating_tests.csv      paired Wilcoxon per metric (N-R primary, N-V, R-V) with
                        Holm correction across the three comparisons per metric
  preference_summary.csv per condition: rank counts, mean rank (1 = best)

Raw TLX: tlx_mean is the mean of the six 0-100 items (performance is reversed:
0 = perfect, 100 = failure). Comparisons use diff = first - second for the
ordered pair, so a positive median_diff for N-R means N > R.

Usage:
  python3 summarize_ratings.py --ratings forms/rating_sheet.csv \\
      --preferences forms/preference_sheet.csv --out-dir analysis_out
"""
import argparse
import csv
import math
import statistics
import sys
import warnings
from pathlib import Path

CONDITIONS = ("N", "V", "R")
TLX_ITEMS = ("tlx_mental", "tlx_physical", "tlx_temporal",
             "tlx_performance", "tlx_effort", "tlx_frustration")
SUBJECTIVE_1TO5 = ("awareness_1to5", "distance_perception_1to5",
                   "unpleasantness_1to5")
METRICS = ("tlx_mean",) + TLX_ITEMS + SUBJECTIVE_1TO5
COMPARISONS = (("N", "R"), ("N", "V"), ("R", "V"))
SCALE_1TO5 = {"awareness_1to5", "distance_perception_1to5", "unpleasantness_1to5"}

SUMMARY_FIELDS = ("condition", "metric", "n", "mean", "sd", "median",
                  "q1", "q3", "min", "max")
TEST_FIELDS = ("metric", "comparison", "n_pairs", "median_diff", "mean_diff",
               "statistic", "p_value", "p_holm", "effect_size_rb")
PREFERENCE_FIELDS = ("condition", "n", "rank1", "rank2", "rank3", "mean_rank")


def _finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _to_float(text):
    text = ("" if text is None else str(text)).strip()
    if text == "":
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _quantile(sorted_values, q):
    """Linear-interpolation quantile (numpy default, type 7)."""
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    pos = q * (len(sorted_values) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = pos - lo
    return (float(sorted_values[lo]) * (1.0 - frac)
            + float(sorted_values[hi]) * frac)


def summary_stats(values):
    vals = [float(v) for v in values if _finite(v)]
    if not vals:
        return dict(n=0, mean=None, sd=None, median=None, q1=None, q3=None,
                    min=None, max=None)
    ordered = sorted(vals)
    sd = statistics.stdev(vals) if len(vals) >= 2 else None
    return dict(
        n=len(vals),
        mean=round(statistics.mean(vals), 4),
        sd=None if sd is None else round(sd, 4),
        median=round(statistics.median(vals), 4),
        q1=None if _quantile(ordered, 0.25) is None else round(_quantile(ordered, 0.25), 4),
        q3=None if _quantile(ordered, 0.75) is None else round(_quantile(ordered, 0.75), 4),
        min=round(min(vals), 4),
        max=round(max(vals), 4),
    )


def load_ratings(paths):
    """Load and validate one or more rating_template.csv files."""
    rows, seen = [], set()
    for path in paths:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for line_no, raw in enumerate(csv.DictReader(fh), start=2):
                if not any((raw.get(k) or "").strip() for k in raw if k):
                    continue
                subject = (raw.get("subject_id") or "").strip()
                condition = (raw.get("condition") or "").strip().upper()
                where = f"{path}:{line_no}"
                if not subject:
                    raise ValueError(f"{where}: subject_id is empty")
                if condition not in CONDITIONS:
                    raise ValueError(f"{where}: condition must be N/V/R, got {condition!r}")
                key = (subject, condition)
                if key in seen:
                    raise ValueError(f"{where}: duplicate row for {key}")
                seen.add(key)
                row = dict(subject_id=subject, date=(raw.get("date") or "").strip(),
                           condition=condition, comment=(raw.get("comment") or "").strip())
                for col in ("condition_order", "block_number"):
                    row[col] = _to_float(raw.get(col))
                for item in TLX_ITEMS:
                    value = _to_float(raw.get(item))
                    if value is not None and not (0.0 <= value <= 100.0):
                        raise ValueError(f"{where}: {item} out of 0-100: {value}")
                    row[item] = value
                for col in SUBJECTIVE_1TO5:
                    value = _to_float(raw.get(col))
                    if value is not None and value not in (1.0, 2.0, 3.0, 4.0, 5.0):
                        raise ValueError(f"{where}: {col} must be an integer 1-5: {value}")
                    row[col] = value
                items = [row[item] for item in TLX_ITEMS]
                computed = (round(statistics.mean(items), 4)
                            if all(v is not None for v in items) else None)
                given = _to_float(raw.get("tlx_mean"))
                if computed is not None and given is not None and abs(computed - given) > 0.05:
                    print(f"warning: {where}: tlx_mean {given} replaced by mean of items {computed}",
                          file=sys.stderr)
                row["tlx_mean"] = computed if computed is not None else given
                rows.append(row)
    return rows


def summarize_ratings(rows):
    out = []
    for cond in CONDITIONS:
        sub = [r for r in rows if r["condition"] == cond]
        if not sub:
            continue
        for metric in METRICS:
            stats = summary_stats([r.get(metric) for r in sub])
            stats.update(condition=cond, metric=metric)
            out.append({key: stats[key] for key in SUMMARY_FIELDS})
    return out


def holm_adjust(p_values):
    """Holm-Bonferroni adjusted p-values; None entries stay None."""
    indexed = [(i, p) for i, p in enumerate(p_values) if p is not None]
    m = len(indexed)
    adjusted = [None] * len(p_values)
    indexed.sort(key=lambda item: item[1])
    running = 0.0
    for rank, (i, p) in enumerate(indexed):
        running = max(running, (m - rank) * p)
        adjusted[i] = min(1.0, running)
    return adjusted


def _wilcoxon(first, second):
    try:
        from scipy.stats import wilcoxon
    except Exception:
        return None, None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            result = wilcoxon(first, second, zero_method="wilcox", alternative="two-sided")
    except ValueError:
        return None, None
    stat, p = float(result.statistic), float(result.pvalue)
    if not (math.isfinite(stat) and math.isfinite(p)):
        return None, None
    return stat, p


def _rank_biserial(first, second):
    """Matched-pairs rank-biserial correlation of (first - second)."""
    diffs = [a - b for a, b in zip(first, second) if a != b]
    n = len(diffs)
    if n == 0:
        return None
    order = sorted(range(n), key=lambda i: abs(diffs[i]))
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(diffs[order[j + 1]]) == abs(diffs[order[i]]):
            j += 1
        mean_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = mean_rank
        i = j + 1
    pos = sum(ranks[idx] for idx in range(n) if diffs[idx] > 0)
    neg = sum(ranks[idx] for idx in range(n) if diffs[idx] < 0)
    total = n * (n + 1) / 2.0
    return round((pos - neg) / total, 4)


def paired_comparisons(rows, metrics=METRICS, comparisons=COMPARISONS):
    by_cond = {}
    for r in rows:
        by_cond.setdefault(r["condition"], {})[r["subject_id"]] = r
    out = []
    for metric in metrics:
        entries = []
        p_values = []
        for first_cond, second_cond in comparisons:
            a = by_cond.get(first_cond, {})
            b = by_cond.get(second_cond, {})
            pairs = [(a[s][metric], b[s][metric])
                     for s in sorted(set(a) & set(b))
                     if _finite(a[s].get(metric)) and _finite(b[s].get(metric))]
            x = [p[0] for p in pairs]
            y = [p[1] for p in pairs]
            diffs = [u - v for u, v in zip(x, y)]
            if len(pairs) >= 1:
                stat, p = _wilcoxon(x, y)
                e_size = _rank_biserial(x, y)
            else:
                stat, p, e_size = None, None, None
            p_values.append(p)
            entries.append(dict(
                metric=metric, comparison=f"{first_cond}-{second_cond}",
                n_pairs=len(pairs),
                median_diff=None if not diffs else round(statistics.median(diffs), 4),
                mean_diff=None if not diffs else round(statistics.mean(diffs), 4),
                statistic=None if stat is None else round(stat, 4),
                p_value=None if p is None else round(p, 6),
                p_holm=None, effect_size_rb=e_size))
        for entry, adjusted in zip(entries, holm_adjust(p_values)):
            entry["p_holm"] = None if adjusted is None else round(adjusted, 6)
        out.extend(entries)
    return out


def load_preferences(paths):
    rows, seen = [], set()
    for path in paths:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for line_no, raw in enumerate(csv.DictReader(fh), start=2):
                if not any((raw.get(k) or "").strip() for k in raw if k):
                    continue
                subject = (raw.get("subject_id") or "").strip()
                where = f"{path}:{line_no}"
                if not subject:
                    raise ValueError(f"{where}: subject_id is empty")
                if subject in seen:
                    raise ValueError(f"{where}: duplicate preference row for {subject}")
                seen.add(subject)
                ranks = []
                for idx in ("rank1_condition", "rank2_condition", "rank3_condition"):
                    value = (raw.get(idx) or "").strip().upper()
                    if value not in CONDITIONS:
                        raise ValueError(f"{where}: {idx} must be N/V/R, got {value!r}")
                    ranks.append(value)
                if sorted(ranks) != sorted(CONDITIONS):
                    raise ValueError(f"{where}: ranks must be a permutation of N,V,R: {ranks}")
                rows.append(dict(subject_id=subject, ranks=ranks))
    return rows


def summarize_preferences(rows):
    out = []
    for cond in CONDITIONS:
        ranks = [r["ranks"].index(cond) + 1 for r in rows]
        if not ranks:
            continue
        out.append(dict(
            condition=cond, n=len(ranks),
            rank1=ranks.count(1), rank2=ranks.count(2), rank3=ranks.count(3),
            mean_rank=round(statistics.mean(ranks), 3)))
    return out


def _write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fields))
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ratings", action="append", required=True,
                        help="rating CSV (rating_template.csv format); repeatable")
    parser.add_argument("--preferences", action="append", default=[],
                        help="preference CSV (preference_template.csv format)")
    parser.add_argument("--out-dir", help="write ratings_summary.csv, rating_tests.csv, "
                        "preference_summary.csv here")
    args = parser.parse_args(argv)

    ratings = load_ratings(args.ratings)
    summary = summarize_ratings(ratings)
    tests = paired_comparisons(ratings)
    preferences = summarize_preferences(load_preferences(args.preferences)) if args.preferences else []

    print(f"ratings: {len(ratings)} rows")
    for cond in CONDITIONS:
        rows = [r for r in summary if r["condition"] == cond]
        if not rows:
            continue
        parts = [f"{r['metric']}={r['median']} (n={r['n']})" for r in rows
                 if r["metric"] in ("tlx_mean", "awareness_1to5",
                                    "distance_perception_1to5", "unpleasantness_1to5")]
        print(f"  {cond}: " + ", ".join(parts))
    if any(r["n_pairs"] for r in tests):
        print("paired comparisons (first - second, Wilcoxon two-sided, Holm per metric):")
        for entry in tests:
            if entry["metric"] not in ("tlx_mean",) + SUBJECTIVE_1TO5:
                continue
            print(f"  {entry['metric']} {entry['comparison']}: n={entry['n_pairs']} "
                  f"median_diff={entry['median_diff']} p={entry['p_value']} "
                  f"p_holm={entry['p_holm']} rb={entry['effect_size_rb']}")
    for entry in preferences:
        print(f"preference {entry['condition']}: mean_rank={entry['mean_rank']} "
              f"(1st={entry['rank1']}, 2nd={entry['rank2']}, 3rd={entry['rank3']}, n={entry['n']})")

    if args.out_dir:
        out = Path(args.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        _write_csv(out / "ratings_summary.csv", SUMMARY_FIELDS, summary)
        _write_csv(out / "rating_tests.csv", TEST_FIELDS, tests)
        if preferences:
            _write_csv(out / "preference_summary.csv", PREFERENCE_FIELDS, preferences)
        print(f"wrote {out}/")


if __name__ == "__main__":
    main()
