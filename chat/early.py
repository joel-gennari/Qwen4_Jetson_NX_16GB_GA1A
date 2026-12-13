"""Volatile, single-use answer for an explicitly proposed interpretation."""
import threading

import clarification


def inspect(messages, post):
    """Use the same limits and parser as Check task, with one extra field on Ask."""
    def propose(endpoint, payload):
        last = payload['messages'][-1]
        prompt = last['content']
        # Change only our own suffix, never examples or code in the user message.
        original = prompt.removesuffix(clarification.INSTRUCTION)
        instruction = clarification.INSTRUCTION.replace(
            'Never choose between unresolved alternatives.',
            'For a missing decision, propose the single most likely rule for user confirmation. '
            'Never present it as decided.').replace(
            'Ask: one focused question if a decision is needed, otherwise NONE',
            'Ask: NONE if clear, otherwise a focused question followed on the same line by '
            '| Assume: and one complete proposed rule. Example: Ask: Which total? | Assume: Use the net total.')
        last['content'] = original + instruction
        return post(endpoint, payload)

    result = clarification.inspect(messages, propose)
    question, marker, rule = result['ask'].partition('| Assume:')
    if marker and question.strip() and rule.strip() and len(rule) <= 300 and '|' not in rule:
        result.update(ask=question.strip(), assumption=rule.strip())
    return result


class Draft:
    def __init__(self, ticket, rule):
        self.ticket = ticket
        self.rule = rule
        self.cancelled = threading.Event()
        self.started = False
        self.result = None

    def discard(self):
        self.cancelled.set()
        self.result = None
