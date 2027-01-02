"""Reconcile source, medium and exact campaign labels using an approved register."""
import unicodedata

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


def require(test, why):
    if not test:
        raise ValueError(why)


def fields(row, required, label, optional=()):
    required = set(required.split())
    require(isinstance(row, dict), f"{label} must be an object")
    require(required <= row.keys() <= (required | set(optional)), f"Check fields for {label}")


def rows(value, lo, hi, label):
    require(isinstance(value, list) and lo <= len(value) <= hi, f"{label} needs {lo} to {hi} entries")
    return value


def code(value, label):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,47}", value),
            f"{label} needs a short anonymised identifier")
    return value


def unique_keys(pairs):
    out = {}
    for k, value in pairs:
        require(k not in out, "Duplicate key in a JSON object")
        out[k] = value
    return out


def tag(value, label):
    require(isinstance(value, str) and 0 < len(value) <= 100 and value.strip() and value.isprintable(),
            f"{label} must be a nonblank, printable tag of at most 100 characters")
    require(not any(p in value for p in ("://","?","&","=","@")),
            f"{label} must be one clean tracking value, without URLs, contact data or query strings")
    return value


def raw(row, label):
    return tuple(tag(row[k], label+" "+k) for k in ("source","medium","campaign"))


def hint_key(label):
    # Only the suggestion queue uses this key. Attribution never depends on similarity.
    normal = unicodedata.normalize("NFKC",label).casefold()
    return re.sub(r"[\s_./-]+","",normal)


def run(data):
    fields(data, "register traffic", "root")
    exact, hints = defaultdict(set), defaultdict(set)
    for i, link in enumerate(rows(data["register"], 1, 5000, "register"),1):
        label = f"register row {i}"
        fields(link,"offer source medium campaign",label)
        offer = code(link["offer"], label+" offer")
        src, med, name = key = raw(link, label)
        require(offer not in exact[key], f"{label} repeats an existing mapping")
        exact[key].add(offer)
        hint = hint_key(name)
        if hint:
            hints[(src,med,hint)].add(offer)
    row_ids = set()
    grouped, unresolved = {}, {}
    total = 0
    for i, event in enumerate(rows(data["traffic"], 0, 15000, "traffic"), 1):
        label = f"traffic row {i}"
        fields(event, "row source medium campaign visits",label)
        uid = code(event["row"],label+" row")
        require(uid not in row_ids, f"{label} reuses a row ID")
        row_ids.add(uid)
        src, med, name = key = raw(event, label)
        visits = event["visits"]
        require(type(visits) is int and 0<=visits<=10**10, f"{label} requires a nonnegative whole visit count up to 10 billion")
        total += visits
        owners = exact.get(key, set())
        if len(owners)==1:
            offer = next(iter(owners))
            record = grouped.setdefault((src,med,offer), {
                "offer":offer,"source":src,"medium":med,"visits":0,"spellings":{}})
            record["visits"]+=visits
            line = record["spellings"].setdefault(name,{"campaign":name,"visits":0,"traffic_rows":[]})
        else:
            if key not in unresolved:
                candidates = owners or hints.get((src,med,hint_key(name)), set())
                status = "Ambiguous" if owners else "Possible spelling" if candidates else "Unknown"
                unresolved[key]={"source":src,"medium":med,"campaign":name,"visits":0,
                    "status":status,"candidate_count":len(candidates),
                    "candidate_offers":sorted(candidates)[:10],"traffic_rows":[]}
            line=unresolved[key]
        line["visits"]+=visits
        line["traffic_rows"].append({"row":uid,"visits":visits})
    approved = []
    for group in grouped.values():
        group["spellings"]=list(group["spellings"].values())
        approved.append(group)
    approved.sort(key=lambda r:(-len(r["spellings"]),-r["visits"],r["source"],r["medium"],r["offer"]))
    pending=sorted(unresolved.values(),key=lambda r:(-r["visits"],r["source"],r["medium"],r["campaign"]))
    matched=sum(g["visits"] for g in approved)
    held=sum(g["visits"] for g in pending)
    require(matched + held == total, "Check the reconciled visit total")
    return {"raw_rows":len(row_ids),"raw_visits":total,"matched_visits":matched,
            "pending_visits":held,"difference":total-matched-held,
            "approved_groups":approved,"unresolved":pending,
            "next_step":"Ask the campaign owner to resolve held labels, revise a copy of the register and rerun. Similarity never authorises a merge."}

if __name__ == "__main__":
    try:
        require(len(sys.argv) == 2, "Usage: python scripts/run.py input.json")
        source = Path(sys.argv[1])
        require(source.is_file() and source.stat().st_size <= 8_000_000, "Use a local JSON file up to 8 MB")
        data = json.loads(source.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
        print(json.dumps(run(data), allow_nan=False, indent=2))
    except (OSError, ValueError, RecursionError, OverflowError) as exc:
        sys.exit(f"Input check failed. {exc}")
