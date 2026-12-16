"""No device, model or browser needed. All fixtures are hand written."""
import unittest

from jetson.typing89 import replay, snapshot, suffix


class LabTests(unittest.TestCase):
    def test_all_edits(self):
        for lead, start, keys, phrase, pause in [
                *((suffix.LEAD, *row) for row in suffix.EDITS), *suffix.FRESH]:
            text = lead+start
            for key in keys:
                text = text[:-1] if key == '\b' else text+key
            self.assertTrue(text.endswith(phrase+'.'))
            self.assertIn(pause, (100,350,750))
        self.assertEqual(suffix.EDITS[1][1].count('\b'), 8)

    def test_visible_text_only(self):
        stream = replay.Visible('kite')
        stream.write('  GA1A  ')
        self.assertIsNone(stream.first)
        for part in ('<s', 'vg>', 'ki', 'te'):
            stream.write(part)
        self.assertLessEqual(stream.first, stream.svg)
        self.assertLessEqual(stream.svg, stream.object_at)

    def test_snapshot_binds_edits_to_original(self):
        proposal = '<<<\nred\n===\nblue\n>>>\n<<<\nblue\n===\nyellow\n>>>'
        self.assertEqual(snapshot.change('red and blue',proposal), ('blue and yellow',5))
        for source in ('red','red blue blue','red red blue'):
            with self.assertRaises(ValueError):
                snapshot.change(source,proposal)
        for bad in ('REDRAW', proposal+'!!!', proposal.replace('blue\n===','red and blue\n===')):
            with self.assertRaises(ValueError):
                snapshot.change('red and blue',bad)

    def test_title_only_does_not_change_drawing(self):
        source = snapshot.FIXTURE
        old = snapshot.drawing(source, 'light')
        self.assertTrue(old)
        updated = source.replace('a light','a light blue balloon')
        self.assertEqual(snapshot.drawing(updated,'light blue balloon'), old)
        self.assertIsNone(snapshot.drawing(updated,'light'))
        self.assertIsNone(snapshot.drawing(source.replace('</svg>', '<script/></svg>'), 'light'))
        self.assertIsNone(snapshot.drawing(source[:-6], 'light'))

    def test_stale_scene(self):
        markup = '<svg><title>A boy holding a light at night</title></svg>'
        self.assertTrue(suffix.check(markup,'during the day')['stale'])
        self.assertFalse(suffix.check(markup,'at night')['stale'])
        self.assertFalse(suffix.check(markup,'light blue balloon')['title'])
