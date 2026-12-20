"""Show whether more pages are getting found or the same pages keep getting found."""
import argparse
import csv
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import unquote
from pairs import safe_path


def summarize(source, start, weeks, impressions, clicks):
    stats, first, unique = Counter(), {}, set()
    with source.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        names = reader.fieldnames or []
        if len(set(names)) != len(names) or not {"date", "path", "impressions", "clicks"} <= set(names):
            raise ValueError("expected date,path,impressions,clicks")
        for row in reader:
            err = f"line {reader.line_num}: "
            if None in row or any(v is None for v in row.values()):
                raise ValueError(err + "malformed row")
            day = date.fromisoformat(row["date"])
            week = (day - start).days // 7
            path = row["path"]
            if not 0 <= week < weeks or not safe_path(path):
                raise ValueError(err + "out of range or invalid path")
            path = unquote(path)
            if (day, path) in unique:
                raise ValueError(err + "out of range, invalid path or duplicate day/path")
            unique.add((day, path))
            if not all(re.fullmatch("[0-9]+", row[k]) for k in ("impressions", "clicks")):
                raise ValueError(err + "counts must be nonnegative integers")
            seen, hits = int(row["impressions"]), int(row["clicks"])
            if not seen and hits:
                raise ValueError(err + "clicks without impressions")
            if seen:
                first[path] = min(week, first.get(path, week))
                stats[week, path, "impressions"] += seen
                stats[week, path, "clicks"] += hits
    for metric, expected in [("impressions", impressions), ("clicks", clicks)]:
        if sum(v for (_, _, m), v in stats.items() if m == metric) != expected:
            raise ValueError(f"{metric} differs from the independent page total")
    output = []
    for w in range(weeks):
        for cohort in ["all", *range(w + 1)]:
            paths = [p for p, c in first.items() if c <= w and (cohort == "all" or c == cohort)]
            counts = [sum(stats[w, p, metric] for p in paths) for metric in ("impressions", "clicks")]
            pages = [sum(stats[w, p, metric] > 0 for p in paths) for metric in ("impressions", "clicks")]
            output.append((start + timedelta(days=w*7), "all" if cohort == "all" else cohort+1,
                           len(paths), *pages, *counts))
    return output


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("daily", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--start", type=date.fromisoformat, required=True)
    ap.add_argument("--weeks", type=int, default=4)
    ap.add_argument("--impressions", type=int, required=True)
    ap.add_argument("--clicks", type=int, required=True)
    args = ap.parse_args()
    if not 1 <= args.weeks <= 52:
        ap.error("weeks must be in 1..52")
    try:
        rows = summarize(args.daily, args.start, args.weeks, args.impressions, args.clicks)
        with args.output.open("x", newline="", encoding="utf-8") as out:
            writer = csv.writer(out)
            writer.writerow("week_start first_seen_week observed_to_date pages_shown pages_clicked impressions clicks".split())
            writer.writerows(rows)
    except (ValueError, OSError, csv.Error, OverflowError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
