"""Create a local HTML view of a completed ListCheck Full Mode snapshot."""
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook

TOKEN = '__LISTCHECK_JSON__'
DEFAULT_TEMPLATE = Path(__file__).resolve().parent.parent / 'templates' / 'dashboard.html.txt'
SHEETS = {'Dashboard', 'Registration', 'Attendance', 'Comparison', 'Duplicates',
          'Data Issues', 'Manual Review', 'Settings'}
CHOICES = {'Pair': ('Pending', 'Same person', 'Different people'),
           'Duplicate': ('Pending', 'Confirm duplicate', 'Keep both'),
           'Incomplete': ('Pending',)}


def check(condition, message='Invalid snapshot. Rerun Full Mode with the original lists.'):
    if not condition:
        raise ValueError(message)


def read_sheet(sheet):
    """Read the sheet once, including cells outside an incorrect declared dimension."""
    sheet.reset_dimensions()
    rows = []
    for i, cells in enumerate(sheet.iter_rows(), 1):
        check(i <= 26004 and len(cells) <= 104, 'Worksheet exceeds Full Mode limits.')
        check(not any(c.data_type in ('e', 'f') for c in cells),
              f'Formula or error on {sheet.title}, row {i}. Use a fresh Full Mode report.')
        rows.append(tuple('' if c.value is None else c.value for c in cells))
    return rows


def records(table, heading):
    check(len(table) >= 4 and table[3][:len(heading)] == heading,
          'Unexpected column layout. Use an unchanged Full Mode report.')
    for row in table[4:]:
        if any(v != '' for v in row):
            yield row + ('',) * max(0, len(heading) - len(row))


def _load(path):
    path = Path(path)
    check(path.suffix.lower() == '.xlsx', 'Select a ListCheck Full Mode XLSX report.')
    check(path.stat().st_size <= 32 * 1024**2, 'Report exceeds 32 MiB.')
    with ZipFile(path) as z:
        check(sum(f.file_size for f in z.infolist()) <= 128 * 1024**2,
              'Expanded report exceeds 128 MiB.')
    wb = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        check(set(wb.sheetnames) == SHEETS and len(wb.sheetnames) == len(SHEETS),
              'Expected the eight ListCheck Full Mode sheets.')
        sheets = {ws.title: read_sheet(ws) for ws in wb}
    finally:
        wb.close()
    settings = sheets['Settings']
    check(len(settings) >= 18 and len(settings[4]) >= 2 and settings[4][0] == 'Event')
    event = settings[4][1]
    check(isinstance(event, str))
    dashboard = sheets['Dashboard']
    check(len(dashboard) >= 11 and len(dashboard[4]) >= 7 and
          all(len(row) >= 8 for row in dashboard[9:11]))
    source, refs, totals = {}, {}, {}
    for side, title in [('R', 'Registration'), ('A', 'Attendance')]:
        table = sheets[title]
        count = totals[side] = Counter()
        for row in records(table, ('Ref', 'Status', 'Source sheet', 'Row')):
            ref, status, sheet, index = row[:4]
            check(type(index) is int and index > 0 and ref == side + str(index) and ref not in refs)
            refs[ref] = status
            source[ref] = (sheet, index, *row[4:])
            count[status] += 1
        source[side] = table[3]
        check(sum(count.values()) <= 1000)
    check(refs)

    seen, confirmed, pending, rows = {}, set(), set(), []
    for row in records(sheets['Comparison'], (
            'Status', 'Method', 'Reg ref', 'Registered name', 'Reg ID', 'Scan ref',
            'Check-in name', 'Scan ID', 'Organisation', 'Scan organisation', 'Evidence', 'Case ID')):
        status, method, r, name, ident, a, other, scan_id, org, scan_org, reason, case = row[:12]
        check(case and (r or a) and status in ('Matched', 'Missing', 'Unregistered', 'Duplicate', 'Review'))
        check((status == 'Matched') == bool(r and a))
        check((status != 'Missing' or r) and (status != 'Unregistered' or a))
        for side, ref in [('R', r), ('A', a)]:
            if ref:
                check(isinstance(ref, str) and ref.startswith(side) and ref not in seen
                      and refs.get(ref) == status, 'Comparison disagrees with the source rows.')
                seen[ref] = case
        if status == 'Review':
            pending.add(case)
        if status == 'Matched':
            confirmed.add((r, a))
        rows.append(dict(r=r, a=a, name=name or other, other=other, id=ident or scan_id,
                         org=org or scan_org, status=status, method=method, reason=reason, case=case))
    check(seen.keys() == refs.keys(), 'Comparison is missing source rows.')

    review, unresolved = [], set()
    open_evidence, held_cases, reviewed_pairs, duplicate_refs = set(), set(), set(), set()
    recheck = 'Review decisions disagree with the comparison. Rerun Full Mode to apply decisions.'
    for row in records(sheets['Manual Review'], (
            'Case ID', 'Kind', 'Decision', 'Note', 'Left ref', 'Left name', 'Left ID',
            'Right ref', 'Right name', 'Right ID', 'Similarity / 100', 'Evidence')):
        case, kind, decision, _, left, lname, lid, right, rname, rid, score, reason = row[:12]
        check(case and left in refs and decision in CHOICES.get(kind, ()))
        check((not right) if kind == 'Incomplete' else (right in refs and right != left))
        check(seen[left] == case and (not right or seen[right] == case), recheck)
        check(score == '' or (type(score) in (int, float) and 0 <= score <= 100))
        if decision == 'Pending':
            unresolved.add(case)
            open_evidence.update((ref, reason) for ref in (left, right) if ref)
            if kind == 'Duplicate':
                held_cases.add(case)
        elif decision == 'Same person':
            check((left, right) in confirmed, 'Apply decisions in Full Mode before export.')
            reviewed_pairs.add((left, right))
        elif decision == 'Different people':
            check((left, right) not in confirmed, recheck)
        elif decision == 'Confirm duplicate':
            check('Duplicate' in (refs[left], refs[right]), 'Apply decisions in Full Mode before export.')
            duplicate_refs.update((left, right))
        review.append(dict(case=case, kind=kind, decision=decision, left=left, right=right,
                           leftName=lname, rightName=rname, leftId=lid, rightId=rid,
                           score=None if score == '' else score, reason=reason))
    check(unresolved == pending, 'Review cases disagree with totals. Rerun Full Mode to apply decisions.')
    # One case may have several pairs. A changed decision can leave the number of open
    # cases unchanged while the individual row's status still reflects the earlier run.
    for item in rows:
        ref = item['r'] or item['a']
        if item['status'] == 'Review':
            indirect = item['reason'] == 'Review connected duplicates first.'
            check(item['case'] in held_cases if indirect else (ref, item['reason']) in open_evidence, recheck)
        elif item['status'] == 'Duplicate':
            check(ref in duplicate_refs, recheck)
        elif item['method'] == 'Reviewer':
            check((item['r'], item['a']) in reviewed_pairs, recheck)
    warnings = []
    for row in records(sheets['Data Issues'], (
            'Ref', 'Severity', 'Field', 'Original value', 'Suggested action', 'Name')):
        check(row[0] in refs)
        warnings.append(dict(ref=row[0], field=row[2], name=row[5], level=row[1], action=row[4]))

    r, a = totals['R'], totals['A']
    nr, na = sum(r.values()), sum(a.values())
    denominator, matched = nr - r['Duplicate'], len(confirmed)
    people = matched + a['Unregistered']
    rate = matched / denominator if denominator else None
    expected = [
        (dashboard[4], {2: matched, 4: people, 6: len(pending)}),
        (dashboard[9], {1: nr, 2: matched, 3: r['Missing'], 5: r['Review'], 6: r['Duplicate'], 7: denominator}),
        (dashboard[10], {1: na, 2: matched, 4: a['Unregistered'], 5: a['Review'],
                        6: a['Duplicate'], 7: na - a['Duplicate']})]
    for row, counters in expected:
        check(all(type(row[i]) in (int, float) and row[i] == n for i, n in counters.items()),
              'Dashboard totals disagree with the source rows.')
    raw_rate = dashboard[4][0]
    check(raw_rate in ('', '—', '–', '-') if rate is None else
          (type(raw_rate) in (int, float) and math.isclose(raw_rate, rate, abs_tol=1e-12)),
          'Dashboard rate disagrees with the confirmed matches.')
    # v1.1.0 lists the issue count in C19. The refreshed v1.1.1 layout uses C17.
    issue_labels = [str(row[2]) for row in dashboard[16:19] if len(row) >= 3]
    recorded = re.findall(r'^(?:Data Issues\s+\()?([0-9,]+)(?:\)| issues?\b)',
                          '\n'.join(issue_labels), flags=re.MULTILINE)
    check(len(recorded) == 1 and int(recorded[0].replace(',', '')) == len(warnings),
          'Issue count does not reconcile.')
    data = dict(event=event, reg=nr, att=na, matched=matched, missing=r['Missing'],
                walkins=a['Unregistered'], pending_r=r['Review'], pending_a=a['Review'],
                dup_r=r['Duplicate'], dup_a=a['Duplicate'], cases=len(pending),
                issues=len(warnings), rate=rate, people=people, rows=rows, review=review, warnings=warnings)
    # Export only the named fields. Keep raw evidence exclusively for checking that the two runs agree.
    def display(value):
        text = str(value)
        return re.sub(r'(?<!\S)\S*@\S+', '[redacted]', text) if '@' in text else text

    for group in (rows, review, warnings):
        for entry in group:
            for key, value in entry.items():
                if key != 'score':
                    entry[key] = display(value)
    data['event'] = display(event)
    return data, (event, source)


def snapshot(path):
    """Return display fields and checked attendance totals for one Full Mode run."""
    return _load(path)[0]


def render(current, out, before=None, template=None):
    out = Path(out)
    check(out.suffix.lower() == '.html', 'Choose a new .html file.')
    template = Path(template) if template else DEFAULT_TEMPLATE
    text = template.read_text(encoding='utf-8-sig')
    check(text.count(TOKEN) == 1, 'Expected one ListCheck data placeholder in the supplied template.')
    latest, identity = _load(current)
    initial = None
    if before is not None:
        initial, old_identity = _load(before)
        check(identity == old_identity, 'Select runs of the same event with identical source rows.')
    payload = json.dumps(dict(current=latest, before=initial), ensure_ascii=True,
                         allow_nan=False, separators=(',', ':'))
    payload = payload.translate(str.maketrans({'<': r'\u003c', '>': r'\u003e', '&': r'\u0026'}))
    with out.open('x', encoding='utf-8') as stream:
        stream.write(text.replace(TOKEN, payload))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('current', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--before', type=Path)
    p.add_argument('--template', type=Path, help='Use the trusted template supplied with this skill.')
    args = p.parse_args()
    try:
        print(render(args.current, args.out, args.before, args.template))
    except (OSError, ValueError, BadZipFile, KeyError, TypeError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
