"""Screen a copy of a Moodle GIFT bank. Emit a teacher review in JSON."""
import argparse
import json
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
    if Path(path).suffix.lower() in (".gift", ".txt"):
        return {"gift": text}
    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid_num)


def tokens(text, chars):
    """Backslashes protect the next character. Keep original offsets and spelling."""
    escaped = False
    for i, ch in enumerate(text):
        if escaped:
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch in chars:
            yield i, ch
    if escaped:
        raise ValueError("Trailing escape requires a teacher check")


def hold(item, reason):
    item.update(status="teacher_review", reason=reason, proposed=None)
    return item


def choices(body, item):
    """Extract simple explicit keys. Ambiguous answer types are never rewritten."""
    token = body.strip()
    if token in ("T", "F", "TRUE", "FALSE"):
        item["original_keys"] = [token]
        return "true_false"
    if not token or token.startswith("#") or "->" in token or "####" in token:
        raise ValueError("Empty, numeric, matching or general feedback block. Check the question type")
    parts = list(tokens(body, "=~"))
    if not parts or body[:parts[0][0]].strip():
        raise ValueError("Use explicit answer markers or review this answer type")
    answers = []
    for i, (start, marker) in enumerate(parts):
        end = parts[i+1][0] if i+1 < len(parts) else len(body)
        value = body[start+1:end].strip()
        hashes = list(tokens(value, "#"))
        answer = value[:hashes[0][0]].strip() if hashes else value
        if marker == "=" and answer:
            item["original_keys"].append(answer)
        if not answer or answer.startswith("%") or len(hashes) > 1:
            raise ValueError("Empty, weighted or complex feedback option requires teacher review")
        if "\n" in value or "\r" in value:
            raise ValueError("Check line breaks inside an option for a missing marker or merged question")
        if hashes and not value[hashes[0][0]+1:].strip():
            raise ValueError("Empty feedback after the hash sign")
        answers.append(answer.casefold())
    if len(item["original_keys"]) != 1:
        raise ValueError("Expected one explicit key. Check disputed answers or multiple accepted responses")
    if len(answers) != len(set(answers)):
        raise ValueError("Repeated choice text. Check which option earns credit")
    return "single_choice" if len(parts) > 1 else "short_answer"


def inspect(start, block):
    item = dict(line=start, original=block, original_keys=[])
    lines = block.split("\n")
    leading = 0
    while leading < len(lines) and lines[leading].lstrip().startswith("//"):
        leading += 1
    if leading == len(lines):
        return dict(item, status="comment", proposed=block)
    question = "\n".join(lines[leading:]).strip()
    if question.startswith("$CATEGORY:"):
        return hold(item, "Category directive. Keep its placement and verify the destination category")
    if any(line.lstrip().startswith("//") for line in lines[leading:]):
        return hold(item, "Inline comment line. Check question boundaries")
    if question.startswith("::"):
        stop = question.find("::", 2)
        if stop == -1 or not question[2:stop].strip():
            return hold(item, "Incomplete or empty title")
        item["title"] = question[2:stop].strip()
        if any(ch in item["title"] for ch in "{}\n"):
            return hold(item, "Complex title. Check delimiters")
        question = question[stop+2:].lstrip()
    if "::" in question or question.startswith("[") or "$CATEGORY:" in question:
        return hold(item, "Possible merged items, category or formatted content. Check boundaries and escaping")
    marks = list(tokens(question, "{}"))
    if [ch for _,ch in marks] not in (["{"], ["{","}"]):
        return hold(item, "Missing opening brace, unmatched braces or multiple blocks. Verify each item boundary")
    opening = marks[0][0]
    stem = question[:opening].strip()
    if not stem or list(tokens(stem, "=~#")):
        return hold(item, "Missing question or unescaped control character in its text")
    missing = len(marks) == 1
    if not missing and question[marks[-1][0]+1:].strip():
        return hold(item, "Text follows the answer block. Review embedded answers or extra content")
    body = question[opening+1:] if missing else question[opening+1:marks[-1][0]]
    try:
        item["kind"] = choices(body, item)
    except ValueError as exc:
        return hold(item, str(exc))
    if missing:
        if item["kind"] == "short_answer":
            return hold(item, "Incomplete short answer. Confirm no accepted answers are missing")
        proposed = block.rstrip() + "}" + block[len(block.rstrip()):]
        return dict(item, status="repair_candidate", proposed=proposed,
                    reason="One closing brace proposed. Confirm the last choice and all marks before using it")
    return dict(item, status="checked", proposed=block)


def analyse(data):
    fields(data, ("gift",))
    check(string(data["gift"]), "Supply a nonempty GIFT string")
    text = data["gift"].replace("\r\n", "\n").replace("\r", "\n")
    check("\0" not in text and len(text) <= 500000, "Expected at most 500000 characters without null bytes")
    output, block = [], []
    for number, line in enumerate(text.split("\n") + [""], 1):
        if line.strip():
            block.append(line)
        elif block:
            start = number-len(block)
            raw = "\n".join(block)
            check(len(output) < 5000 and len(raw) <= 20000, "Limit is 5000 blocks and 20000 characters per block")
            try:
                output.append(inspect(start, raw))
            except ValueError as exc:
                output.append(hold(dict(line=start, original=raw, original_keys=[]), str(exc)))
            block = []
    counts = {s:sum(i["status"] == s for i in output)
              for s in ("checked","repair_candidate","teacher_review","comment")}
    check(len(output) > counts["comment"], "No question content found")
    draft = None
    if not counts["teacher_review"]:
        draft = "\n\n".join(i["proposed"] for i in output) + "\n"
    return {"summary":counts, "items":output, "preview_gift":draft,
            "required_check":"A teacher must verify all keys and marks in a test course. No Moodle import has been performed."}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="Local UTF-8 input")
    args = parser.parse_args()
    try:
        result = analyse(read_input(args.file))
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, RecursionError, SyntaxError, OverflowError) as error:
        parser.error(str(error) or "Invalid input")
