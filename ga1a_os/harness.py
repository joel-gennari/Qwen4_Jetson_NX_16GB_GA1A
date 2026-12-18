"""Original Qwen4 workstation harness and explicit prompt commands."""

from chat import specialists


NAME = 'Qwen4'
ALIASES = {'code': 'algorithm', 'coding': 'algorithm'}
NAMES = specialists.COMMANDS.keys() | ALIASES.keys()
HELP = """  Start a message with one prompt and a space. It lasts for one turn.
  /code  /algorithm  /math  /exact-text  /constraints
  /frontend  /design-critique  /ux-writing  /plain
  Try /math What is 15% of 240?   or   /code Write a Python palindrome test."""


def command(text):
    match = specialists.PREFIX.match(text)
    if match and match[1].casefold() in NAMES:
        return '/' + match[1]
    return ''


def split(text):
    text = text.lstrip()
    prefix = command(text)
    return prefix, text[len(prefix):].lstrip() if prefix else text


def guidance(prefix, task):
    if not prefix:
        return ''
    name = prefix[1:].casefold()
    profile = specialists.select('/'+ALIASES.get(name, name)+' '+task)
    # The live gateway accepts regular text only. An opening bracket also
    # suppresses automatic re-selection, including for an explicit /plain.
    return '[' + (profile['guidance'] if profile else 'User request') + ']\n\n'


def message(text):
    prefix, task = split(text)
    return guidance(prefix, task) + task if prefix else text
