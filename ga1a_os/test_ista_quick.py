"""Prompt selection for implicit, thinking-off ISTA chat."""
import unittest

from ga1a_os import ista_harness as ista


class QuickTurns(unittest.TestCase):
    def test_short_answers_preserve_the_request(self):
        for question in (
                "Which is earlier, 07:10 or 11:32? HH:MM only.",
                "What is 12 times 5? Just the number.",
                "Return only the last two letters of 'Forest'.",
                "Count the r letters in 'current'. Answer with a single digit.",
                "Translate 'sleep well' to French. Only the translation.",
                "Choose the warmer colour. Red or blue? One word."):
            with self.subTest(question=question):
                message, repair = ista.quick_turn(question)
                self.assertFalse(repair)
                original, cue = message.split('\n\n')
                self.assertEqual(original, question)
                self.assertIn('plain text', cue)
                self.assertLess(len(cue), 100)
                self.assertNotIn(cue, ista.ista_message(question))

    def test_brief_reply_keeps_the_requested_length(self):
        for question in ("Briefly explain how a compass works.",
                         "Draft an invitation under 15 words.",
                         "Give me a travel tip in one short sentence."):
            with self.subTest(question=question):
                message, repair = ista.quick_turn(question)
                self.assertFalse(repair)
                self.assertTrue(message.startswith(question + '\n\n'))
                self.assertIn('briefly', message[len(question):])
                self.assertNotIn('plain text', message[len(question):])

    def test_no_extra_instruction_for_unrelated_or_structured_requests(self):
        for question in ("Hello", "Is this read only?", "Review 'Answer with one word.'",
                         'Why does the phrase "Just the number" sound blunt?',
                         "Explain in depth how one letter changes this meaning.",
                         "Please return only a Markdown table.",
                         "Return only a JSON array of three colours.",
                         "Write a Python function. def name(x): pass",
                         "Build a page with a sticky menu. HTML only.",
                         "/plain Return only the last two characters of AC123.",
                         "/math What is 4 plus 9? Just the number.",
                         "Read this list.\n" + "item\n" * 500 + "Return only its length.",
                         "Read " + "X" * 600 + ". One word."):
            with self.subTest(question=question):
                self.assertEqual(ista.quick_turn(question), (ista.ista_message(question), False))

    def test_signature_keeps_guidance_but_cannot_trigger_a_thinking_repair(self):
        question = "Implement a Python function. def add(a,b): return 0"
        original, repair = ista.ista_turn(question)
        self.assertTrue(repair)
        self.assertEqual(ista.quick_turn(question), (original, False))
