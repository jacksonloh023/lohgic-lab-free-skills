"""ListCheck AI 1.1.1 — registration and attendance for a single event."""
import argparse
import hashlib
import json
import sys
from collections import defaultdict
from itertools import combinations
from zipfile import BadZipFile, ZipFile

from importlib import import_module

VERSION = '1.1.1'
MAX_ROWS = 1000
MAX_LINKS = 12000
FIELDS = ('name', 'id', 'email', 'org')
DEFAULTS = dict(event='Single event', required=['name'], id_pattern='any', threshold=80)
OPTIONS = {'Pair': ('Pending', 'Same person', 'Different people'),
           'Duplicate': ('Pending', 'Confirm duplicate', 'Keep both'),
           'Incomplete': ('Pending',)}


import csv
import re
import unicodedata
from pathlib import Path
from contextlib import contextmanager


# Keep the router usable even with Python alone or broken binary dependencies.
_REQUIRES = {'defusedxml': ('0.7.1', 1), 'openpyxl': ('3.1.5', 4),
             'pandas': ('2.2', 4), 'rapidfuzz': ('3.9', 4)}


def _runtime():
    modules, versions, issues = {}, {}, []
    if sys.version_info < (3, 10):
        issues.append('Use Python 3.10 or newer.')
    for name, (minimum, upper) in _REQUIRES.items():
        versions[name] = None
        try:
            modules[name] = module = import_module(name)
            version = versions[name] = str(getattr(module, '__version__', 'unknown'))
        except Exception as exc:
            issues.append(f'{name} failed to import ({type(exc).__name__}). '
                          f'Provide {name}>={minimum},<{upper} in the approved environment.')
            continue
        release = re.fullmatch(r'(\d+)\.(\d+)(?:\.(\d+))?(?:\.post\d+)?(?:\+[-.\w]+)?', version)
        low = tuple(map(int, minimum.split('.')))
        if (not release or int(release[1]) >= upper
                or tuple(map(int, release.groups('0'))) < low):
            issues.append(f'Use a stable {name}>={minimum},<{upper} from requirements.txt.')
    return modules, versions, issues


_LIB, _VERSIONS, _ISSUES = _runtime()
pd = _LIB.get('pandas')
fuzz = getattr(_LIB.get('rapidfuzz'), 'fuzz', None)
process = getattr(_LIB.get('rapidfuzz'), 'process', None)
load_workbook = getattr(_LIB.get('openpyxl'), 'load_workbook', None)


def _smoke():
    # Exercise the actual operations without opening or writing any user file.
    xml = import_module('defusedxml.ElementTree').fromstring('<item>001</item>')
    wb = _LIB['openpyxl'].Workbook()
    try:
        wb.active['A1'] = xml.text
        keys = pd.DataFrame({'ID': [wb.active['A1'].value, '001']}).groupby('ID').indices
        names = list(process.extract_iter('Name', ['Name'], scorer=fuzz.ratio, score_cutoff=80))
        if not callable(load_workbook) or len(keys['001']) != 2 or names != [('Name', 100, 0)]:
            raise RuntimeError('Unexpected test data result')
    finally:
        wb.close()


def select_mode(full_ready, *, mode='auto', files=True, pasted=False, rows=None,
                excel_available=False, review_needed=False):
    """Pure capability decision. Pasted means only anonymised text is available."""
    def result(status, action, selected=None):
        return dict(status=status, mode=selected, action=action)

    if mode not in ('auto', 'full', 'excel', 'chat'):
        raise ValueError('Choose auto, full, excel or chat.')
    if rows is not None and (type(rows) is not int or rows < 0):
        raise ValueError('Use the nonnegative size of the larger list.')
    if rows is not None and rows > MAX_ROWS:
        return result('blocked', 'Stop. This release supports up to 1,000 rows per list. '
                      'Do not split a single event. Use a larger reconciliation workflow.')
    if review_needed:
        if mode not in ('auto', 'full'):
            return result('blocked', 'An existing Full review must be continued in Full Mode.')
        mode = 'full'
    can_full = full_ready and files and not pasted
    if mode == 'full' or (mode == 'auto' and can_full):
        if not can_full:
            return result('blocked', 'Full Mode requires a working Python setup, access to both '
                          'original lists and a new output file. Preserve any prior review workbook.')
        return result('ready', 'Inspect both source mappings in Full Mode before the report.'
                      if not review_needed else 'Use both original lists and the reviewed workbook '
                      'with --review in Full Mode.', 'full')
    if mode == 'excel' or (mode == 'auto' and excel_available
                           and (not pasted or (rows is not None and rows > 50))):
        if not excel_available:
            return result('blocked', 'Confirm access to a supported Excel environment first.')
        return result('ready', 'Follow the Excel Mode instructions in the approved Excel environment.', 'excel')
    if rows is None:
        return result('needs_input', 'Ask for the row count of each list before requesting pasted data.')
    if rows > 50:
        return result('blocked', 'Chat Mode is limited to 50 rows per list. Use Full Mode with '
                      'the source files or confirm supported Excel. Keep the event together.')
    if not pasted:
        return result('needs_input', 'Request both anonymised lists as pasted text, up to 50 rows each.')
    return result('ready', 'Use Chat Mode with the anonymised text only.', 'chat')


def probe(**options):
    issues = list(_ISSUES)
    smoke = 'skipped'
    if not issues:
        try:
            _smoke()
            smoke = 'passed'
        except Exception as exc:
            smoke = 'failed'
            issues.append(f'Local smoke test failed ({type(exc).__name__}). '
                          'Repair the approved environment using requirements.txt.')
    return dict(version=VERSION, python='.'.join(map(str, sys.version_info[:3])),
                dependencies=dict(_VERSIONS), issues=issues, smoke_test=smoke,
                full_ready=not issues, **select_mode(not issues, **options))


_LC_FIELDS = {
    'name': ('Name', 'Full name', 'Participant name', 'Attendee name', 'Student name',
             'Participant full name', 'Nama', 'Nama penuh', 'Nama peserta', 'Nama pelajar'),
    'id': ('ID', 'Participant ID', 'Student ID', 'Student number', 'Student no',
           'Registration ID', 'Employee ID', 'Matric no', 'Matric number', 'ID peserta',
           'ID pelajar', 'No. Matrik', 'No. Matriks', 'Nombor matrik', 'No. pelajar'),
    'email': ('Email', 'Email address', 'Participant email', 'Student email',
              'Alamat e-mel', 'E-mel', 'Alamat email', 'Emel peserta'),
    'org': ('Org', 'Organisation', 'Organization', 'Institution', 'Company',
            'University', 'Organisasi', 'Institusi', 'Syarikat', 'Universiti'),
}


def valid_email(value):
    """Conservative syntax screen for ordinary, unquoted addresses."""
    s = (value or '').strip()
    local, _, domain = s.partition('@')
    if not 0 < len(local) <= 64 or len(s) > 254 or '.' not in domain:
        return False
    if local.startswith('.') or local.endswith('.') or '..' in local:
        return False
    if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_\x60{|}~-]+", local):
        return False
    return all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', part)
               for part in domain.split('.'))


def valid_id(value, pattern=''):
    """Limit user-selected rules to a small, predictable vocabulary."""
    s = str(value if value is not None else '').strip()
    if pattern in ('', 'any'):
        return bool(s)
    rule = re.fullmatch(r'(digits|alnum)(?::([1-9][0-9]{0,2}))?', str(pattern))
    if not rule or int(rule[2] or 1) > 128:
        raise ValueError("ID rule must be any, digits, alnum, digits:N or alnum:N (1–128).")
    return (s.isascii() and (s.isdigit() if rule[1] == 'digits' else s.isalnum())
            and (not rule[2] or len(s) == int(rule[2])))


def _lc_column(s):
    return ''.join(c for c in unicodedata.normalize('NFKC', s).casefold() if c.isalnum())


def _lc_mapping(headers, overrides, required, side):
    normalized = [_lc_column(h) for h in headers]
    if not headers or '' in normalized or len(set(headers)) != len(headers):
        raise ValueError(f'{side}: give each column a unique, nonempty heading. Check header_row.')
    if not isinstance(overrides, dict) or (set(overrides) | set(required)) - _LC_FIELDS.keys():
        raise ValueError(f'{side}: use name, id, email and org for mapped or required fields.')
    out = {}
    for field, aliases in _LC_FIELDS.items():
        if field in overrides:
            choice = overrides[field]
            if choice != '' and choice not in headers:
                raise ValueError(f'{side}: mapped {field} heading is absent. Choose from {headers}.')
        else:
            names = {_lc_column(a) for a in aliases}
            choices = [h for h in headers if _lc_column(h) in names]
            if len(choices) > 1:
                raise ValueError(f'{side}: choose a mapping for {field} from {choices}.')
            choice = choices[0] if choices else ''
        if choice and choice in out.values():
            raise ValueError(f'{side}: assign each column to only one field.')
        if not choice and field in required:
            raise ValueError(f'{side}: map required {field} or change required fields. Found {headers}.')
        out[field] = choice
    if not any(out[f] for f in ('name', 'id', 'email')):
        raise ValueError(f'{side}: map at least one name, ID or email column. Found {headers}.')
    return out


def _lc_xlsx_rows(sheet, start):
    # Some exporters understate the used range. Read real cells in source order.
    sheet.reset_dimensions()
    for n, cells in enumerate(sheet.iter_rows(min_row=start), start):
        values, numeric = [], set()
        for i, cell in enumerate(cells):
            if cell.data_type in ('f', 'e'):
                raise ValueError(f'{sheet.title} {cell.coordinate}: resolve errors and export '
                                 'a values-only copy before checking.')
            v = cell.value
            if isinstance(v, (float, int)):
                numeric.add(i)
            values.append('' if v is None else str(v))
        yield n, values, numeric


@contextmanager
def _lc_rows(path, selected, start):
    ext = path.suffix.lower()
    if ext == '.csv':
        if selected and selected != 'CSV':
            raise ValueError('CSV input has no worksheet selection. Clear the sheet setting.')
        with path.open('r', encoding='utf-8-sig', newline='') as stream:
            for _ in range(start - 1):
                stream.readline()
            pos = stream.tell()
            head = stream.readline()
            stream.seek(pos)
            sep = max(',;\t', key=lambda d: len(next(csv.reader([head], delimiter=d), [])))
            reader = csv.reader(stream, delimiter=sep, strict=True)
            yield 'CSV', ((n, row, set()) for n, row in enumerate(reader, start))
    elif ext == '.xlsx':
        book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
        try:
            titles = [ws.title for ws in book.worksheets]
            if not selected and len(titles) == 1:
                selected = titles[0]
            if selected not in titles:
                raise ValueError(f'Choose one worksheet for {path.name} from {titles}.')
            yield selected, _lc_xlsx_rows(book[selected], start)
        finally:
            book.close()
    else:
        raise ValueError('Use a .xlsx workbook or UTF-8 .csv export.')


def _lc_safe_cells(values, ref):
    if any(re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]', s)
           or len(s.encode('utf-16-le')) > 65534 for s in values):
        raise ValueError(f'{ref}: cell contains an unsupported character or exceeds Excel limits.')


def load_source(path, side, cfg):
    """Read one list, preserving original strings and source row references."""
    opt = cfg.get(side, {})
    start = opt.get('header_row', 1)
    if type(start) is not int or not 1 <= start <= 1048576:
        raise ValueError(f'{side}: header_row must be a positive Excel row number.')
    required = cfg.get('required', ['name'])
    rule = cfg.get('id_pattern', '')
    valid_id('', rule)
    rows = []
    with _lc_rows(Path(path), opt.get('sheet'), start) as (sheet, iterator):
        _, headers, _ = next(iterator, (start, [], set()))
        while headers and not headers[-1].strip():
            headers.pop()
        if len(headers) > 100:
            raise ValueError('Limit each source to 100 columns.')
        _lc_safe_cells(headers, f'{side}{start}')
        mapping = _lc_mapping(headers, opt.get('mapping', {}), required, side)
        indices = {k: headers.index(h) for k, h in mapping.items() if h}
        for n, values, numeric in iterator:
            if not any(v.strip() for v in values):
                continue
            if len(rows) >= MAX_ROWS:
                raise ValueError('Limit each list to 1,000 nonempty records.')
            key = f'{side}{n}'
            if any(v != '' for v in values[len(headers):]):
                raise ValueError(f'{key}: data exceeds header width. Check separators and headings.')
            _lc_safe_cells(values, key)
            raw = values[:len(headers)] + [''] * max(0, len(headers) - len(values))
            issues = []
            row = dict(key=key, row=n, raw=raw, issues=issues)
            for field in _LC_FIELDS:
                value = raw[indices[field]] if field in indices else ''
                row[field] = value
                if field in required and not value.strip():
                    issues.append((field, 'Error', value, 'Supply the missing required value.'))
            if row['email'].strip() and not valid_email(row['email']):
                issues.append(('email', 'Warning', row['email'], 'Check the email address format.'))
            if row['id'].strip() and not valid_id(row['id'], rule):
                issues.append(('id', 'Error', row['id'], f'Check the event ID rule ({rule}).'))
            if indices.get('id') in numeric:
                issues.append(('id', 'Warning', row['id'], 'Numeric ID. Verify leading zeros '
                               'and precision against the original, then export IDs as text.'))
            rows.append(row)
    return dict(rows=rows, sheet=sheet, headers=headers, mapping=mapping, header_row=start)


def _digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:32]


def _lc_norm(s):
    return ' '.join(unicodedata.normalize('NFC', s).casefold().split())


class _Groups:
    """Deterministic representative, always the earliest source record."""
    def __init__(self, keys):
        self.head = {k: k for k in keys}
        self.order = {k: i for i, k in enumerate(keys)}

    def root(self, key):
        while key != self.head[key]:
            self.head[key] = self.head[self.head[key]]
            key = self.head[key]
        return key

    def join(self, a, b):
        x, y = sorted((self.root(a), self.root(b)), key=self.order.get)
        self.head[y] = x

    def buckets(self):
        parts = defaultdict(list)
        for k in self.head:
            parts[self.root(k)].append(k)
        return parts


def _prepare(row, cfg):
    # Never coerce IDs or use the cleaned copies to overwrite original values.
    row['nm'] = _lc_norm(row['name'])
    if not any(c.isalnum() for c in row['nm']):
        row['nm'] = ''
    row['sort_nm'] = ' '.join(sorted(row['nm'].split()))
    row['inst'] = _lc_norm(row['org'])
    row['uid'] = row['id'].strip()
    if not any(c.isalnum() for c in row['uid']):
        row['uid'] = ''
    row['good_id'] = valid_id(row['uid'], cfg['id_pattern'])
    row['mail'] = row['email'].strip().casefold() if valid_email(row['email']) else ''
    row['strong'] = bool(row['good_id'] or row['mail'])
    row['enough'] = bool(row['strong'] or any(c.isalnum() for c in row['nm']))


def _edges(rows, threshold):
    """Generate exact nonblank keys and fuzzy candidates. Never truncate ties."""
    links = {}
    keys = list(rows)

    def add(i, j, why):
        link = links.setdefault((keys[i], keys[j]), [])
        if len(links) > MAX_LINKS:
            raise ValueError('More than 12,000 possible links. Check shared placeholders '
                             'and the name threshold. No candidates were silently dropped.')
        link.append(why)

    if not keys:
        return links
    table = pd.DataFrame([{'ID': r['uid'], 'Email': r['mail'],
                           'Row': tuple(r['raw'])} for r in rows.values()], dtype=object)
    for col, label in [('ID', 'Same ID'), ('Email', 'Same email'), ('Row', 'Identical row')]:
        for key, ix in table.groupby(col, sort=False).indices.items():
            if key:
                for i, j in combinations(ix, 2):
                    i, j = int(i), int(j)
                    if col != 'Row' or keys[i][0] == keys[j][0]:
                        add(i, j, label)
    for name_mode in ['nm', 'sort_nm']:
        names = [r[name_mode] if r['enough'] and any(c.isalnum() for c in r['nm'])
                 else '' for r in rows.values()]
        for i, name in enumerate(names):
            if not name:
                continue
            for other, score, offset in process.extract_iter(
                    name, names[i+1:], scorer=fuzz.ratio, score_cutoff=threshold):
                j = i + offset + 1
                if other and (name_mode == 'nm' or
                              fuzz.ratio(rows[keys[i]]['nm'], rows[keys[j]]['nm']) < threshold):
                    add(i, j, 'Same name' if name == other and name_mode == 'nm'
                        else 'Similar or reordered name')
    return links


def _similar(l, r):
    if r and l['nm'] and r['nm']:
        return round(max(fuzz.ratio(l['nm'], r['nm']),
                         fuzz.ratio(l['sort_nm'], r['sort_nm'])))
    return None


def _disputes(members):
    conflicts = []
    for attr, label in [('uid', 'IDs'), ('mail', 'emails'), ('nm', 'names'), ('inst', 'organisations')]:
        if len({m[attr] for m in members if m[attr]}) > 1:
            conflicts.append(label + ' differ')
    if any(m['uid'] and not m['good_id'] for m in members):
        conflicts.append('ID fails rule')
    return conflicts


def _automatic(l, r, members):
    """Only unopposed reliable anchors may resolve without a person."""
    if _disputes(members):
        return ''
    if l['good_id'] and l['uid'] == r['uid'] and (
            l['nm'] and l['nm'] == r['nm'] or l['mail'] and l['mail'] == r['mail']):
        return 'ID'
    if l['mail'] and l['mail'] == r['mail'] and (not l['uid'] or not r['uid']):
        return 'Email'
    return ''


def _reviewer(data, rows, links, saved):
    # Bind all choices to this event, both column maps and every record in their
    # connected component. Moving or editing a relevant row triggers a new check.
    g = _Groups(rows)
    for a, b in links:
        g.join(a, b)
    context = [data['cfg']['event']]
    for side in 'RA':
        source = data[side]
        context.append([source[k] for k in ('sheet', 'headers', 'mapping', 'header_row')])
    case_of, fp = {}, {}
    for root, keys in g.buckets().items():
        case = 'C-' + _digest([context[0], keys])[:8].upper()
        stamp = _digest([context, [(k, rows[k]['raw']) for k in keys]])
        for k in keys:
            case_of[k], fp[k] = case, stamp

    def item(kind, a, b, why):
        left, right = rows[a], rows.get(b)
        token = _digest([kind, a, b, fp[a]])
        rec = saved.get(token)
        if rec:
            if (kind, a, b) != (rec['kind'], rec['left'], rec['right']):
                raise ValueError('Review references changed. Restore the original review columns.')
            right_display = right or dict.fromkeys(FIELDS, '')
            shown = [left['name'], left['id'], right_display['name'], right_display['id'],
                     left['email'], right_display['email'], left['org'], right_display['org']]
            if rec.get('displayed', shown) != shown:
                raise ValueError(f'{a}: evidence edited in review. Restore the displayed values.')
        return dict(case=case_of[a], token=token, kind=kind, left=left, right=right,
                    reason=why, score=_similar(left, right),
                    decision=rec['decision'] if rec else 'Pending', note=rec['note'] if rec else '')
    return case_of, item


def reconcile(data, saved=None):
    saved = saved or {}
    cfg = data['cfg']
    rows = {r['key']: r for side in 'RA' for r in data[side]['rows']}
    for r in rows.values():
        _prepare(r, cfg)
    links = _edges(rows, cfg['threshold'])
    old_pairs = set()
    for rec in saved.values():
        a, b = rec['left'], rec['right']
        if a in rows and b in rows and (rec['decision'] != 'Pending' or rec['note']):
            # Removed evidence is a reason to ask again, never proof of a match.
            old_pairs.add((a, b))
            links.setdefault((a, b), ['Check earlier review against current sources'])
    case_of, item = _reviewer(data, rows, links, saved)
    reviews, duplicates, comparison = [], [], []
    families, merged = _Groups(rows), _Groups(rows)
    reasons = defaultdict(set)
    within = []
    for (a, b), signals in links.items():
        if a[0] != b[0]:
            continue
        families.join(a, b)
        reasons[a].update(signals)
        reasons[b].update(signals)
        evidence = signals + _disputes([rows[a], rows[b]])
        choice = item('Duplicate', a, b, '. '.join(evidence))
        if choice['decision'] == 'Confirm duplicate':
            if not (rows[a]['enough'] and rows[b]['enough']):
                raise ValueError(f'{a}, {b}: verify missing identity data first.')
            merged.join(a, b)
        within.append((a, b, choice))
    for keys in families.buckets().values():
        if len(keys) > 1:
            group = 'G-' + _digest(keys)[:8].upper()
            for k in keys:
                duplicates.append(dict(group=group, row=rows[k], reason='. '.join(sorted(reasons[k]))))

    # Resolve duplicate clusters before comparing across lists. Contradictory
    # decisions cannot produce a new workbook with misleading attendance totals.
    members = merged.buckets()
    held, separate = set(), set()
    for a, b, x in within:
        p, q = merged.root(a), merged.root(b)
        if x['decision'] == 'Keep both':
            if p == q:
                raise ValueError(f'{a}, {b}: conflicting duplicate decisions.')
            separate.add(frozenset((p, q)))
    for a, b, x in within:
        p, q = merged.root(a), merged.root(b)
        if x['decision'] == 'Pending':
            if p == q or frozenset((p, q)) in separate:
                continue
            held.update((p, q))
        reviews.append(x)

    across = defaultdict(list)
    for (a, b), signals in links.items():
        if a[0] != b[0]:
            across[merged.root(a), merged.root(b)].append((a, b, signals))
    degree = defaultdict(int)
    for a, b in across:
        degree[a] += 1
        degree[b] += 1

    # A multiple-choice case requires a decision even if only one ID is exact.
    matches, decisions, pending = {}, [], set(held)
    def match(a, b, how, why):
        if a in matches or b in matches:
            raise ValueError(f'{a}, {b}: more than one match for a participant. '
                             'Resolve duplicate or conflicting decisions.')
        matches[a] = (b, how, why)
        matches[b] = (a, how, why)

    for (a, b), candidates in across.items():
        if a in held or b in held:
            pending.update((a, b))
            continue
        both = [rows[k] for k in members[a]+members[b]]
        signs = list(dict.fromkeys(s for _, _, sig in candidates for s in sig))
        conflicts = _disputes(both)
        evidence = signs + conflicts
        if rows[a]['inst'] and rows[a]['inst'] == rows[b]['inst']:
            evidence.append('Same organisation')
        if degree[a] > 1 or degree[b] > 1:
            evidence.append('Multiple candidates')
        if len(both) > 2:
            evidence.append('Includes confirmed duplicate')
        why = '. '.join(evidence)
        auto = _automatic(rows[a], rows[b], both)
        if auto and degree[a] == degree[b] == 1 and (a, b) not in old_pairs:
            match(a, b, auto, why)
        else:
            x = item('Pair', a, b, why)
            if x['decision'] == 'Same person':
                if not rows[a]['enough'] or not rows[b]['enough']:
                    raise ValueError(f'{a}, {b}: verify missing identity data first.')
                match(a, b, 'Reviewer', why)
            decisions.append((a, b, x))

    for a, b, x in decisions:
        if x['decision'] == 'Pending':
            if a in matches or b in matches:
                continue  # A positive choice rules out its other candidates.
            pending.update((a, b))
        reviews.append(x)
    pending.difference_update(matches)
    for k, group in members.items():
        if k in pending or k in matches:
            continue
        if not any(rows[v]['strong'] for v in group):
            pending.add(k)
            reviews.append(item('Incomplete', k, '', 'Verify identity. Supply a valid email or ID to classify an isolated row.'))

    explanation = {}
    for x in reviews:
        if x['decision'] == 'Pending':
            for person in (x['left'], x['right']):
                if person:
                    explanation[person['key']] = x['reason']
    for k, row in rows.items():
        case = case_of[k]
        r = row if k[0] == 'R' else None
        a = None if r else row
        if merged.root(k) != k:
            status, method, why = 'Duplicate', 'Reviewer', 'Counted once with ' + merged.root(k)
        elif k in matches:
            other, method, why = matches[k]
            status = 'Matched'
            if a:
                row['status'] = status
                continue
            a = rows[other]
            if row['issues'] or a['issues']:
                why += '. See Data Issues'
        elif k in pending:
            status, method, why = 'Review', 'Pending', explanation.get(k, 'Review connected duplicates first.')
        else:
            status, method = ('Missing' if r else 'Unregistered'), 'One list only'
            why = 'No remaining candidate for this registration' if r else 'No remaining registration for this check-in'
        row['status'] = status
        comparison.append(dict(r=r, a=a, status=status, method=method, reason=why, case=case))

    # Reconcile two independent populations, retaining extra rows as evidence.
    from collections import Counter
    ctr = {s: Counter(r['status'] for r in data[s]['rows']) for s in 'RA'}
    nr, na = (len(data[s]['rows']) for s in 'RA')
    m = ctr['R']['Matched']
    n = nr - ctr['R']['Duplicate']
    cases = {case_of[k] for k in pending}
    stats = dict(reg=nr, att=na, matched=m, missing=ctr['R']['Missing'],
        walkins=ctr['A']['Unregistered'], pending_r=ctr['R']['Review'], pending_a=ctr['A']['Review'],
        dup_r=ctr['R']['Duplicate'], dup_a=ctr['A']['Duplicate'], cases=len(cases),
        issues=sum(len(r['issues']) for r in rows.values()), rate=m/n if n else None,
        people=m+ctr['A']['Unregistered'])
    if (m != ctr['A']['Matched'] or m+stats['pending_r']+stats['missing'] != n
            or stats['people']+stats['pending_a']+stats['dup_a'] != na
            or len(comparison) != nr+na-m
            or cases != {x['case'] for x in reviews if x['decision'] == 'Pending'}):
        raise ValueError('Internal count check failed. Withhold the report.')
    active = {x['token'] for x in reviews}
    stale = sum(1 for token, x in saved.items() if token not in active
                and (x['decision'] != 'Pending' or x['note']))
    if stale:
        data['warnings'].append(f'{stale} earlier entries or notes could not be carried over. '
              'Check changed records and decisions against the previous report.')
    reviews.sort(key=lambda x: (x['decision'] != 'Pending', x['case'], x['kind']))
    data.update(stats=stats, review=reviews, duplicates=duplicates, comparison=comparison)
    return data


def build_report(data):
    """Produce an offline snapshot. Only the decision fields and event rules are inputs."""
    from datetime import datetime, timezone
    from functools import lru_cache
    from math import ceil
    from unicodedata import east_asian_width
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
    from openpyxl.utils import get_column_letter as col
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.worksheet.hyperlink import Hyperlink
    from openpyxl.worksheet.properties import PageSetupProperties

    book = Workbook()
    book.remove(book.active)
    book.properties.creator = 'ListCheck AI'
    book.properties.title = 'Excel Participant List Checker'
    cfg, s = data['cfg'], data['stats']
    now = datetime.now(timezone.utc).strftime('%d %b %Y   %H:%M UTC')
    pine, ink, teal, muted = '082F2A', '123932', '007F60', '46685F'
    lime, ivory, white = 'C6F369', 'F6F8F4', 'FFFFFF'
    mint, green, haze = 'E1F6EB', '005C48', 'E4EDE8'
    amber, honey, rust, rose, gold = 'FFB956', 'FFF0D5', '9F432E', 'FFEBE1', '804300'
    edit, edit_ink = 'E6FABB', '254924'
    src = {'R': 'Registration', 'A': 'Attendance'}
    shade = {'Matched': (mint, green), 'Missing': (rose, rust),
             'Unregistered': (haze, pine), 'Review': (honey, gold),
             'Pending': (amber, pine), 'Warning': (honey, gold),
             'Error': (rose, rust), 'Duplicate': (honey, gold)}
    widths = {}

    @lru_cache(None)
    def style(bg, fg, size, bold, align, link):
        return (PatternFill('solid', fgColor=bg),
                Font(name='Segoe UI', size=size, bold=bold, color=fg,
                     underline='single' if link else None),
                Alignment(horizontal=align, vertical='center', wrap_text=True,
                          indent=0 if align == 'center' else 1))

    def put(w, r, j, v, bg=white, fg=ink, size=11, bold=False, end=None,
            align='left', height=22, link=None, fmt=None):
        end = end or j
        if j < end:
            w.merge_cells(start_row=r, start_column=j, end_row=r, end_column=end)
        c = w.cell(r, j)
        if isinstance(v, str):
            if len(v) > 32767:
                raise ValueError(f'Value exceeds Excel limit on {w.title} {c.coordinate}')
            c.value = v
            c.data_type = 's'  # Formula-like source text is literal evidence.
            c.number_format = '@'
        else:
            c.value = v
        c.fill, c.font, c.alignment = style(bg, fg, size, bold, align, bool(link))
        if fmt:
            c.number_format = fmt
        if link:
            c.hyperlink = Hyperlink(ref=c.coordinate, location=f"'{link}'!A1")
        if isinstance(v, str) and v:
            budget = max(4, int((sum(widths[w][j-1:end]) - 4) * 9 / size))
            if len(v) > budget // 2 or '\n' in v:
                n = sum(max(1, ceil(sum(2 if east_asian_width(t) in 'WF' else 1
                                       for t in line) / budget)) for line in v.split('\n'))
                height = max(height, n * (size + 5) + 6)
        dim = w.row_dimensions[r]
        dim.height = max(dim.height or 0, min(405, height))
        return c

    def page(name, sizes, tab):
        w = book.create_sheet(name)
        widths[w] = sizes
        w.sheet_view.showGridLines = False
        w.sheet_view.zoomScale = 90 if name in ('Dashboard','Settings') else 85
        w.page_margins.left = w.page_margins.right = .28
        w.page_margins.top = w.page_margins.bottom = .50
        w.sheet_properties.tabColor = tab
        w.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        w.page_setup.orientation = 'landscape'
        w.page_setup.paperSize = w.PAPERSIZE_A4
        w.page_setup.fitToWidth = 1 if sum(sizes) < 265 else 2
        w.page_setup.fitToHeight = 0
        w.oddFooter.left.text = 'ListCheck AI   /   &A'
        w.oddFooter.right.text = 'Page &P of &N'
        for i, width in enumerate(sizes, 1):
            w.column_dimensions[col(i)].width = width
        return w

    def banner(w, desc):
        # Keep critical guidance in the first screen of a wide table.
        last = len(widths[w]) - int(w.title == 'Manual Review')
        edge = next((i for i in range(3, last+1) if sum(widths[w][:i]) >= 134), last)
        put(w, 1, 1, f'{len(book.worksheets):02d}    {w.title}', pine, white, 14, True, 2, height=35)
        put(w, 1, 3, 'LISTCHECK AI     /     ' + now, pine, lime, 10, True, edge, 'right')
        put(w, 2, 1, 'Dashboard', lime, pine, 11, True, 2, link='Dashboard', height=30)
        put(w, 2, 3, desc, ivory, ink, 10, False, edge)
        if edge < last:
            put(w, 1, edge+1, '', pine, white, end=last)
            put(w, 2, edge+1, '', ivory, ink, end=last)

    def table(name, desc, labels, sizes, rows, frozen, flags=(), edits=(), tab=green):
        w = page(name, sizes, tab)
        banner(w, desc)
        w.freeze_panes = col(frozen+1) + '5'
        w.print_title_rows = '1:4'
        for j, label in enumerate(labels, 1):
            bg = lime if j in edits else pine if name == 'Manual Review' and 8 <= j <= 10 else teal
            put(w, 4, j, label, bg, pine if j in edits else white, 10, True, height=32)
        count = 0
        for i, record in enumerate(rows, 5):
            count += 1
            for j, value in enumerate(record, 1):
                bg, fg = (white if i % 2 else ivory), ink
                if name == 'Manual Review' and 8 <= j <= 10:
                    bg = 'F2F6F5' if i % 2 else haze
                if j in flags:
                    bg, fg = shade.get(value, (bg, ink))
                if j in edits:
                    bg, fg = edit, edit_ink
                emph = j in flags or j == 1 or (name == 'Manual Review' and j in (3, 6, 9))
                put(w, i, j, value, bg, fg, 10, emph, height=35 if edits else 26,
                    align='center' if isinstance(value, (int, float)) else 'left')
        if edits:
            for j, k, title, bg in [(1,2,'CASE   /   '+str(s['cases'])+' OPEN',haze),
                    (3,4,'YOUR DECISION',edit), (5,7,'LEFT RECORD',mint),
                    (8,10,'RIGHT RECORD',haze), (11,12,'MATCH EVIDENCE',mint),
                    (13,16,'CONTACT AND ORGANISATION',haze)]:
                put(w, 3, j, title, bg, pine, 9, True, k, height=23)
        else:
            summary = f'{count:,} ' + ('row' if count == 1 else 'rows')
            put(w, 3, 1, summary if count else 'No records', haze, pine, 10, True, 2)
            target = 'Comparison' if name in src.values() else 'Manual Review'
            put(w, 3, 3, target, mint, green, 10, True, 4, link=target)
            if len(labels) > 4:
                put(w, 3, 5, 'Settings', ivory, green, 10, True, min(6,len(labels)), link='Settings')
        w.auto_filter.ref = f'A4:{col(len(labels))}{w.max_row}'
        return w

    d = page('Dashboard', [20, 15, 16, 15, 16, 15, 15, 16], pine)
    d.page_setup.fitToHeight = 1
    d.print_options.horizontalCentered = True
    provisional = bool(s['cases'])
    registered, scans = s['reg'] - s['dup_r'], s['att'] - s['dup_a']
    put(d, 1, 1, 'LISTCHECK AI     /     ATTENDANCE', pine, lime, 10, True, 4, height=25)
    put(d, 1, 5, 'Updated    ' + now, pine, white, 10, end=8, align='right')
    put(d, 2, 1, cfg.get('event') or 'Attendance summary', pine, white, 19, True, 6, height=38)
    put(d, 2, 7, 'IN REVIEW' if provisional else 'REVIEW COMPLETE',
        pine, amber if provisional else lime, 10, True, 8, 'right')
    d.row_dimensions[3].height = 7
    metrics = [
        ('REGISTERED RATE', s['rate'] if registered else '—',
         ('Provisional' if provisional else 'Final rate') if registered else 'No registrations', lime, pine),
        ('MATCHED', s['matched'], f'Of {registered:,} registrations', mint, pine),
        ('PEOPLE PRESENT', s['people'], f'Includes {s["walkins"]:,} walk-in' + ('s' if s['walkins'] != 1 else ''), haze, pine),
        ('OPEN CASES', s['cases'], 'Awaiting decisions' if provisional else 'All cases resolved',
         amber if provisional else teal, pine if provisional else white)]
    for j, (title, v, hint, bg, fg) in zip((1,3,5,7), metrics):
        put(d, 4, j, title, bg, fg, 10, True, j+1, 'center', 25)
        put(d, 5, j, v, bg, fg, 31 if j == 1 else 25, True, j+1, 'center', 46,
            fmt='0.00%' if j == 1 and registered else '#,##0')
        put(d, 6, j, hint, bg, fg, 10, False, j+1, 'center', 24)
    d.row_dimensions[7].height = 9
    put(d, 8, 1, 'Source totals', pine, white, 12, True, 2, height=26)
    put(d, 8, 3, 'Counted rows include pending records and exclude confirmed extra copies.',
        pine, white, 10, end=8, align='right')
    for j, label in enumerate(['Source','Raw rows','Matched','Absent','Walk-ins','Pending','Extras','Counted'], 1):
        put(d, 9, j, label, haze, pine, 10, True, align='center')
    counts = [
        ['Registration', s['reg'], s['matched'], s['missing'], '—', s['pending_r'], s['dup_r'], registered],
        ['Attendance', s['att'], s['matched'], '—', s['walkins'], s['pending_a'], s['dup_a'], scans]]
    for i, values in enumerate(counts, 10):
        for j, v in enumerate(values, 1):
            bg = mint if j == 8 else honey if j == 6 and v else (white if i == 10 else ivory)
            put(d, i, j, v, bg, green if j == 1 else ink, 11, j in (1,8), align='center',
                link=v if j == 1 else None, fmt='#,##0', height=24)
    d.row_dimensions[12].height = 6

    # Proportional strip, regenerated with the snapshot. Use hard colour stops
    # within boundary cells so a small category is not rounded to a whole column.
    from openpyxl.styles.fills import GradientFill, Stop
    parts = [(s['matched'],teal), (s['pending_r'],amber), (s['missing'],'ACBEBA')]
    for j, k, label, value, bg in [(1,3,'Registered attendees',s['matched'],mint),
            (4,5,'Pending',s['pending_r'],honey), (6,8,'Absent',s['missing'],haze)]:
        put(d, 13, j, f'{label}    {value:,}', bg, pine, 10, True, k, 'center', 23)
    x = 0
    for j, width in enumerate(widths[d],1):
        span = width / sum(widths[d])
        a, stops = 0, []
        for count, color in parts:
            b = a + count / max(registered, 1)
            lo, hi = max(0,(a-x)/span), min(1,(b-x)/span)
            if hi-lo > .00001:
                stops.extend([Stop(color=color, position=lo if not stops else lo+.000001),
                              Stop(color=color, position=hi)])
            a = b
        c = d.cell(14,j)
        c.fill = (GradientFill(type='linear', degree=0, stop=stops) if len(stops)>2
                  else PatternFill('solid', fgColor=stops[0].color if stops else haze))
        x += span
    d.row_dimensions[14].height = 9
    d.row_dimensions[15].height = 8
    issues = s['issues']
    put(d, 16, 1, 'Next step', pine, lime, 11, True, 2, height=28)
    action = (f"Review {s['pending_r']:,} registration and {s['pending_a']:,} check-in rows. A case can include several rows."
              if provisional else 'Check flagged contact details before follow-up.' if issues else 'Check the comparison before sharing totals.')
    put(d, 16, 3, action, pine, white, 10, False, 8)
    for j, end, label, target, bg in [
            (1,2,'Manual Review','Manual Review',amber if provisional else mint),
            (3,4,f'Data Issues  ({issues:,})','Data Issues',honey if issues else ivory),
            (5,6,'Comparison','Comparison',mint),
            (7,8,'Duplicates','Duplicates',haze)]:
        put(d, 17, j, label, bg, pine, 11, True, end, 'center', 29, link=target)
    put(d,18,1,'Settings',ivory,green,10,True,2,link='Settings')
    put(d,18,3,'Save decisions and rerun with both original lists to update this snapshot.',ivory,muted,10,end=8)
    if data.get('warnings'):
        put(d, 19, 1, 'Check messages in Settings before using these results.', amber, pine, 11, True, 8, link='Settings')

    for side, label in src.items():
        h = data[side]
        table(label, 'Values are copied as text. Use the reference and row to check the original list.',
              ['Ref', 'Status', 'Source sheet', 'Row'] + h['headers'],
              [11,20,19,10] + [max(33 if t == h['mapping'].get('email') else 21,
                                    min(len(t)+8, 40)) for t in h['headers']],
              ([r['key'],r['status'],h['sheet'],r['row']] + r['raw'] for r in h['rows']), 2, (2,))

    def fields(row, *keys):
        return [row[k] if row else '' for k in keys]

    table('Comparison', 'Filter by status or organisation. Scroll right for evidence and contact details.',
          ['Status','Method','Reg ref','Registered name','Reg ID','Scan ref','Check-in name','Scan ID',
           'Organisation','Scan organisation','Evidence','Case ID','Reg email','Scan email'],
          [19,18,13,22,13,13,22,13,22,23,42,18,33,33],
          ([x['status'],x['method']] + fields(x['r'],'key','name','id') + fields(x['a'],'key','name','id')
           + fields(x['r'],'org') + fields(x['a'],'org') + [x['reason'],x['case']]
           + fields(x['r'],'email') + fields(x['a'],'email') for x in data['comparison']), 2, (1,), tab=teal)
    table('Duplicates', 'Group IDs link possible repeats. Only confirmed extras leave the count.',
          ['Group ID','Ref','Status','Name','ID','Email','Organisation','Reason'],
          [19,13,21,26,16,36,24,44],
          ([x['group']] + fields(x['row'],'key','status','name','id','email','org') + [x['reason']]
           for x in data['duplicates']), 2, (3,), tab=gold)
    table('Data Issues', 'Check each issue against its source. Email warnings cover format only.',
          ['Ref','Severity','Field','Original value','Suggested action','Name','Organisation','Status'],
          [13,16,19,36,48,25,24,22],
          ([r['key'],sev,f,v,msg,r['name'],r['org'],r['status']] for side in src for r in data[side]['rows']
           for f,sev,v,msg in r['issues']), 2, (2,8), tab=gold)

    def review_rows():
        for x in data['review']:
            a, b = x['left'], x['right']
            yield ([x[k] for k in ('case','kind','decision','note')]
                   + fields(a,'key','name','id') + fields(b,'key','name','id')
                   + [x['score'],x['reason']] + fields(a,'email') + fields(b,'email')
                   + fields(a,'org') + fields(b,'org') + [x['token']])

    review = table('Manual Review',
       'Choose in C and add notes in D. R = registration, A = attendance. Save and rerun.',
       ['Case ID','Kind','Decision','Note','Left ref','Left name','Left ID','Right ref','Right name',
        'Right ID','Similarity / 100','Evidence','Left email','Right email','Left organisation','Right organisation','Token'],
       [17,14,22,19,11,19,11,12,19,12,17,39,33,33,23,23,36],
       review_rows(), 3, edits=(3,4), tab=amber)
    review.column_dimensions['Q'].hidden = True
    # Resolve the list by row kind so the choices still work after sorting.
    if data['review']:
        from openpyxl.formatting.rule import CellIsRule
        review.conditional_formatting.add('C5:C' + str(review.max_row),
            CellIsRule(operator='equal', formula=['"Pending"'],
                       fill=PatternFill('solid', fgColor=amber)))
        dv = DataValidation(type='list', allow_blank=False, showErrorMessage=True,
            formula1="""INDIRECT(IF($B5="Pair","'Settings'!$B$22:$B$24",IF($B5="Duplicate","'Settings'!$C$22:$C$24","'Settings'!$D$22")))""")
        dv.error = 'Use the dropdown. For incomplete records, correct the source before rerunning.'
        dv.errorTitle = 'Check the decision'
        review.add_data_validation(dv)
        dv.add('C5:C' + str(review.max_row))

    w = page('Settings', [25,32,32,32], teal)
    banner(w, 'Edit the mint cells B6 to B8. Save and rerun to apply.')
    w.freeze_panes = 'B5'
    put(w, 4, 1, 'Event rules', teal, white, 11, True, 4)
    for i, (label, value, hint) in enumerate([
        ('Event', cfg.get('event',''), 'This report covers one event.'),
        ('Required fields', ','.join(cfg['required']), 'Use name, id, email or org, separated by commas.'),
        ('ID rule', cfg['id_pattern'], 'Use any, digits or alnum. For fixed lengths, try digits:3.'),
        ('Name threshold', cfg['threshold'], 'Use 1 to 100. A name alone needs review.')], 5):
        put(w, i, 1, label, ivory, ink, 11, True)
        put(w, i, 2, value, edit if i != 5 else ivory, edit_ink if i != 5 else ink, 11, True)
        put(w, i, 3, hint, ivory, muted, 10, end=4)
    limit = DataValidation(type='whole', operator='between', formula1='1', formula2='100',
                           allow_blank=False, showErrorMessage=True)
    limit.errorTitle = 'Invalid threshold'
    limit.error = 'Enter a whole number from 1 to 100.'
    w.add_data_validation(limit)
    limit.add('B8')
    w.row_dimensions[9].height = 10
    put(w, 10, 1, 'Source columns   /   Read only', teal, white, 11, True, 4)
    for j, v in enumerate(['Field','Registration','Attendance','Use'], 1):
        put(w, 11, j, v, pine, white, 10, True)
    for i, (key,label,hint) in enumerate([
        ('file','File','Source filename'), ('sheet','Sheet','Original tab or CSV'),
        ('header_row','Header row','Source row number'), ('name','Name','Similarity suggestions'),
        ('id','Participant ID','Text with leading zeros'), ('email','Email','Format and matching'),
        ('org','Organisation','Context for review')], 12):
        bg = ivory if i % 2 else white
        put(w, i, 1, label, bg, ink, 10, True)
        for j, side in enumerate(src, 2):
            h = data[side]
            put(w, i, j, h[key] if i < 15 else h['mapping'].get(key,''), bg, ink, 10)
        put(w, i, 4, hint, bg, muted, 10)
    w.row_dimensions[19].height = 10
    put(w, 20, 1, 'Decision guide   /   Select these values on Manual Review', teal, white, 11, True, 4)
    choices = [
        ('Kind','Pair','Duplicate','Incomplete'),
        ('Unresolved','Pending','Pending','Pending'),
        ('One person','Same person','Confirm duplicate',''),
        ('Separate people','Different people','Keep both','')]
    for i, values in enumerate(choices, 21):
        for j, value in enumerate(values, 1):
            put(w, i, j, value, pine if i == 21 else ivory, white if i == 21 else ink, 10, i == 21)
    put(w, 25, 1, 'Verify incomplete entries in the source, then rerun. Recheck changes before accepting a match.', ivory, muted, 10, end=4)
    if data.get('warnings'):
        put(w, 27, 1, 'Messages from this run', gold, white, 11, True, 4)
        for i, message in enumerate(data['warnings'], 28):
            put(w, i, 1, message, honey, gold, 10, end=4)
    book.active = 0
    return book


def _file_check(path):
    p = Path(path)
    if not p.is_file():
        raise ValueError(f'No file named {p.name}.')
    if p.stat().st_size > 32 * 1024**2:
        raise ValueError('Use a flat values-only export under 32 MiB per file.')
    if p.suffix.lower() == '.xlsx':
        with ZipFile(p) as archive:
            if sum(z.file_size for z in archive.infolist()) > 128 * 1024**2:
                raise ValueError('Workbook expands beyond 128 MiB. Export only the selected table.')
    return p


def read_review(path):
    if _file_check(path).suffix.lower() != '.xlsx':
        raise ValueError('Supply the last ListCheck .xlsx report, including Settings.')
    book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        if 'Settings' not in book.sheetnames or 'Manual Review' not in book.sheetnames:
            raise ValueError('Review workbook needs Settings and Manual Review.')
        w = book['Settings']
        def setting(address):
            cell = w[address]
            if cell.data_type in ('e', 'f'):
                raise ValueError('Use literal settings. Formulas are not supported.')
            return '' if cell.value is None else cell.value
        cfg = dict(event=setting('B5'), required=[x.strip() for x in
            str(setting('B6')).split(',') if x.strip()], id_pattern=setting('B7') or 'any',
            threshold=setting('B8'))
        for side, col in [('R', 'B'), ('A', 'C')]:
            cfg[side] = dict(sheet=setting(col+'13'), header_row=setting(col+'14'),
                mapping={key: setting(col+str(i)) for i, key in enumerate(FIELDS, 15)})
        saved = {}
        sheet = book['Manual Review']
        sheet.reset_dimensions()
        for i, cells in enumerate(sheet.iter_rows(min_row=4, max_col=17), 4):
            if i > 2*MAX_LINKS + 2*MAX_ROWS + 4:
                raise ValueError('Review table exceeds the supported range.')
            if any(c.data_type in ('f', 'e') for c in cells):
                raise ValueError(f'Review row {i}: use only literal text.')
            values = ['' if c.value is None else str(c.value) for c in cells]
            kind, decision, note, left, right, token = [values[j] for j in (1,2,3,4,7,16)]
            if i == 4:
                if [kind, decision, note, left, right, token] != [
                        'Kind', 'Decision', 'Note', 'Left ref', 'Right ref', 'Token']:
                    raise ValueError('Review column layout changed. Use the original report.')
                continue
            if not any(values):
                continue
            decision = decision or 'Pending'
            if (decision not in OPTIONS.get(kind, ()) or token in saved or
                    not re.fullmatch(r'[0-9a-f]{32}', token)
                    or not re.fullmatch('[RA][0-9]+', left)
                    or (kind == 'Incomplete' and right)
                    or (kind != 'Incomplete' and (not re.fullmatch('[RA][0-9]+', right)
                        or left == right or (kind == 'Duplicate') != (left[0] == right[0])))
                    or (kind == 'Pair' and not left.startswith('R'))):
                raise ValueError(f'Review row {i}: invalid choice or changed review structure.')
            saved[token] = dict(kind=kind, decision=decision, note=note, left=left, right=right,
                displayed=[values[j] for j in (5,6,8,9,12,13,14,15)])
        return cfg, saved
    finally:
        book.close()


def prepare(registration, attendance, config=None, review=None):
    if config is None:
        config = {}
    if not isinstance(config, dict) or set(config) - set(DEFAULTS) - {'R', 'A'}:
        raise ValueError('Use event, required, id_pattern, threshold, R and A in the JSON settings.')
    cfg, saved = read_review(review) if review else ({}, {})
    if review and config:
        raise ValueError('Use Settings in the reviewed workbook or start a new run with a config.')
    cfg = {**DEFAULTS, **cfg, **config}
    if not isinstance(cfg['event'], str) or not 1 <= len(cfg['event'].strip()) <= 80:
        raise ValueError('Use an event title of 1 to 80 characters.')
    if type(cfg['threshold']) is not int or not 1 <= cfg['threshold'] <= 100:
        raise ValueError('Use an integer name threshold from 1 to 100.')
    if not isinstance(cfg['required'], list) or any(k not in FIELDS for k in cfg['required']):
        raise ValueError('Required fields must be a list chosen from name, id, email, org.')
    if not isinstance(cfg['id_pattern'], str):
        raise ValueError('Use a text ID rule.')
    data = dict(cfg=cfg, warnings=[])
    for s, path in [('R', registration), ('A', attendance)]:
        opt = cfg.setdefault(s, {})
        if not isinstance(opt, dict) or set(opt)-{'mapping','sheet','header_row'}:
            raise ValueError('Source settings take only sheet, header_row and mapping.')
        p = _file_check(path)
        data[s] = load_source(p, s, cfg)
        data[s]['file'] = p.name
        if len(data[s]['rows']) > MAX_ROWS or len(data[s]['headers']) > 100:
            raise ValueError('Use up to 1,000 nonempty rows and 100 columns per list.')
    if (Path(registration).samefile(attendance) and data['R']['sheet'] == data['A']['sheet']):
        raise ValueError('Select two separate lists. The same table was supplied twice.')
    if not data['R']['rows'] and not data['A']['rows']:
        raise ValueError('Both lists are empty. Check sheet and header selections.')
    return data, saved


def write_report(data, destination):
    """Check a complete in-memory report before exclusive creation at a new path."""
    from io import BytesIO
    p = Path(destination)
    if p.suffix.lower() != '.xlsx' or p.exists():
        raise ValueError('Choose a new .xlsx filename. Existing files are never overwritten.')
    buffer = BytesIO()
    wb = build_report(data)
    wb.save(buffer)
    wb.close()
    buffer.seek(0)
    test = load_workbook(buffer, read_only=True, data_only=False, keep_links=False)
    try:
        if (len(test.sheetnames) != 8 or test['Dashboard']['C5'].value != data['stats']['matched']
                or test['Manual Review'].max_row != 4+len(data['review'])):
            raise ValueError('Workbook verification failed before writing.')
    finally:
        test.close()
    with p.open('xb') as stream:
        stream.write(buffer.getbuffer())


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     epilog='For a file-free capability check use --probe, or --probe --help.')
    if '--probe' in sys.argv[1:]:
        parser.add_argument('--probe', action='store_true', help='Check the runtime only and suggest a mode')
        parser.add_argument('--mode', choices=['auto', 'full', 'excel', 'chat'], default='auto')
        parser.add_argument('--no-files', action='store_false', dest='files', help='No input/output access')
        parser.add_argument('--pasted', action='store_true', help='Only anonymised pasted lists available')
        parser.add_argument('--rows', type=int, help='Larger list size excluding headers')
        parser.add_argument('--excel-available', action='store_true', help='Supported Excel confirmed')
        parser.add_argument('--review-needed', action='store_true', help='Resume an existing Full review')
        options = vars(parser.parse_args())
        options.pop('probe')
        try:
            print(json.dumps(probe(**options), indent=2))
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    parser.add_argument('registration')
    parser.add_argument('attendance')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--config', help='Event settings as UTF-8 JSON')
    group.add_argument('--review', help='Reviewed ListCheck workbook')
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--inspect', action='store_true', help='Show mappings and row counts only')
    action.add_argument('--out', help='New .xlsx report')
    args = parser.parse_args()
    capability = probe(mode='full', review_needed=bool(args.review))
    if not capability['full_ready']:
        print('ListCheck stopped. ' + ' '.join(capability['issues']) +
              ' Use --probe to reassess. Keep all original files and review decisions.', file=sys.stderr)
        return 2
    try:
        cfg = json.loads(Path(args.config).read_text('utf-8-sig')) if args.config else {}
        data, saved = prepare(args.registration, args.attendance, cfg, args.review)
        if args.inspect:
            info = {s: {k: data[s][k] for k in ('file', 'sheet', 'header_row', 'mapping')}
                    | {'count': len(data[s]['rows'])} for s in 'RA'}
            info['rules'] = {k: data['cfg'][k] for k in DEFAULTS}
        else:
            reconcile(data, saved)
            write_report(data, args.out)
            info = {'report': Path(args.out).name, 'stats': data['stats'], 'messages': data['warnings']}
        print(json.dumps(info, indent=2))
        return 0
    except (OSError, ValueError, TypeError, csv.Error, BadZipFile, KeyError) as exc:
        print('ListCheck stopped. ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
