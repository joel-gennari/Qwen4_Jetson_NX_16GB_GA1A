"""Offline, stateless request views. The calling client owns the full transcript.

Pass complete text messages ending in the current user request. Use the same
view for planning and answering, after checking the original client envelope.
Never use a view to restore a session, authorise tools or commit an action.
"""
from copy import deepcopy
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class PushIntent:
    """An inert record for comparing intended and observed Git state offline."""
    branch: str
    destination: str
    commits: tuple


def matches_push(saved, current):
    """Require exactly the same destination, branch and ordered commits."""
    return (isinstance(saved, PushIntent) and saved == current and
            type(saved.commits) is tuple and bool(saved.commits) and
            all(isinstance(value, str) and value.strip()
                for value in (saved.branch, saved.destination, *saved.commits)) and
            len(set(saved.commits)) == len(saved.commits))


@dataclass(frozen=True)
class View:
    messages: list
    indices: tuple
    route: str
    reason: str

    def retains(self, index, excerpt):
        """Require fresh evidence at its original user index in this view."""
        if (self.reason not in ('selected', 'unchanged') or type(index) is not int
                or index not in self.indices or not isinstance(excerpt,str) or not excerpt.strip()):
            return False
        message = self.messages[self.indices.index(index)]
        if message['role'] != 'user':
            return False
        content = message['content']
        if isinstance(content,str):
            return excerpt in content
        return any(excerpt in item['text'] for item in content)


def _text(message):
    content = message['content']
    if isinstance(content,str):
        return content
    if (isinstance(content,list) and all(isinstance(item,dict) and item.get('type')=='text'
                                         and isinstance(item.get('text'),str) for item in content)):
        return '\n'.join(item['text'] for item in content)
    return ''


# An arithmetic shortcut has to consume the entire question, including its
# operands. A symbolic variable, reference or formatting suffix needs history.
_ARITHMETIC = re.compile(
    r'(?:what is\s+|calculate\s+)?-?\d{1,20}\s*[-+*/×÷]\s*-?\d{1,20}\s*\??', re.I)
_SIDE = re.compile(r'(?:unrelated|separate|side) question:\s*(\S.*)', re.I|re.S)
_RETURN = re.compile(r'back to (?:the )?(main task|side question):\s*\S', re.I)
_CONTINUE = re.compile(r'(?:explain that again[.?]?|follow-up:\s*\S.*)', re.I|re.S)
_DEPENDENT = re.compile(
    r'\b(?:this|these|that|those|previous|above|earlier|again|same|prior|before|'
    r'it|them|the (?:two |other )?(?:files?|functions?|project|code|rules?|branch|task|answer)|'
    r'our|my|your|as discussed)\b', re.I)
# Preserve shared instructions wherever they occur, including in long prompts.
# Caller-supplied pins cover known decisions that lack a textual signal.
_SHARED = re.compile(
    r'\b(?:always|never|henceforth|from now on|going forward|for (?:all|every|the rest)|'
    r'(?:all|every|future|subsequent) (?:my |your )?(?:answers?|replies|responses?|questions?|turns?)|'
    r'(?:confirmed |shared |global )?(?:rules?|constraints?|instructions?)\s*:|'
    r'hex(?:adecimal)?|base\s*16|roman numerals?|'
    r'(?:answers?|replies|responses?) (?:in|using|must|should))(?:\b|(?<=:))', re.I)
_ACTION = re.compile(r'^\s*(?:please\s+)?(?:push|merge|commit|deploy|approve|delete|run|execute)\b', re.I)
_TOOL = re.compile(r'\[[^\]\n]+\]\s*Result:|</?(?:read_file|write_to_file|execute_command|'
                   r'attempt_completion|replace_in_file|use_mcp_tool|list_files)\b', re.I)
_BOUNDARY = re.compile(r'</?(?:task|environment_details|user_message|answer|feedback|'
                       r'ask_followup_question|task_progress)\b', re.I)


def select(messages, *, pending=False, stale=False, project=None, task_id=None,
           saved_project=None, saved_task_id=None, pinned=()):
    """Choose a temporary view without modifying or retaining client state.

    For a saved task pass both current and saved project and task identifiers.
    The caller checks file freshness and marks stale or missing evidence. Pinned
    indices refer to original user messages. Keep their paired replies intact.
    A fallback only returns the supplied transcript, never a different project.
    """
    whole = tuple(range(len(messages)))

    def full(reason):
        return View(deepcopy(messages),whole,'full',reason)

    if pending or stale:
        return full('pending' if pending else 'stale')
    scope = (project,task_id,saved_project,saved_task_id)
    if any(item is not None for item in scope):
        if (not all(isinstance(item,str) and item.strip() for item in scope) or
                project!=saved_project or task_id!=saved_task_id):
            return full('scope')
    if not messages or not isinstance(pinned,(tuple,list,set,frozenset)):
        return full('invalid')
    prefix = []
    questions = {}
    for index, message in enumerate(messages):
        if not isinstance(message,dict) or set(message)!={'role','content'}:
            return full('boundary')
        role = message['role']
        text = _text(message).strip()
        if not text:
            return full('invalid')
        if role in ('system','developer') and not questions:
            prefix.append(index)
            continue
        if role!=('assistant' if (index-len(prefix))%2 else 'user'):
            return full('boundary')
        # Inspect only structural markers on assistant turns. Never infer a
        # topic or a new rule from generated text, supplied files or metadata.
        if 'GA1A decision ' in text or text.startswith(('Confirm proposal', 'Cancel', 'Rule:')):
            return full('decision')
        if _TOOL.search(text):
            return full('tool')
        if _BOUNDARY.search(text):
            return full('boundary')
        if role=='user':
            if isinstance(message['content'],list) and len(message['content']) != 1:
                return full('boundary')
            questions[index] = text
    if len(messages)-1 not in questions or any(type(i) is not int or i not in questions for i in pinned):
        return full('invalid')

    shared = set(pinned)
    active = 'main'
    seen_side = False
    owners = {}
    for i, question in questions.items():
        if _ACTION.match(question) or _ACTION.match(question.partition(':')[2]):
            return full('action')
        if _SHARED.search(question):
            shared.add(i)
        side = _SIDE.match(question)
        back = _RETURN.match(question)
        if back:
            if not seen_side:
                return full('uncertain')
            active = 'main' if back[1].lower()=='main task' else 'side'
        elif side or _ARITHMETIC.fullmatch(question):
            if seen_side or not owners or (side and _DEPENDENT.search(side[1])):
                return full('uncertain')
            active = 'side'
            seen_side = True
        elif seen_side and i not in shared and not _CONTINUE.fullmatch(question):
            return full('uncertain')
        owners[i] = active

    retained = list(prefix)
    for i, owner in owners.items():
        if owner==active or i in shared:
            retained.append(i)
            if i+1<len(messages):
                retained.append(i+1)
    if len(retained)==len(messages):
        return full('unchanged')
    return View([deepcopy(messages[i]) for i in retained],tuple(retained),active,'selected')
