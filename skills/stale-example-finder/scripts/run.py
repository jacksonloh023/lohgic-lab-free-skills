"""Check Python and Markdown snippets against supplied SDK interface changes."""
import argparse
import ast
import json
import keyword
import re
from pathlib import Path

def check(ok, message):
    if not ok:
        raise ValueError(message)


def fields(data, required, optional=()):
    check(isinstance(data, dict), "Expected a JSON object")
    check(not (set(required) - data.keys()), "Required fields: " + ", ".join(required))
    extra = set(data) - set(required) - set(optional)
    check(not extra, "Unexpected field(s): " + ", ".join(sorted(extra)))


def string(value):
    return isinstance(value, str) and bool(value.strip())


def unique(pairs):
    data = {}
    for key, value in pairs:
        check(key not in data, f"Duplicate JSON key {key!r}")
        data[key] = value
    return data


def invalid_num(value):
    raise ValueError("Expected a finite number")


def read_input(path):
    with Path(path).open("rb") as handle:
        raw = handle.read(4_000_001)
    check(len(raw) <= 4_000_000, "Input exceeds 4 MB")
    text = raw.decode("utf-8-sig")
    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid_num)


def ident(value):
    return string(value) and value.isidentifier() and not keyword.iskeyword(value)


def validated(change):
    fields(change, ("old", "new", "before", "after"), ("rename", "required"))
    for name in ("old", "new"):
        s = change[name]
        check(string(s) and "." in s and all(map(ident, s.split("."))), "Use a fully qualified Python name")
    for key in ("before", "after", "required"):
        values = change.get(key, [])
        check(isinstance(values, list) and all(map(ident, values)) and
              len(set(values)) == len(values), f"{key} must list unique parameter names")
    rename = change.get("rename", {})
    check(isinstance(rename, dict) and all(k in change["before"] and v in change["after"]
          and k not in change["after"] for k,v in rename.items()), "Invalid rename map")
    check(set(change.get("required", [])) <= set(change["after"]), "Required name missing from after")
    return change


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return dotted(node.value) + "." + node.attr
    return ""


def snippets(doc):
    lines = doc["text"].splitlines(keepends=True)
    if doc["file"].lower().endswith(".py"):
        yield 1, "".join(lines), None
        return
    start = mark = language = None
    for n, line in enumerate(lines, 1):
        if start is None:
            m = re.match(r"^ {0,3}(" + chr(96) + r"{3,}|~{3,})\s*(.*)$", line.rstrip())
            if m:
                mark, language = m[1], m[2].lower().split()
                start = n
        elif re.fullmatch(r" {0,3}" + re.escape(mark[0]) + "{" + str(len(mark)) + r",}\s*", line):
            if language and language[0] in ("python", "py", "python3"):
                yield start + 1, "".join(lines[start:n-1]), None
            start = None
    if start is not None:
        yield start, "", "Unclosed Markdown fence"


def inspect(text, first, changes):
    report = {"start": first, "calls_checked": 0, "edits": [], "review": []}
    try:
        tree = ast.parse(text)
    except SyntaxError as ex:
        report["review"].append(f"Line {first + (ex.lineno or 1) - 1} — {ex.msg}")
        return report
    nodes = list(ast.walk(tree))
    bound = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    bound.update(n.arg for n in nodes if isinstance(n, ast.arg))
    bound.update(n.name for n in nodes if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))
    imports = {}
    rows = text.encode("utf-8").splitlines(keepends=True)

    def note(n, msg):
        report["review"].append(f"Line {first+n.lineno-1} — {msg}")

    def edit(n, old, new):
        row = rows[n.lineno - 1]
        start = n.col_offset
        if row[start:start+len(old.encode())] != old.encode():
            note(n, "Nonstandard spelling or layout. Inspect manually.")
            return
        report["edits"].append({"line": first+n.lineno-1, "utf8_column": start+1,
                                "original": old, "suggested": new})

    for n in tree.body:
        if isinstance(n, (ast.ImportFrom, ast.Import)):
            if isinstance(n, ast.ImportFrom) and n.level:
                note(n, "Resolve the relative import within the project")
                continue
            for symbol in n.names:
                if symbol.name == "*":
                    note(n, "Wildcard import requires inspection")
                    continue
                if isinstance(n, ast.ImportFrom):
                    path = n.module + "." + symbol.name
                    alias = symbol.asname or symbol.name
                else:
                    path = symbol.name if symbol.asname else symbol.name.split(".")[0]
                    alias = symbol.asname or path
                if alias in imports:
                    bound.add(alias)
                imports[alias] = (path, n)
    for alias, (path, n) in imports.items():
        if alias in bound:
            note(n, f"Reused name {alias}, check bindings manually")
            continue
        if path in changes and changes[path]["new"] != path and isinstance(n, ast.ImportFrom):
            module, name = changes[path]["new"].rsplit(".", 1)
            if len(n.names) != 1 or n.end_lineno != n.lineno:
                note(n, f"Split the import manually and use {module}.{name}")
            else:
                replacement = f"from {module} import {name}" + (f" as {alias}" if alias != name else "")
                edit(n, ast.get_source_segment(text, n), replacement)
    for n in nodes:
        if isinstance(n, (ast.ImportFrom, ast.Import)) and n not in tree.body:
            note(n, "Nested import requires scope review")
        if not isinstance(n, ast.Call):
            continue
        call = dotted(n.func)
        alias, _, suffix = call.partition(".")
        if not alias or alias in bound:
            continue
        if alias in imports:
            root, stmt = imports[alias]
            path = root + ("." + suffix if suffix else "")
            if stmt.lineno > n.lineno:
                note(n, "Call precedes its import")
                continue
        else:
            path = call
        if path not in changes:
            continue
        rule = changes[path]
        report["calls_checked"] += 1
        if path != rule["new"] and (alias not in imports or suffix):
            note(n, "Check the module binding and update the call to " + rule["new"])
        if n.args or any(k.arg is None for k in n.keywords):
            note(n, "Positional or unpacked arguments require signature review")
            continue
        rename = rule.get("rename", {})
        names = [rename.get(k.arg, k.arg) for k in n.keywords]
        if len(names) != len(set(names)):
            note(n, "A rename would duplicate an argument. Reconcile both values")
            continue
        for k, name in zip(n.keywords, names):
            if k.arg != name:
                edit(k, k.arg, name)
            elif name not in rule["after"]:
                note(k, f"Unmapped keyword {name}. Check the new signature")
        for key in sorted(set(rule.get("required", [])) - set(names)):
            note(n, f"Missing required argument {key}. Ask for its intended value")
    if report["edits"]:
        for action in sorted(report["edits"], key=lambda a:(a["line"],a["utf8_column"]), reverse=True):
            pos, col = action["line"] - first, action["utf8_column"] - 1
            rows[pos] = rows[pos][:col] + action["suggested"].encode() + rows[pos][col+len(action["original"].encode()):]
        try:
            draft = b"".join(rows).decode("utf-8")
            ast.parse(draft)
            report["draft"] = draft
        except SyntaxError:
            report["edits"] = []
            report["review"].append("Proposed edit fails syntax parsing. Check manually")
    return report


def analyse(data):
    fields(data, ("changes", "documents"))
    for key in data:
        check(isinstance(data[key], list) and 0 < len(data[key]) <= 250, "Expected 1 to 250 entries per list")
    changes = {c["old"]: c for c in map(validated, data["changes"])}
    check(len(changes) == len(data["changes"]), "Duplicate SDK name")
    results = []
    for doc in data["documents"]:
        fields(doc, ("file","text"))
        check(string(doc["file"]) and doc["file"].lower().endswith((".py",".md",".mdx")) and
              string(doc["text"]) and len(doc["text"]) <= 200000, "Expected .py, .md or .mdx with 1 to 200000 characters")
        found = False
        for line, source, warning in snippets(doc):
            found = True
            if warning:
                result = {"start":line, "edits":[], "review":[warning], "calls_checked":0}
            else:
                result = inspect(source, line, changes)
            results.append(dict(file=doc["file"], **result))
        if not found:
            results.append(dict(file=doc["file"], start=1, edits=[], calls_checked=0, review=["No tagged Python fences"]))
    return {"snippets":results, "edits":sum(len(x["edits"]) for x in results),
            "review_count":sum(len(x["review"]) for x in results),
            "calls_checked":sum(x["calls_checked"] for x in results)}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="Local UTF-8 input")
    args = parser.parse_args()
    try:
        result = analyse(read_input(args.file))
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, RecursionError, SyntaxError, OverflowError) as error:
        parser.error(str(error) or "Invalid input")
