"""Handwritten contract checks for the static grader."""
from collections import Counter
import unittest

from quality.design48.cases import CASES, grade


GOOD = {
    'roster': 'A,C', 'quiet': 'NONE', 'publish': 'B,D', 'bids': 'NONE',
    'parcel': 'B,D', 'tabs': 'A,C',
    'voucher': 'Code ready for {name} | Send code',
    'queue': 'No overdue tasks | Clear filters',
    'payment': 'Payment {ref} pending verification | Check status',
    'archive': 'Archived {topic} | Restore to inbox',
    'quota': 'Storage full | Manage files',
    'split': 'Added {added}, skipped {bad} | View errors',
    'clear': """<button type='button' data-action="clear" id="clear-q" aria-controls="matches">Clear filters</button>""",
    'label': '<label for="mail-7" class="field-name">Contact email</label>',
    'download': '<a id="export" href="/reports?year=26&amp;format=csv" download="sales.csv">Download sales</a>',
    'disclose': '<button type="button" aria-expanded="false" aria-controls="extras" data-key="more">More options</button>',
    'crumb': '<a href="/shop" aria-current="page" class="trail">Tea &amp; Coffee</a>',
    'choice': '<option data-zone="south" value="NZ">New Zealand</option>',
}
BY_ID = {case['id']: case for case in CASES}


class Contracts(unittest.TestCase):
    def test_balance(self):
        self.assertEqual(len(CASES), 18)
        self.assertEqual(set(GOOD), set(BY_ID))
        self.assertEqual(Counter((c['split'], c['skill']) for c in CASES),
                         {(s, k): 3 for s in ('dev', 'confirm')
                          for k in ('frontend', 'design-critique', 'ux-writing')})

    def test_examples(self):
        for name, value in GOOD.items():
            case = BY_ID[name]
            with self.subTest(name=name):
                self.assertEqual(grade(case, value), [])
                self.assertEqual(grade(case, '```\n'+value+'\n```'), ['format'])
                self.assertEqual(grade(case, ''), ['format'])

    def test_triage(self):
        self.assertEqual(grade(BY_ID['quiet'], 'A'), ['unsupported'])
        self.assertEqual(grade(BY_ID['roster'], 'D'), ['unsupported', 'missed'])
        self.assertEqual(grade(BY_ID['roster'], 'NONE'), ['missed'])
        for text in ['a,c', 'A, C', 'C,A', 'A,A,C']:
            self.assertEqual(grade(BY_ID['roster'], text), ['format'])

    def test_copy(self):
        self.assertEqual(grade(BY_ID['split'], GOOD['split'].replace('{added}', '5')), ['status'])
        self.assertEqual(grade(BY_ID['queue'], 'No overdue tasks | Create task'), ['action'])
        self.assertEqual(grade(BY_ID['queue'], 'No overdue tasks|Clear filters'), ['format'])

    def test_html(self):
        for name, source, target, label in [
            ('crumb', '&amp;', '&', 'text'),
            ('label', 'mail-7', 'contact', 'attributes'),
            ('clear', 'type=', 'type="submit" type=', 'attributes'),
            ('download', '&amp;', '&', 'attributes'),
            ('choice', 'option', 'div', 'tag'),
            ('disclose', 'false', 'true', 'attributes'),
            ('disclose', 'More options', '<span>More options</span>', 'format')
        ]:
            self.assertEqual(grade(BY_ID[name], GOOD[name].replace(source,target)), [label])
