"""Regression and acceptance tests. No downloads or participant data needed."""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from openpyxl import load_workbook, Workbook

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'scripts'))
import listcheck as lc


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.r, self.a = self.d/'r.csv', self.d/'a.csv'
        self.cfg = {'event': 'Test session', 'required': ['name']}

    def source(self, regs, scans):
        for p, body in ((self.r, regs), (self.a, scans)):
            p.write_text('ID,Name,Email,Organisation\n'+body, encoding='utf-8')

    def workshop(self):
        self.r.write_bytes((HERE/'registration.csv').read_bytes())
        self.a.write_bytes((HERE/'attendance.csv').read_bytes())
        self.cfg = json.loads((HERE/'workshop.json').read_text(encoding='utf-8'))

    def process(self, reviewed=None):
        d, saved = lc.prepare(self.r, self.a, None if reviewed else self.cfg, reviewed)
        return lc.reconcile(d, saved)

    def edit(self, data, values, name='first.xlsx'):
        p = self.d/name
        lc.write_report(data, p)
        wb = load_workbook(p)
        w = wb['Manual Review']
        for i in range(5, w.max_row+1):
            key = w[f'E{i}'].value, w[f'H{i}'].value
            if key in values:
                w[f'C{i}'], w[f'D{i}'] = values[key], 'Checked with organiser'
        wb.save(p)
        wb.close()
        return p

    def test_workshop_and_replayed_decisions(self):
        self.workshop()
        original = self.r.read_bytes(), self.a.read_bytes()
        data = self.process()
        self.assertEqual(data['stats'], dict(reg=7,att=6,matched=3,pending_r=3,pending_a=2,
            missing=1,walkins=1,dup_r=0,dup_a=0,issues=1,cases=2,people=4,rate=3/7))
        self.assertEqual({x['kind'] for x in data['review']}, {'Pair','Duplicate'})
        report = self.edit(data, {('R3','A3'):'Same person',('R5','R6'):'Confirm duplicate'})
        final = self.process(report)
        self.assertEqual(final['stats'], dict(reg=7,att=6,matched=5,pending_r=0,pending_a=0,
            missing=1,walkins=1,dup_r=1,dup_a=0,issues=1,cases=0,people=6,rate=5/6))
        p = self.d/'final.xlsx'
        lc.write_report(final, p)
        rerun = self.process(p)
        self.assertEqual(rerun['stats'], final['stats'])
        self.assertEqual([x['token'] for x in rerun['review']], [x['token'] for x in data['review']])
        self.assertTrue(all(x['note'] == 'Checked with organiser' for x in rerun['review']))
        self.assertFalse(rerun['warnings'])
        self.assertEqual((self.r.read_bytes(), self.a.read_bytes()), original)

    def test_changed_record_reopens_only_affected_case(self):
        self.workshop()
        p = self.edit(self.process(), {('R3','A3'):'Same person',('R5','R6'):'Confirm duplicate'})
        self.a.write_text(self.a.read_text(encoding='utf8').replace('Nur Aishah','Elise Martin'), encoding='utf8')
        new = self.process(p)
        self.assertEqual((new['stats']['cases'],new['stats']['matched'],new['stats']['dup_r']), (1,4,1))
        self.assertEqual({x['decision'] for x in new['review']}, {'Confirm duplicate','Pending'})
        self.assertTrue(new['warnings'])

    def test_repeated_scan_does_not_inflate_headcount(self):
        self.source('007,Maya,,X','007,Maya,,X\n007,Maya,,X')
        d = self.process()
        self.assertEqual((d['stats']['cases'], d['stats']['people']), (1,0))
        self.assertEqual(len(d['duplicates']), 2)
        p = self.edit(d,{('A2','A3'):'Confirm duplicate'})
        s = self.process(p)['stats']
        self.assertEqual((s['rate'], s['dup_a'], s['people'], s['att']), (1,1,1,2))

    def test_same_name_and_different_ids_are_never_automatic(self):
        self.source('001,An Li,an@example.org,Y','1,An Li,an@example.org,Y')
        d = self.process()
        self.assertEqual(d['stats']['matched'],0)
        self.assertIn('IDs differ',d['review'][0]['reason'])
        p = self.edit(d,{('R2','A2'):'Different people'})
        s = self.process(p)['stats']
        self.assertEqual((s['missing'],s['walkins'],s['cases']), (1,1,0))

    def test_email_fallback_and_invalid_email_warning(self):
        self.source('A9,Tim,t@example.org,Uni\n12,Bao,bad@com,Lab',
                    ',  TIM  ,T@EXAMPLE.ORG,uni\n12,Bao,,Lab')
        d = self.process()
        self.assertEqual([x['method'] for x in d['comparison']], ['Email','ID'])
        self.assertEqual(d['stats']['issues'], 1)

    def test_shared_email_keep_both_then_choose(self):
        self.source('1,Hana,family@example.org,L\n2,John,family@example.org,L',
                    ',Hana,family@example.org,L')
        d = self.process()
        self.assertEqual(d['stats']['matched'],0)
        p = self.edit(d, {('R2','R3'):'Keep both'})
        second = self.process(p)
        self.assertEqual(len([x for x in second['review'] if x['kind']=='Pair']),2)
        q = self.edit(second,{('R2','A2'):'Same person'},'second.xlsx')
        s = self.process(q)['stats']
        self.assertEqual((s['matched'],s['missing'],s['dup_r'],s['cases']), (1,1,0,0))

    def test_reject_two_positive_matches(self):
        self.source('1,Ali,,U\n2,Ali,,U',',Ali,,U')
        p = self.edit(self.process(), {('R2','R3'):'Keep both'})
        q = self.edit(self.process(p), {('R2','A2'):'Same person',('R3','A2'):'Same person'}, 'twice.xlsx')
        with self.assertRaisesRegex(ValueError,'more than one match'):
            self.process(q)

    def test_blank_fields_do_not_match(self):
        self.source(',,,Campus',',,,Campus')
        d = self.process()
        self.assertEqual((d['stats']['matched'],d['stats']['cases'],d['stats']['issues']), (0,2,2))
        self.assertTrue(all(x['kind']=='Incomplete' for x in d['review']))

    def test_name_order_and_threshold(self):
        self.source('123,Lim Mei Ling,,U',',Mei Ling Lim,,U')
        d = self.process()
        self.assertEqual(d['review'][0]['score'], 100)
        self.assertEqual(d['stats']['matched'],0)
        self.source('1,Nur Aisyah,,U','2,Nur Aishah,,U')
        self.assertEqual(self.process()['stats']['cases'],1)
        self.cfg['threshold'] = 95
        self.assertEqual(self.process()['stats']['cases'],0)

    def test_no_registrations_and_no_scans(self):
        self.source('','3,Joy,,Lab')
        self.assertIsNone(self.process()['stats']['rate'])
        self.source('3,Joy,,Lab','')
        self.assertEqual(self.process()['stats']['rate'],0)
        self.source('','')
        with self.assertRaises(ValueError):
            self.process()

    def test_invalid_review_and_threshold(self):
        self.workshop()
        p = self.edit(self.process(), {('R5','R6'):'Same person'})
        with self.assertRaisesRegex(ValueError,'invalid choice'):
            self.process(p)
        self.cfg['threshold'] = 101
        with self.assertRaises(ValueError):
            self.process()

    def test_editable_settings_and_readonly_evidence(self):
        self.workshop()
        p = self.edit(self.process(), {})
        book = load_workbook(p)
        book['Settings']['B6'] = 'name,email,id'
        book['Settings']['B7'] = 'digits:4'
        book['Settings']['B8'] = 93
        book.save(p)
        d = self.process(p)
        self.assertEqual(d['cfg']['required'], ['name','email','id'])
        self.assertEqual(d['cfg']['threshold'], 93)
        self.assertEqual(d['stats']['issues'], 15)
        book['Manual Review']['F5'] = 'Edited name'
        book.save(p)
        book.close()
        with self.assertRaisesRegex(ValueError,'evidence edited'):
            self.process(p)

    def test_excel_and_csv_end_to_end(self):
        self.source('', '001,NUR HANI,,A')
        self.r = self.d/'registration.xlsx'
        wb = Workbook()
        wb.active.append(['No. Matrik','Nama Penuh','Syarikat'])
        wb.active.append(['001',' Nur   Hani ','A'])
        wb.save(self.r)
        wb.close()
        before = self.r.read_bytes()
        d = self.process()
        self.assertEqual(d['stats']['matched'],1)
        p = self.d/'out.xlsx'
        lc.write_report(d,p)
        self.assertEqual(self.r.read_bytes(),before)
        self.assertEqual(self.process(p)['stats'],d['stats'])

    def test_report_quality_and_literal_text(self):
        self.workshop()
        self.r.write_text(self.r.read_text(encoding='utf8').replace('East Campus','=2+2'),encoding='utf8')
        p = self.d/'sample.xlsx'
        d = self.process()
        lc.write_report(d,p)
        wb = load_workbook(p, data_only=False)
        self.assertEqual(wb.sheetnames,['Dashboard','Registration','Attendance','Comparison',
                                        'Duplicates','Data Issues','Manual Review','Settings'])
        self.assertEqual(wb.active.title, 'Dashboard')
        self.assertEqual(wb['Registration']['E5'].value, '001')
        self.assertEqual(wb['Registration']['H7'].value, '=2+2')
        self.assertTrue(all(c.data_type not in ('f','e') for ws in wb for row in ws for c in row))
        for w in wb.worksheets[1:7]:
            self.assertTrue(w.auto_filter.ref and w.freeze_panes)
        self.assertTrue(wb['Manual Review'].column_dimensions['Q'].hidden)
        dv = wb['Manual Review'].data_validations.dataValidation[0]
        self.assertEqual(dv.type,'list')
        self.assertIn('C5',dv.cells)
        self.assertEqual(wb['Dashboard']['C5'].value, 3)
        wb.close()
        with ZipFile(p) as archive:
            self.assertFalse(any('vbaproject' in k.lower() or 'externalLinks' in k
                                 for k in archive.namelist()))
        before = p.read_bytes()
        with self.assertRaises(ValueError):
            lc.write_report(d,p)
        self.assertEqual(p.read_bytes(),before)


if __name__ == '__main__':
    unittest.main()
