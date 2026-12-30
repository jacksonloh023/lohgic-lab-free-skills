"""Read-only HTML view checks using only the bundled fictional workshop."""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
import dashboard as view
import listcheck as lc


class Dashboard(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.r = HERE / 'registration.csv'
        self.a = HERE / 'attendance.csv'
        self.cfg = json.loads((HERE / 'workshop.json').read_text(encoding='utf8'))
        self.before = self.root / 'before.xlsx'
        self.out = self.root / 'view.html'
        self.template = self.root / 'template.txt'
        self.template.write_text(view.TOKEN, encoding='utf8')

    def report(self, dest, prior=None):
        data = lc.reconcile(*lc.prepare(self.r, self.a, None if prior else self.cfg, prior))
        lc.write_report(data, dest)
        return data['stats']

    def edit(self, sheet, values, name='copy.xlsx'):
        dest = self.root / name
        wb = load_workbook(self.before)
        try:
            for k, value in values.items():
                wb[sheet][k] = value
            wb.save(dest)
        finally:
            wb.close()
        return dest

    def test_before_and_after(self):
        first = self.report(self.before)
        controls = {}
        for i, rec in enumerate(view.snapshot(self.before)['review'], 5):
            controls[f'C{i}'] = 'Same person' if rec['kind'] == 'Pair' else 'Confirm duplicate'
            controls[f'D{i}'] = 'Private reviewer message'
        edits = self.edit('Manual Review', controls)
        after = self.root / 'after.xlsx'
        last = self.report(after, edits)
        originals = (after.read_bytes(), self.before.read_bytes())
        view.render(after, self.out, self.before, self.template)
        text = self.out.read_text(encoding='utf8')
        self.assertNotIn('@', text)
        self.assertNotIn('Private reviewer message', text)
        self.assertNotIn('08:31', text)
        result = json.loads(text)
        for side, counts in [('before', first), ('current', last)]:
            self.assertEqual({k: result[side][k] for k in counts}, counts)
        self.assertEqual(result['current']['rows'][0]['id'], '001')
        self.assertEqual(result['current']['warnings'][0]['ref'], 'R7')
        self.assertEqual(len(result['before']['review']), 2)
        self.assertEqual(originals, (after.read_bytes(), self.before.read_bytes()))
        with self.assertRaises(FileExistsError):
            view.render(after, self.out, template=self.template)
        self.assertEqual(self.out.read_text(encoding='utf8'), text)

    def test_same_sources_and_event(self):
        self.report(self.before)
        for sheet, key, value in [('Settings', 'B5', 'Different event'),
                                  ('Attendance', 'I5', '10:10')]:
            with self.assertRaisesRegex(ValueError, 'same event'):
                view.render(self.edit(sheet, {key: value}), self.out, self.before, self.template)
            self.assertFalse(self.out.exists())

    def test_unapplied_decision_in_an_open_case(self):
        self.r, self.a = self.root / 'reg.csv', self.root / 'att.csv'
        self.r.write_text('ID,Name,Email\n001,Hana,team@example.org\n002,Alex,team@example.org\n',
                          encoding='utf8')
        self.a.write_text('ID,Name,Email\n,Hana,team@example.org\n', encoding='utf8')
        self.cfg = {'event': 'Shared address'}
        self.report(self.before)
        first_edit = self.edit('Manual Review', {'C5': 'Keep both'})
        self.before = self.root / 'two-pairs.xlsx'
        self.report(self.before, first_edit)
        self.assertEqual(view.snapshot(self.before)['cases'], 1)
        second_edit = self.edit('Manual Review', {'C5': 'Different people'}, 'second-edit.xlsx')
        with self.assertRaisesRegex(ValueError, 'Rerun Full Mode'):
            view.render(second_edit, self.out)
        self.assertFalse(self.out.exists())
        final = self.root / 'applied.xlsx'
        self.report(final, second_edit)
        view.render(final, self.out, self.before)
        html = self.out.read_text(encoding='utf8')
        self.assertNotIn(view.TOKEN, html)
        self.assertNotIn('team@example.org', html)
        self.assertEqual(view.snapshot(final)['pending_r'], 1)

    def test_malformed_results(self):
        self.report(self.before)
        for sheet, key, value in [('Dashboard', 'C5', 8), ('Dashboard', 'A5', 0.66),
                                  ('Manual Review', 'D5', '=2+2'), ('Registration', 'F5', '#REF!'),
                                  ('Comparison', 'C5', 'R3'), ('Manual Review', 'C5', 'Pending?')]:
            with self.subTest(sheet=sheet, key=key), self.assertRaises(ValueError):
                view.snapshot(self.edit(sheet, {key: value}))
        self.template.write_text(view.TOKEN * 2, encoding='utf8')
        with self.assertRaises(ValueError):
            view.render(self.before, self.out, template=self.template)
        self.assertFalse(self.out.exists())

    def test_zero_denominator_and_escaped_payload(self):
        self.r = self.root / 'empty.csv'
        self.r.write_text('No. Matrik,Nama Penuh,Alamat E-mel,Organisasi\n', encoding='utf8')
        self.cfg['event'] = '</script>&<b>\u2028\u2029'
        self.report(self.before)
        view.render(self.before, self.out, template=self.template)
        text = self.out.read_text(encoding='utf8')
        self.assertFalse(any(c in text for c in '<>&\u2028\u2029'))
        data = json.loads(text)
        self.assertIsNone(data['before'])
        self.assertEqual(data['current']['event'], self.cfg['event'])
        self.assertIsNone(data['current']['rate'])


if __name__ == '__main__':
    unittest.main()
