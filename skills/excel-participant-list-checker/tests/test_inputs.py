"""Input regression tests. Every fixture is temporary and synthetic."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import listcheck as lc


class InputTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.csv = Path(tmp.name) / 'list.csv'
        self.xlsx = self.csv.with_suffix('.xlsx')
        self.cfg = {'required': ['name'], 'id_pattern': 'digits:3', 'R': {}, 'A': {}}

    def read(self, body):
        self.csv.write_text(body, encoding='utf-8-sig')
        before = self.csv.read_bytes()
        try:
            return lc.load_source(self.csv, 'R', self.cfg)
        finally:
            self.assertEqual(before, self.csv.read_bytes())

    def test_malay_csv_and_issues(self):
        data = self.read('Nama Penuh;No. Matrik;Alamat E-mel;Syarikat;Notes\n'
                         ' Nur   Ayu ;001;bad@gmail;USM;"A;B"\n\n;2;a@example.org;U;\n')
        self.assertEqual(data['mapping'], dict(name='Nama Penuh', id='No. Matrik',
                                               email='Alamat E-mel', org='Syarikat'))
        first, last = data['rows']
        self.assertEqual(first['raw'], [' Nur   Ayu ', '001', 'bad@gmail', 'USM', 'A;B'])
        self.assertEqual(first['issues'][0][:3], ('email', 'Warning', 'bad@gmail'))
        self.assertEqual(last['key'], 'R4')
        self.assertEqual({i[0] for i in last['issues']}, {'id', 'name'})

    def test_ambiguity_and_explicit_choice(self):
        text = 'Name,Email,Student email\nJon,j@example.org,s@example.org\n'
        with self.assertRaises(ValueError):
            self.read(text)
        self.cfg['R']['mapping'] = {'email': 'Student email'}
        self.assertEqual(self.read(text)['rows'][0]['email'], 's@example.org')
        with self.assertRaises(ValueError):
            self.read(text.replace('Student email', 'Personal'))
        self.cfg['R']['mapping'] = {'email': ''}
        self.assertEqual(self.read(text)['rows'][0]['email'], '')

    def test_invalid_tables(self):
        for text in ('', 'Name,Name\n', 'Name,,ID\n', 'ID\n001\n',
                     'Name,ID\nJon,001,extra\n', 'Name\nJon\x00\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.read(text)
        self.assertEqual(self.read('Name,ID\n')['rows'], [])

    def test_excel_sheet_choice_text_ids_and_preservation(self):
        wb = Workbook()
        ws = wb.create_sheet('Scans')
        ws.append(['Event 1'])
        ws.append(['Full name', 'Participant ID', 'Organisation'])
        ws.append(['Lia', '001', 'Alpha'])
        ws.append([])
        ws.append(['Leo', 1, 'Beta'])
        ws['B5'].number_format = '000'
        wb.save(self.xlsx)
        wb.close()
        before = self.xlsx.read_bytes()
        self.cfg['A'] = {'header_row': 2}
        with self.assertRaises(ValueError):
            lc.load_source(self.xlsx, 'A', self.cfg)
        self.cfg['A']['sheet'] = 'Scans'
        data = lc.load_source(self.xlsx, 'A', self.cfg)
        a, b = data['rows']
        self.assertEqual((data['sheet'], data['header_row']), ('Scans', 2))
        self.assertEqual((a['key'], a['id'], a['issues']), ('A3', '001', []))
        self.assertEqual((b['key'], b['id']), ('A5', '1'))
        self.assertIn(('id', 'Warning', '1'), [i[:3] for i in b['issues']])
        self.assertEqual(before, self.xlsx.read_bytes())

    def test_excel_formulas_and_error_cells_stop_import(self):
        for value in ('=1+1', '#DIV/0!'):
            wb = Workbook()
            wb.active.append(['Name', 'ID'])
            wb.active.append(['Lia', value])
            wb.save(self.xlsx)
            wb.close()
            with self.subTest(value=value), self.assertRaises(ValueError):
                lc.load_source(self.xlsx, 'A', self.cfg)

    def test_id_and_email_rules(self):
        self.assertTrue(lc.valid_email('  x+y@dept.example.org '))
        for email in ('', 'jas@gmail', 'a..b@example.org', 'a@x..org', 'a@-bad.org'):
            self.assertFalse(lc.valid_email(email), email)
        self.assertTrue(lc.valid_id('001', 'digits:3'))
        self.assertTrue(lc.valid_id('X10', 'alnum:3'))
        self.assertFalse(lc.valid_id('1', 'digits:3'))
        self.assertFalse(lc.valid_id('', 'any'))
        for rule in ('digits:0', 'digits:129', '.*'):
            with self.assertRaises(ValueError):
                lc.valid_id('001', rule)


if __name__ == '__main__':
    unittest.main()
