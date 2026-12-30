"""Reproducible developer check. Run from a shell with Python and ListCheck's dependencies."""
import argparse
import csv
import json
import random
import string
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from openpyxl import load_workbook
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'scripts'))
import listcheck as lc


def rows_for(size):
    rng = random.Random(26991 + size)
    def word():
        return ''.join(rng.choices(string.ascii_lowercase, k=9)).capitalize()
    def person(i):
        org = ['Arts', 'Science', 'Language Centre', 'Sports Club'][i % 4]
        return [word()+' '+word(), f'{i:05d}', f'student{i}@example.org', org]
    # Groups are constructed from independent ground truth, before processing.
    if size == 200:
        matched, absent, pairs, incomplete, repeats, walk, issues = 165, 25, 7, 3, 0, 8, 0
    else:
        matched, absent, pairs, incomplete, repeats, walk, issues = 900, 60, 20, 0, 20, 40, 18
    reg = [person(i) for i in range(1, size+1)]
    att = [x.copy() for x in reg[:matched]]
    for k, a in enumerate(att):
        if k % 5 == 0:
            a[0] = '  '+a[0].upper().replace(' ', '   ')+' '
        if k % 7 == 0:
            a[1] = ''  # unique email only
    if size == 1000:
        for a in att[:12]:
            a[0] = ''  # email and ID evidence despite missing names
        for i in range(15, 21):
            att[i][2] = 'invalid@format'  # ID and name evidence only
    for i in range(matched + absent, matched + absent + pairs):
        name, _, _, org = reg[i]
        att.append([name[:-1]+('x' if name[-1]!='x' else 'y'), '', '', org])
    for i in range(matched + absent + pairs, size - repeats):
        reg[i][1:3] = ['', '']
    for i in range(size - repeats, size):
        att.extend([reg[i].copy(), reg[i].copy()])
    att.extend(person(i) for i in range(5001, 5001 + walk))
    rng.shuffle(reg)
    rng.shuffle(att)
    expected = dict(reg=size, att=180 if size == 200 else 1000, matched=matched,
                    missing=absent, walkins=walk, pending_r=pairs+incomplete+repeats,
                    pending_a=pairs+2*repeats, dup_r=0, dup_a=0, cases=pairs+incomplete+repeats,
                    issues=issues, people=matched+walk, rate=matched/size)
    return reg, att, repeats, expected


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def replay(size, directory):
    reg, att, repeats, expected = rows_for(size)
    dest = directory / 'out.xlsx'
    r, a = directory / 'registrations.csv', directory / 'scans.csv'
    for path, header, records in (
        (r, ['Nama Penuh', 'No. Matrik', 'Alamat E-mel', 'Organisasi'], reg),
        (a, ['Full Name', 'Student ID', 'Email', 'Organisation'], att)
    ):
        with path.open('w', encoding='utf-8-sig', newline='') as f:
            csv.writer(f).writerows([header, *records])
    original = [p.read_bytes() for p in (r, a)]
    cfg = dict(event=f'Synthetic workshop {size}', required=['name'], threshold=80, id_pattern='digits:5')
    t0 = perf_counter()
    data, saved = lc.prepare(r, a, cfg)
    t1 = perf_counter()
    lc.reconcile(data, saved)
    t2 = perf_counter()
    s = data['stats']
    for k, v in expected.items():
        check(s[k] == v, f'{size}: {k}: expected {v}, got {s[k]}')
    lc.write_report(data, dest)
    t3 = perf_counter()
    check([p.read_bytes() for p in (r, a)] == original, 'Input changed')
    wb = load_workbook(dest, read_only=True, data_only=True)
    try:
        sheets = {w.title: [w.max_row, w.max_column] for w in wb}
        check(len(wb.sheetnames) == 8 and wb.active.title == 'Dashboard', 'Unexpected worksheets')
        dash = wb['Dashboard']
        for cell, key in {'A5':'rate', 'C5':'matched', 'E5':'people', 'G5':'cases', 'B10':'reg',
                          'B11':'att', 'D10':'missing', 'E11':'walkins', 'F10':'pending_r',
                          'F11':'pending_a', 'G10':'dup_r', 'G11':'dup_a'}.items():
            check(dash[cell].value == expected[key], f'Unexpected dashboard {cell}')
        for sheet, count in [('Registration', len(reg)), ('Attendance', len(att)),
                             ('Comparison', len(reg)+len(att)-expected['matched']),
                             ('Data Issues', expected['issues']), ('Duplicates', 2*repeats),
                             ('Manual Review', expected['cases'])]:
            check(wb[sheet].max_row == count + 4, f'Unexpected {sheet} length')
        for sheet, records, status, count, pending in (
            ('Registration', reg, 'Missing', 'missing', 'pending_r'),
            ('Attendance', att, 'Unregistered', 'walkins', 'pending_a')
        ):
            rows = list(wb[sheet].iter_rows(min_row=5, values_only=True))
            check(Counter(row[1] for row in rows) == Counter(
                {'Matched':expected['matched'],status:expected[count],'Review':expected[pending]}),
                f'{sheet} status distribution')
            for i, (record, row) in enumerate(zip(records, rows), 2):
                check(row[3] == i and [v or '' for v in row[4:]] == record, f'{sheet} row {i}')
    finally:
        wb.close()
    t4 = perf_counter()
    return {'expected_counts_verified':True, 'source_bytes_unchanged':True, 'counts':s,
            'seed':26991+size, 'repeated_scan_pairs':repeats,
            'seconds':{k:round(v,4) for k,v in [('prepare',t1-t0),('reconcile',t2-t1),
                      ('write',t3-t2),('total_to_save',t3-t0),('readback_checks',t4-t3)]},
            'xlsx_bytes':dest.stat().st_size, 'sheet_rows_columns':sheets}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size', type=int, choices=[200,1000], help='Default runs both.')
    args = parser.parse_args()
    result = []
    for n in ([args.size] if args.size else [200,1000]):
        with TemporaryDirectory() as temp:
            result.append(replay(n, Path(temp)))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
