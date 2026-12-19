"""Single-file workstation proposals. Only the user chooses the destination."""
from pathlib import Path
import re

from ga1a_os import terminal
from ga1a_os.workspace import _TEXT

_TYPES = dict({ext: ext for ext in _TEXT}, python='py', javascript='js', typescript='ts', markdown='md',
              stylesheet='css', webpage='html')
_START = re.compile(r'^(?:(?:can|could|would) you )?(?:please )?(?:create|write|generate|build|make|save)\s+'
                    r'(?:me )?(?:(?:a|an|the) )?(?:new )?', re.I)
_NAME = re.compile(r'(?<![\w./-])([^\s`"\'<>]+\.([a-z0-9]+))(?=[\s,.`"\'!?]|$)', re.I)


def target(question):
    """Recognise requests for a new file without inspecting the checkout."""
    match = _START.match(question)
    if not match or re.search(r"\b(?:don't|don’t|do not|never|without) (?:save|write|create|make)\b|\bread.only\b",
                              question, re.I):
        return None
    body = question[match.end():]
    # “Make index.html blue” is an edit. Preserve named-file editing.
    if re.search(r'\bmake\s+$', question[:match.end()], re.I) and _NAME.match(body):
        return None
    kind = re.match(r'(\w+)\s+(?:file|page|script|document|program)\b', body, re.I)
    ext = _TYPES.get(kind[1].lower()) if kind else None
    for name in _NAME.finditer(body):
        if name[2].lower() in _TEXT and (not body[:name.start()].strip(' `"\'') or
                re.search(r'\b(?:called|named|as|file|save (?:it )?to)\s*[`"\']?$', body[:name.start()], re.I)):
            return name[1]
    if not ext:
        return None
    subject = re.match(r'\s+(?:of|for|about|showing|with)\s+(?:(?:a|an|the) )?([a-z][a-z0-9_-]*)',
                       body[kind.end():], re.I)
    stem = subject[1].lower() if subject else {
        'html': 'index', 'css': 'styles', 'js': 'script', 'py': 'main'
    }.get(ext, 'new-file')
    return stem + '.' + ext


def prompt(name, task):
    return (f'Produce one complete {Path(name).suffix} file. The workstation handles saving after review. '
            'Return only the entire file in one fenced code block. No explanations, omissions or placeholders. '
            'For HTML include <html> through </html>, inline CSS and scripts, and a working animation if requested. '
            'Prefer self-contained code that works offline.\nRequest: ' + task)


def contents(name, reply):
    if not reply or not reply.strip():
        raise ValueError('No complete reply to save.')
    if name.lower().endswith(('.html', '.htm')):
        page = terminal.html_page(reply)
        if not page:
            raise ValueError('Expected one complete HTML page ending in </html>.')
        return page
    fences = list(re.finditer(r'(?m)^ *```([^\n]*)$', reply))
    if fences:
        if len(fences) != 2 or fences[1][1].strip():
            raise ValueError('Expected one complete code block.')
        reply = reply[fences[0].end()+1:fences[1].start()]
    if not reply.strip():
        raise ValueError('Empty file proposal.')
    return reply if reply.endswith('\n') else reply + '\n'
