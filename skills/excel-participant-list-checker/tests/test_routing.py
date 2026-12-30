"""Capability decisions and the participant-free probe. Run with unittest."""
import io
import json
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import listcheck as lc


class RoutingTests(unittest.TestCase):
    def test_auto_and_overrides(self):
        for ready, options, expected in (
            (True, dict(excel_available=True), 'full'),
            (True, dict(files=False, excel_available=True), 'excel'),
            (False, dict(excel_available=True), 'excel'),
            (False, dict(files=False), 'needs_input'),
            (False, dict(rows=12), 'needs_input'),
            (True, dict(pasted=True, excel_available=True, rows=50), 'chat'),
            (True, dict(pasted=True), 'needs_input'),
            (True, dict(pasted=True, rows=51), 'blocked'),
            (True, dict(pasted=True, rows=51, excel_available=True), 'excel'),
            (False, dict(pasted=True, rows=1), 'chat'),
            (True, dict(mode='chat', rows=45), 'needs_input'),
            (True, dict(mode='chat', pasted=True, rows=51), 'blocked'),
            (True, dict(mode='excel'), 'blocked'),
            (True, dict(mode='excel', excel_available=True), 'excel'),
            (False, dict(mode='full', excel_available=True), 'blocked'),
            (True, dict(review_needed=True, rows=1000), 'full'),
            (True, dict(review_needed=True, mode='excel', excel_available=True), 'blocked'),
            (False, dict(review_needed=True, excel_available=True), 'blocked'),
            (True, dict(review_needed=True, files=False, pasted=True, rows=1), 'blocked'),
            (True, dict(rows=1001, excel_available=True), 'blocked'),
        ):
            with self.subTest(options=options):
                result = lc.select_mode(ready, **options)
                self.assertEqual(result['mode'] or result['status'], expected)
                self.assertEqual(result['status'] == 'ready', bool(result['mode']))
        with self.assertRaises(ValueError):
            lc.select_mode(True, rows=-1)

    def test_probe_does_not_access_participants(self):
        stdout = io.StringIO()
        with patch.object(sys, 'argv', ['lc', '--probe', '--no-files', '--pasted', '--rows', '12']), \
             patch.object(lc, 'prepare') as prepare, redirect_stdout(stdout):
            self.assertEqual(lc.main(), 0)
            prepare.assert_not_called()
        info = json.loads(stdout.getvalue())
        self.assertEqual(info['mode'], 'chat')
        self.assertEqual(info['full_ready'], info['smoke_test'] == 'passed')
        self.assertEqual(set(info['dependencies']), set(lc._REQUIRES))

    def test_import_and_version_failures(self):
        for version in ('0.0.1', '99.0.0', 'unknown'):
            with patch.object(lc, 'import_module', return_value=SimpleNamespace(__version__=version)):
                self.assertGreaterEqual(len(lc._runtime()[2]), len(lc._REQUIRES))
        with patch.object(lc, 'import_module', side_effect=ImportError):
            _, versions, issues = lc._runtime()
        self.assertFalse(any(versions.values()))
        with patch.object(lc, '_ISSUES', issues), patch.object(lc, '_smoke') as smoke:
            self.assertEqual(lc.probe(excel_available=True)['mode'], 'excel')
            with patch.object(sys, 'argv', ['lc', 'r.csv', 'a.csv', '--inspect']), \
                 patch.object(lc, 'prepare') as prepare, redirect_stderr(io.StringIO()) as error:
                self.assertEqual(lc.main(), 2)
                prepare.assert_not_called()
                self.assertIn('--probe', error.getvalue())
            smoke.assert_not_called()

    def test_broken_smoke_test(self):
        with patch.object(lc, '_ISSUES', []), patch.object(lc, '_smoke', side_effect=RuntimeError):
            result = lc.probe(review_needed=True)
        self.assertEqual((result['smoke_test'], result['status']), ('failed', 'blocked'))
        self.assertFalse(result['full_ready'])


if __name__ == '__main__':
    unittest.main()
