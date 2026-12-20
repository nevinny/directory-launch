"""Match comparable directory pages and freeze a randomized assignment."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import random
import re
from urllib.parse import unquote

FIELDS = ["path", "stratum", "impressions", "clicks"]


def safe_path(path):
    if not path.startswith("/") or re.search(r"%(?![0-9a-fA-F]{2})", path):
        return False
    decoded = unquote(path, errors="strict")
    return (not any(c.isspace() or not c.isprintable() or c in "\\?#%" for c in decoded)
            and "//" not in decoded and decoded.count("/") == path.count("/")
            and not {".", ".."}.intersection(decoded.split("/")))


def read_pages(source):
    groups = defaultdict(list)
    seen = set()
    with source.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if sorted(reader.fieldnames or []) != sorted(FIELDS):
            raise ValueError("expected columns: " + ",".join(FIELDS))
        for row in reader:
            error = f"line {reader.line_num}: "
            if None in row or not all(row[k] and row[k].strip() for k in FIELDS):
                raise ValueError(error + "missing or extra field")
            path, group, views, clicks = (row[k] for k in FIELDS)
            if not safe_path(path) or unquote(path) in seen:
                raise ValueError(error + "unsafe or duplicate path")
            if group != group.strip() or not group.isprintable() or group[0] in "=+-@":
                raise ValueError(error + "invalid stratum label")
            if not all(re.fullmatch("[0-9]+", x) for x in (views, clicks)):
                raise ValueError(error + "expected nonnegative integer counts")
            if not int(views) and int(clicks):
                raise ValueError(error + "clicks without impressions")
            seen.add(unquote(path))
            groups[group].append((int(views), int(clicks), path))
    return groups


def match(groups, seed, limit):
    candidates = []
    for label in sorted(groups):
        previous = None
        for page in sorted(groups[label]):
            # At most 50% more impressions than the lower page. Zero pairs only with zero.
            if previous is not None and 2 * page[0] <= 3 * previous[0]:
                candidates.append((label, previous, page))
                previous = None
            else:
                previous = page
    rng = random.Random(seed)
    rng.shuffle(candidates)
    for i, (label, a, b) in enumerate(candidates[:limit], start=1):
        if rng.random() < 0.5:
            a, b = b, a
        for arm, (views, clicks, path) in (("treatment", a), ("control", b)):
            yield i, arm, path, label, views, clicks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("assignment", type=Path)
    parser.add_argument("--seed", required=True)
    parser.add_argument("--limit", type=int, default=30, help="maximum number of pairs")
    args = parser.parse_args()
    if args.limit < 1 or not args.seed.strip():
        parser.error("provide a positive limit and nonempty seed")
    try:
        groups = read_pages(args.baseline)
        rows = list(match(groups, args.seed, args.limit))
        count = sum(map(len, groups.values()))
        if not rows:
            parser.error(f"no comparable pairs, unassigned={count}")
        with args.assignment.open("x", encoding="utf-8", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(["pair", "arm", *FIELDS])
            writer.writerows(rows)
        print(f"pairs={len(rows)//2} unassigned={count-len(rows)}")
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
