import sys
import json
import re
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, date, timedelta, timezone


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, required, optional=""):
    keys = set(required.split())
    require(isinstance(obj, dict) and keys <= set(obj) <= keys.union(optional.split()),
            "Check required fields (" + required + ") and remove extra fields.")


def rows(seq, low=0, high=10000):
    require(isinstance(seq, list) and low <= len(seq) <= high,
            f"Expected a list with {low} to {high} rows.")
    return seq


def code(s, limit=64):
    require(isinstance(s, str) and s.isascii() and
            re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", s) and len(s) <= limit,
            "Use short anonymous codes with letters, digits, dots, hyphens or underscores.")
    return s


def strict(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj), "Repeated field in a JSON object.")
    return obj


def nonfinite(_):
    raise ValueError("Invalid numeric constant.")


def period(filename):
    candidates = re.findall(r"(?<!\d)(\d{4})[-_](\d{2})(?!\d)", filename)
    if len(candidates) != 1 or re.search(r"\d{4}[-_]\d{2}[-_]\d{1,2}(?!\d)", filename):
        return None
    y, m = candidates[0]
    return y+"-"+m if int(y) and 1 <= int(m) <= 12 else None


def run(data):
    fields(data, "period checklist files")
    target = data["period"]
    require(isinstance(target, str) and len(target) == 7 and period(target) == target, "Set a valid YYYY-MM.")
    owners, index = {}, defaultdict(list)
    for r in rows(data["checklist"], 1, 1000):
        fields(r, "key", "owner")
        key = code(r["key"])
        require(key not in owners, "Repeated checklist key.")
        who = r.get("owner")
        owners[key] = "Unassigned" if who in (None, "") else code(who)
    for r in rows(data["files"]):
        fields(r, "key filename")
        key = code(r["key"])
        f = r["filename"]
        require(isinstance(f, str) and f.strip() == f and 1 <= len(f) <= 160 and f.isprintable()
                and not any(c in f for c in "/\\:@?") and f not in (".",".."), "Use anonymous filenames only.")
        index[key].append({"filename": f, "month": period(f)})
    checks, actions = [], defaultdict(list)
    for key, owner in owners.items():
        candidates = index.pop(key, [])
        dates = [r["month"] for r in candidates]
        n = dates.count(target)
        issues = []
        if not dates:
            issues.append("Missing")
        if n > 1:
            issues.append("Duplicate")
        if None in dates:
            issues.append("Check date")
        if any(d and d > target for d in dates):
            issues.append("Future")
        if not n and any(d and d < target for d in dates):
            issues.append("Stale")
        if owner == "Unassigned":
            issues.append("No owner")
        checks.append(dict(key=key, owner=owner, status=issues[0] if issues else "Ready",
                           current=n, flags=issues, files=candidates))
        if issues:
            actions[owner].append(dict(key=key, issues=issues))
    ready = sum(not c["flags"] for c in checks)
    return dict(period=target, requests=len(checks), ready=ready, review=len(checks)-ready,
                checks=checks, by_owner=dict(actions), unrequested=dict(index))


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 2, "Usage: python scripts/run.py input.json")
        path = Path(sys.argv[1])
        require(path.is_file() and 0 < path.stat().st_size <= 4000000, "Use a JSON file up to 4 MB.")
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=strict, parse_constant=nonfinite)
        print(json.dumps(run(data), ensure_ascii=True, indent=2, allow_nan=False))
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        print("Input error:", exc, file=sys.stderr)
        sys.exit(2)

