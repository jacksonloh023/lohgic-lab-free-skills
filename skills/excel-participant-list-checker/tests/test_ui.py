"""Check navigation, review controls and visual encodings in saved reports."""
import json
import sys
import unittest
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'scripts'))
import listcheck as lc


class WorkbookPresentation(unittest.TestCase):
    def setUp(self):
        config = json.loads((HERE/'workshop.json').read_text(encoding='utf8'))
        self.data, saved = lc.prepare(HERE/'registration.csv', HERE/'attendance.csv', config)
        lc.reconcile(self.data, saved)

    def reopen(self):
        buffer = BytesIO()
        report = lc.build_report(self.data)
        report.save(buffer)
        report.close()
        buffer.seek(0)
        loaded = load_workbook(buffer)
        self.addCleanup(loaded.close)
        return loaded

    def test_internal_navigation_and_inputs(self):
        wb = self.reopen()
        home = wb['Dashboard']
        links = {c.hyperlink.location for row in home for c in row if c.hyperlink}
        self.assertEqual(links, {f"'{name}'!A1" for name in wb.sheetnames[1:]})
        for ws in wb.worksheets[1:]:
            self.assertFalse(ws.sheet_view.showGridLines)
            self.assertEqual(ws['A2'].hyperlink.location, "'Dashboard'!A1")
        review = wb['Manual Review']
        self.assertEqual(review.freeze_panes, 'D5')
        self.assertEqual(review['C5'].fill.fgColor, wb['Settings']['B6'].fill.fgColor)
        self.assertEqual(review['C5'].fill.fgColor, review['D5'].fill.fgColor)
        self.assertTrue(any('C5' in rule.sqref for rule in review.conditional_formatting))

    def test_proportional_strip_and_empty_denominator(self):
        home = self.reopen()['Dashboard']
        self.assertEqual(home['A5'].number_format, '0.00%')
        self.assertGreater(home['A5'].font.sz, home['C5'].font.sz)
        self.assertTrue(any(cell.fill.fill_type == 'linear' for cell in home[14]))
        self.data['R']['rows'] = []
        lc.reconcile(self.data, {})
        empty = self.reopen()['Dashboard']
        self.assertEqual(empty['A5'].value, '—')
        self.assertEqual(empty['H10'].value, 0)
        self.assertEqual(len({c.fill.fgColor.rgb for c in empty[14]}), 1)


if __name__ == '__main__':
    unittest.main()
