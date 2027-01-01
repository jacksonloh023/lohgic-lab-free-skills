"""Fit weekday thresholds on past deliveries and score held-out schedule dates."""
from datetime import date, timedelta
from collections import defaultdict

import json
import sys
import re
from pathlib import Path


def require(test, why):
    if not test:
        raise ValueError(why)


def fields(obj, keys, where):
    require(type(obj) is dict and set(obj) == set(keys.split()), f"{where} needs exactly {keys}")


def sequence(items, where, limit=1000, least=1):
    require(type(items) is list and least <= len(items) <= limit,
            f"{where} must be a list of {least} to {limit} items")
    return items


def label(s, where, size=80):
    require(type(s) is str and s.strip() == s and 0 < len(s) <= size and s.isprintable(),
            f"{where} needs 1 to {size} printable characters without outer spaces")
    return s


def distinct(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON field")
    return obj


def invalid(_):
    raise ValueError("Use standard JSON values")


def day(value):
    require(type(value) is str and re.fullmatch(r"\d{4}-\d\d-\d\d", value),
            "Dates must be YYYY-MM-DD")
    return date.fromisoformat(value)


WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def clock(value):
    require(type(value) is str and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value), "Expected time HH:MM")
    return int(value[:2]) * 60 + int(value[3:])


def hm(minutes):
    return f"{minutes//60:02d}:{minutes%60:02d}"


def run(data):
    fields(data, "start end evaluate_from weekdays pauses grace_minutes compare_at incidents deliveries", "Input")
    start, end, split = (day(data[k]) for k in ("start", "end", "evaluate_from"))
    require(start < split <= end and (end-start).days < 730, "Use a training and evaluation span of up to 730 days total")
    workdays = sequence(data["weekdays"], "weekdays", 7)
    require(all(k in WEEK for k in workdays) and len(set(workdays)) == len(workdays),
            "Specify unique weekdays from Mon through Sun")
    grace = data["grace_minutes"]
    require(type(grace) is int and 0 <= grace <= 240, "grace_minutes must be 0 to 240")
    fixed = [clock(t) for t in sequence(data["compare_at"], "compare_at", 12)]
    require(len(fixed) == len(set(fixed)), "Repeat comparison time")

    def dates(key):
        values = [day(v) for v in sequence(data[key], key, 730, 0)]
        require(len(values) == len(set(values)) and all(start <= v <= end for v in values),
                f"{key} must contain unique dates in range")
        return set(values)

    pauses = dates("pauses")
    incidents = dates("incidents")
    calendar = [start + timedelta(days=i) for i in range((end - start).days+1)]
    scheduled = [d for d in calendar if WEEK[d.weekday()] in workdays and d not in pauses]
    require(incidents.issubset(scheduled), "Incident marked on a planned day off")
    arrivals = {}
    for entry in sequence(data["deliveries"], "deliveries", 730):
        fields(entry, "day time", "Delivery")
        d = day(entry["day"])
        require(start <= d <= end and d not in arrivals, "Use one delivery per date in range")
        arrivals[d] = clock(entry["time"])

    train = defaultdict(list)
    evaluation = []
    for d in scheduled:
        if d >= split:
            evaluation.append(d)
        elif d in arrivals and d not in incidents:
            train[WEEK[d.weekday()]].append(arrivals[d])
    require(evaluation, "No scheduled days to evaluate")
    limits, training = {}, []
    for k in WEEK:
        if k not in workdays:
            continue
        times = sorted(train[k])
        require(len(times) >= 3, f"Need three ordinary training deliveries for {k}")
        p90 = times[(9 * len(times) - 1) // 10]
        limits[k] = min(p90 + grace, 1439)
        training.append(dict(weekday=k, samples=len(times), p90=hm(p90), threshold=hm(limits[k]),
                             capped_at_midnight=p90 + grace > 1439))

    def score(name, cutoffs):
        records = []
        for d in evaluation:
            k = WEEK[d.weekday()]
            at = arrivals.get(d)
            flag = at is None or at > cutoffs[k]
            incident = at is None or d in incidents
            outcome = ("detected" if flag else "missed") if incident else ("false_alarm" if flag else "quiet")
            records.append(dict(day=d.isoformat(), weekday=k, threshold=hm(cutoffs[k]),
                                delivery=hm(at) if at is not None else None, outcome=outcome))
        def count(label):
            return sum(r["outcome"] == label for r in records)
        return dict(policy=name, alerts=count("detected")+count("false_alarm"), detected=count("detected"),
                    false_alarms=count("false_alarm"), missed=count("missed"), days=records)

    policies = [score("By weekday", limits)] + [score(hm(t), dict.fromkeys(workdays, t)) for t in sorted(fixed)]
    return dict(calendar_days=len(calendar), planned_days_off=len(calendar)-len(scheduled),
                excluded_deliveries=sorted(d.isoformat() for d in arrivals if d not in scheduled),
                evaluation_days=len(evaluation), missing_dates=[d.isoformat() for d in scheduled if d not in arrivals],
                training=training, policies=policies)


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 2, "Usage: python scripts/run.py input.json")
        path = Path(sys.argv[1])
        require(path.is_file() and path.stat().st_size <= 4_000_000, "Choose a file up to 4 MB")
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=distinct, parse_constant=invalid)
        print(json.dumps(run(data), ensure_ascii=True, allow_nan=False, indent=2))
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        sys.exit(2)
