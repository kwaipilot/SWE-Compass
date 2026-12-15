import tempfile
import unittest
from pathlib import Path

from swecompass.evaluators.unit_test_generation import unit_test as ut


class CoveragePaths(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cov = self.root / 'coverage'
        self.cov.mkdir()

    def index(self, rows):
        html = ''.join(
            f'<tr><td class="name left"><a href="{link}">{name}</a></td></tr>'
            for name, link in rows
        )
        (self.cov / 'index.html').write_text(f'<table>{html}</table>', encoding='utf8')

    def test_same_name_different_coverage(self):
        rows = [(r'left\utils.py', 'z_123_utils_py.html'),
                ('right/utils.py', 'z_456_utils_py.html')]
        self.index(rows)
        for (_, link), state in zip(rows, ['run', 'mis']):
            (self.cov / link).write_text(
                f'<main id="source"><p class="{state}"><span class="n">'
                '<a id="t2">2</a></span></p></main>', encoding='utf8')
        patch = ''.join(
            f'--- a/{p}/utils.py\n+++ b/{p}/utils.py\n@@ -2 +2 @@\n-old\n+new\n'
            for p in ['left', 'right']
        )
        (self.root / 'code.patch').write_text(patch, encoding='utf8')
        result = ut.calculate_patch_coverage(str(self.root))
        self.assertEqual(result['overall']['line_coverage']['percentage'], 50)
        self.assertEqual(result['files']['left/utils.py']['uncovered_lines'], [])
        self.assertEqual(result['files']['right/utils.py']['uncovered_lines'], [2])

    def test_ambiguous_or_missing_entry_is_not_guessed(self):
        for link in ['z_a_utils_py.html', 'z_b_utils_py.html']:
            (self.cov / link).touch()
        self.index([('a/utils.py', 'z_a_utils_py.html'), ('a/utils.py', 'z_b_utils_py.html'),
                    ('b/utils.py', 'missing.html')])
        for source in ('a/utils.py', 'b/utils.py', 'c/utils.py'):
            with self.subTest(source=source), self.assertLogs(level='WARNING'):
                self.assertIsNone(ut._find_coverage_html(self.cov, source))

    def test_no_index_keeps_exact_legacy_paths_only(self):
        report = self.cov / 'lib_utils_py.html'
        report.touch()
        self.assertEqual(ut._find_coverage_html(self.cov, 'lib/utils.py'), str(report))
        with self.assertLogs(level='WARNING'):
            self.assertIsNone(ut._find_coverage_html(self.cov, 'other/utils.py'))

    def test_c8_lookup_is_unchanged(self):
        self.index([('pkg/utils.py', 'z_456_utils_py.html')])
        report = self.cov / 'src' / 'utils.js.html'
        report.parent.mkdir()
        report.touch()
        self.assertEqual(Path(ut._find_coverage_html(self.cov, 'src/utils.js')), report)
