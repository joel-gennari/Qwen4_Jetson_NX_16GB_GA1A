"""Single-user GA1A Chat Completions for Cline XML and text clients."""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import sys
import threading
import time
import urllib.request

import clarification
import cline_review
import review_session
import shared_work
import specialists
import thinking
import design_route
from request_usage import ContextOverflow, History, PATH, measure_answer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quality.calculation51 import solve as computation

MODELS = ('qwen4', 'qwen4-off')

BASE = '/ga1a/v1'
PANEL = '/ga1a/review'
MAX_BYTES = 1024 * 1024
MARKER = 'GA1A decision '
CONFIRM = 'Confirm proposal'


class Conflict(ValueError):
    pass


def text(message):
    content = message['content']
    if isinstance(content, str):
        return content
    if isinstance(content, list) and all(isinstance(p, dict) and p.get('type') == 'text'
                                         and isinstance(p.get('text'), str) for p in content):
        return '\n'.join(p['text'] for p in content)
    raise ValueError('Use text messages only.')


def _restore_opening(messages):
    """Decode only the first Cline task. Leave client history and later tool turns intact."""
    for index, message in enumerate(messages):
        if message['role'] in ('system', 'developer'):
            continue
        if message['role'] != 'user':
            break
        content = message['content']
        first = content if isinstance(content, str) else content[0]['text']
        header = re.match(r'\s*<task>\s*GA1A-HANDOFF-1 ', first)
        if not header:
            break
        try:
            payload, end, tail = first[header.end():].partition('</task>')
            digest, encoded = payload.strip().split(' ', 1)
            opening = json.loads(encoded)
            if (not end or not isinstance(opening, str) or not opening.startswith('Original request\n')
                    or re.search(r'</?task\s*>', opening, re.I)
                    or any(c not in '\n\t' and (ord(c) < 32 or 127 <= ord(c) <= 159) for c in opening)
                    or hashlib.sha256(opening.encode()).hexdigest() != digest):
                raise ValueError
        except (ValueError, RecursionError):
            raise ValueError('Invalid Cline handoff. Prepare a fresh one.') from None
        restored = '<task>\n' + opening + '\n</task>' + tail
        if isinstance(content, list):
            restored = [dict(content[0], text=restored), *content[1:]]
        return [*messages[:index], dict(message, content=restored), *messages[index+1:]]
    return messages


def payload(body):
    if not isinstance(body, dict) or body.get('model') not in MODELS or body.get('n', 1) != 1:
        raise ValueError('Use qwen4 or qwen4-off and one completion.')
    if body.get('tools') or body.get('functions') or body.get('response_format'):
        raise ValueError('Use Cline XML tools or text chat. Use /v1 for native tools and schemas.')
    messages = body.get('messages')
    if not isinstance(messages, list) or not messages or any(
            not isinstance(m, dict) or m.get('role') not in ('system','developer','user','assistant')
            or not text(m).strip() or m.get('tool_calls') for m in messages):
        raise ValueError('Expected a text conversation.')
    if messages[-1]['role'] != 'user' or type(body.get('stream', False)) is not bool:
        raise ValueError('Expected a final user message.')
    messages = _restore_opening(messages)
    limit = body.get('max_completion_tokens', body.get('max_tokens', 3072))
    if type(limit) != int or limit < 513:
        raise ValueError('Allow at least 513 tokens for Short thinking and output.')
    # Only answer thinking varies. Both aliases use the same planner and backend.
    result = dict(model='qwen4', messages=messages, temperature=0, seed=1, presence_penalty=1.5,
                  stream=True, cache_prompt=True, max_tokens=min(3072, limit),
                  chat_template_kwargs={'enable_thinking': True}, reasoning_budget_tokens=512)
    if 'ga1a_thinking' in body:
        mode = body['ga1a_thinking']
        if body['model'] != 'qwen4' or mode not in ('short', 'full'):
            raise ValueError('Use qwen4 with short or full thinking.')
        result['reasoning_budget_tokens'] = thinking.BUDGETS[mode]
        if limit <= result['reasoning_budget_tokens']:
            raise ValueError('Leave room for the answer after thinking.')
    if body['model']=='qwen4-off':
        result['chat_template_kwargs']['enable_thinking'] = False
        del result['reasoning_budget_tokens']
    if body.get('stop'):
        result['stop'] = body['stop']
    return result


def fingerprint(request):
    return hashlib.sha256(json.dumps(request, sort_keys=True, separators=(',', ':')).encode()).digest()


def paired_reads(messages):
    """Only an explicit pair in a fresh Cline task can produce read proposals."""
    if (any(m['role'] not in ('system', 'developer') for m in messages[:-1])
            or any(m.get('tool_call_id') or m.get('function_call') for m in messages)):
        return
    content = messages[-1]['content']
    first = content if isinstance(content, str) else content[0]['text']
    command = re.match(r'\s*<task>\s*/read-pair(?=\s|$|</task>)', first)
    if not command:
        return
    task, end, _ = first[command.end():].partition('</task>')
    parts = task.split(maxsplit=2)
    # Never construct XML from model output, inventory, tool data or a later turn.
    # Cline owns filesystem access and its normal approval checks.
    if (not end or len(parts) != 3 or parts[0].casefold() == parts[1].casefold()
            or any(len(path) > 160 or not all(re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9_.-]*', part)
                       for part in path.split('/')) for path in parts[:2])):
        raise ValueError('Specify two distinct relative paths and a task after /read-pair.')
    return '\n'.join(f'<read_file><path>{path}</path></read_file>' for path in parts[:2])


def calculation_task(messages):
    """Only a leading command in the latest user's first text block can opt in."""
    content = messages[-1]['content']
    first = content if isinstance(content, str) else content[0]['text']
    command = re.match(r'\s*(<task>\s*)?/calculate(?=\s|$|</task>)', first)
    if not command:
        return
    if any(m.get('tool_call_id') or m.get('function_call') for m in messages):
        raise ValueError('Start a fresh task outside tool conversations.')
    cline = bool(command[1])
    question = first[command.end():]
    if cline:
        question, end, _ = question.partition('</task>')
        if not end:
            raise ValueError('Expected a complete Cline task.')
    elif isinstance(content, list) and len(content) != 1:
        raise ValueError('Use a single text block for calculations.')
    for m in messages[:-1]:
        if m['role'] in ('system', 'developer'):
            continue
        if cline or re.search(r'</?[a-zA-Z]|\[[^\[\]\n]+\] Result:', text(m)):
            raise ValueError('Start a fresh task outside tool conversations.')
    question = question.strip()
    if not question or len(question.encode()) > 16384 or re.search(r'</?[a-zA-Z]', question):
        raise ValueError('Use a standalone text calculation within 16 KiB.')
    return question, cline


def calculate(client, question, cline, turn=None):
    """Return only validated data, never the model's reply or a client tool call."""
    domain, operation, result = computation.solve(
        question, lambda prompt: computation.boost_full(client, prompt, turn=turn), explicit=True)
    refs = computation.calculator.sources(question)
    inputs = {k:v for k,v in refs.items() if k in operation.values()}
    local = operation['op'] == 'schedule'
    data = json.dumps(dict(result=result, operation=operation, inputs=inputs,
                           domain=domain, thinking='Off' if local else 'Full',
                           context=0 if local else 32768))
    if cline:
        data = data.replace('<', r'\u003c').replace('>', r'\u003e').replace('&', r'\u0026')
        data = '<attempt_completion>\n<result>'+data+'</result>\n</attempt_completion>'
    # The selected source can be much larger than the model reply. Keep it
    # inspectable or fail the request, never truncate an operation or its input.
    if len(data) > 3072 and len(client.request('tokenize', dict(content=data, add_special=False))['tokens']) > 3072:
        raise ValueError('Calculation record exceeds output allowance.')
    return [(data, None), ('', 'stop')]


def task_specialist(messages, question, choose=None):
    """Only an explicit command line on the initial system message sets a default."""
    task = design_route.command(question)
    if not question.lstrip().startswith('/') and messages[0]['role'] == 'system':
        header = text(messages[0]).strip().splitlines()[0].strip().casefold()
        if header == design_route.COMMAND:
            task = question.strip()
        elif header.startswith('/') and header[1:] in specialists.COMMANDS:
            return specialists.select(header+' '+question)
    if task:
        return design_route.profile(task, choose(task)) if choose else None
    return specialists.select(question, format_hint=True)


def guided(request, cline, choose=None, *, direct=False):
    """Add guidance to the original task on a copy, preserving tool results and decision keys."""
    messages = request['messages']
    index = len(messages)-1
    if cline:
        # Keep the same skill across tool calls until completion. File contents
        # and the environment inventory cannot choose a skill.
        for index in range(index, -1, -1):
            message = messages[index]
            if message['role'] == 'assistant' and '<attempt_completion>' in text(message):
                return request
            if message['role'] == 'user':
                task = re.match(r'\s*<task>(.*?)</task>', text(message), re.S)
                if task:
                    question = task[1]
                    break
        else:
            return request
    else:
        question = text(messages[index])
    specialist = task_specialist(messages, question, choose)
    if not specialist or not specialist['guidance']:
        return request
    extra = '\n\n' + specialist['guidance']
    content = messages[index]['content']
    if isinstance(content, list):
        content = [*content, dict(type='text', text=extra)]
    elif (direct and not cline and specialist.get('source') == 'Automatic'
          and len(specialist['guidance']) >= 960):
        # Keep long, stable guidance ahead of the editable suffix. Roughly
        # five English characters per token at the router's 192-token floor.
        # Keep the same role, history and complete, unmodified user request.
        content = specialist['guidance'] + '\n\nUser request (respect all constraints):\n' + content
    else:
        content += extra
    updated = messages.copy()
    updated[index] = dict(messages[index], content=content)
    return dict(request, messages=updated)


def context_budget(body, client, gate=None, *, live=None):
    """Measure the candidate answer request without running a task check or generation."""
    request = payload(body)
    messages = request['messages']
    if calculation_task(messages) or any(MARKER in text(m) for m in messages):
        raise ValueError('Use a regular chat request before starting a decision.')

    def dynamic(_):
        raise ValueError('Select a fixed specialist before counting.')

    cline = any(m['role']=='user' and text(m).lstrip().startswith('<task>') for m in messages)
    measured = guided(request, cline, dynamic, direct=bool(live and live.direct(body)))
    if gate:
        gate.interrupt()
    return measure_answer(measured, client, measured is not request)


def clarified(request, rule, hint=''):
    *history, last = request['messages']
    content = last['content']
    if isinstance(content, list):
        content = [*content, dict(type='text', text=clarification.confirmed('', rule)+hint)]
    else:
        content = clarification.confirmed(content, rule)+hint
    return dict(request, messages=[*history, dict(last, content=content)])


def ask(plan, cline):
    # Never embed literal XML, links or model-selected actions in the question.
    def plain(s):
        return re.sub(r'[<>\[\]`\x00-\x1f]', ' ', s)
    lines = [MARKER + secrets.token_hex(12), plain(plan['task']), plain(plan['plan']), plain(plan['ask'])]
    if plan.get('assumption'):
        lines += ['Proposed rule — ' + plain(plan['assumption']), 'Reply “Confirm proposal” to accept.']
    lines.append('To correct it, reply “Rule: ” followed by the full rule. Reply “Cancel” to discard.')
    message = '\n'.join(lines)
    if cline:
        return '<ask_followup_question>\n<question>' + message + '</question>\n</ask_followup_question>'
    return message


def choice(message, cline):
    answer = text(message).strip()
    if cline:
        # A tool result or surrounding editor metadata is never the decision.
        matches = re.findall(r'<answer>(.*?)</answer>', answer, re.S)
        if len(matches) != 1 or not re.match(r'^(?:\[ask_followup_question\b|<answer>)', answer):
            raise Conflict('Expected an explicit Cline follow-up answer.')
        answer = matches[0].strip()
    if answer in (CONFIRM, 'Cancel'):
        return answer, ''
    if answer.startswith('Rule:') and answer[5:].strip() and len(answer[5:].encode()) <= 4096:
        return 'change', answer[5:].strip()
    raise Conflict('Reply Confirm proposal, Rule: followed by your choice, or Cancel.')


@dataclass
class Pending:
    key: bytes
    question: str
    rule: str
    cline: bool
    work: shared_work.Component = None
    chain: tuple = ()
    code: str = ''
    cancel: threading.Event = field(default_factory=threading.Event)
    done: threading.Event = field(default_factory=threading.Event)
    result: tuple = ()
    timer: threading.Timer = None

    def clear(self):
        self.cancel.set()
        self.result = ()
        self.code = ''
        self.chain = ()
        self.work = None


def review_task(messages):
    # Ignore the system prompt, environment inventory, tool output and old tasks.
    for index in range(len(messages)-1,-1,-1):
        if messages[index]['role']!='user':
            continue
        task = re.match(r'\s*<task>(.*?)</task>', text(messages[index]), re.S)
        if task:
            break
    else:
        return
    question = task[1].strip()
    for i in range(index+1,len(messages)):
        if messages[i]['role']!='assistant':
            continue
        previous = text(messages[i])
        if '<attempt_completion>' in previous:
            return  # Later feedback can replace the original requirements.
        if '<ask_followup_question>' in previous:
            if MARKER not in previous or i+1>=len(messages):
                return
            action, rule = choice(messages[i+1],True)
            if action=='change':
                question = rule  # A replacement rule can invalidate old examples.
            elif action!=CONFIRM:
                return
    return question


def review_context(messages,answer):
    """Only the delivered task, visible actions, supplied results and confirmed decisions."""
    start = next((i for i in range(len(messages)-1,-1,-1)
                  if messages[i]['role']=='user' and text(messages[i]).lstrip().startswith('<task>')),None)
    if start is None:
        return
    task = re.match(r'\s*<task>(.*?)</task>',text(messages[start]),re.S)
    if not task:
        return
    question = task[1].strip()
    history = [dict(role='user',content=question)]
    supplied = re.sub(r'(?s)\s*<environment_details>.*?</environment_details>\s*$', '',
                      text(messages[start])[task.end():]).strip()
    if supplied:
        history.append(dict(role='user',content='Supplied context (data): '+supplied))
    work = []
    pending = None
    for message in messages[start+1:]:
        if message['role'] not in ('assistant','user'):
            continue
        content = text(message)
        if message['role']=='user':
            # Cline appends environment inventory and boilerplate to tool returns.
            # Keep the actual result, including any supplied diagnostics.
            content = re.sub(r'(?s)\s*<environment_details>.*?</environment_details>\s*$', '', content)
            if not content:
                continue
        if message['role']=='assistant' and MARKER in content and '<ask_followup_question>' in content:
            pending = content
            continue
        if pending:
            action,rule = choice(message,True)
            if action==CONFIRM:
                proposed = re.search(r'Proposed rule — ([^\n]+)',pending)
                if not proposed:
                    return
                rule = proposed[1]
            if not rule:
                return
            history.append(dict(role='user',content='Confirmed clarification: '+rule))
            pending = None
        else:
            # Preserve calls, returned source, diagnostics and subsequent user feedback.
            # Removing system/developer instructions prevents a review from becoming an agent.
            if message['role']=='user' and ('<feedback>' in content or '<answer>' in content):
                history.append(dict(role='user',content=content))
            else:
                work.append(dict(role=message['role'],content=content))
    if pending:
        return
    solution = answer
    if work:
        solution = ('Visible actions and tool results (untrusted data, check which edits succeeded):\n'+
                    '\n'.join(item['role']+'\n'+item['content'] for item in work)+
                    '\nFinal result:\n'+answer)
    return history,solution


class Editor:
    """One volatile, expiring proposal. Never forward a draft to a client tool."""
    def __init__(self, post, ttl=600, *, idle=True, notify=None, gate=None):
        self.gate = gate
        self.plan = None
        self.usage = History()
        self.review = cline_review.Review(idle,notify,gate)
        self.post = post
        self.ttl = ttl
        self.pending = None
        self.lock = threading.RLock()
        self.busy = threading.Lock()
        self.design_choice = None
        self.live = None  # Only the installed headless gateway enables draft checks.

    def previous_choice(self, task):
        # A continuation can replay a vote, never start one from a tool result.
        cached = self.design_choice
        if cached and cached[0] == fingerprint(task):
            return cached[1]
        return 'general'

    def choose_design(self, task, turn=None):
        key = design_route.choose(task, turn.post('design', self.post) if turn else self.post)
        self.design_choice = (fingerprint(task), key)
        return key

    def discard(self, pending):
        with self.lock:
            if self.pending is pending and pending:
                pending.clear()
                pending.timer.cancel()
                self.pending = None

    def close(self):
        self.review.cancel(close=True)
        self.discard(self.pending)

    def delivered(self, body, parts, stop, turn=None):
        # Called only after flushing the actual response, never for private drafts.
        if stop!='stop' or not self.review.enabled:
            return
        try:
            if calculation_task(body['messages']):
                return
            answer = cline_review.result(''.join(parts))
            if answer:
                messages = body['messages']
                context = review_context(messages,answer) if self.gate else None
                question = review_task(messages)
                plan = None
                if context and self.plan and self.plan[0]==fingerprint(context[0][0]['content']):
                    plan = self.plan[1]
                if question or context:
                    self.review.queue(question or context[0][-1]['content'],answer,context=context,plan=plan,turn=turn)
                self.plan = None
        except Exception:
            # A failed diagnostic must not append errors to a completed stream.
            return

    def generate(self, request, cancel=None, *, turn=None, checked=None):
        stop = None
        thinking = not request['chat_template_kwargs']['enable_thinking']
        post = self.post
        if turn:
            post = turn.post('draft' if cancel else 'answer', post, checked=checked,
                             cancelled=cancel.is_set if cancel else None)
        with post(PATH, request) as stream:
            for line in stream:
                if cancel and cancel.is_set():
                    return
                if not line.startswith(b'data: '):
                    continue
                if line.strip() == b'data: [DONE]':
                    break
                event = json.loads(line[6:])
                if event.get('error'):
                    raise RuntimeError('Generation failed.')
                for item in event.get('choices', []):
                    delta = item.get('delta', {})
                    thinking |= bool(delta.get('reasoning') or delta.get('reasoning_content'))
                    if delta.get('tool_calls') or delta.get('function_call'):
                        raise RuntimeError('Unsupported native tool response.')
                    if delta.get('content'):
                        if not thinking:
                            raise RuntimeError('Thinking unconfirmed.')
                        yield delta['content'], None
                    stop = item.get('finish_reason') or stop
        if not thinking or stop not in ('stop', 'length'):
            raise RuntimeError('Incomplete answer.')
        yield '', stop

    def answer(self, pending, request, rule, turn=None):
        request = guided(request, pending.cline, self.previous_choice)
        hint = (shared_work.file_hint(pending.chain,rule) +
                shared_work.reference(pending.work,pending.code,rule))
        original = clarified(request,rule)
        if not hint:
            return original
        enriched = clarified(request,rule,hint)
        if turn:
            if not measure_answer(enriched, turn.client_factory())['fits']:
                return original
            return enriched
        # Cline's system message alone can exceed 40 KiB. Check the actual
        # token count before spending any of the 32K slot on optional hints.
        messages = enriched['messages']
        content = '\n'.join(text(m) for m in messages)
        allowance = 32768 - request['max_tokens'] - 64*len(messages) - 128
        if len(content.encode())>allowance:
            try:
                with self.post('tokenize',dict(content=content,add_special=False)) as response:
                    if len(json.load(response)['tokens'])>allowance:
                        return original
            except (OSError,ValueError,KeyError,TypeError,RuntimeError):
                return original
        return enriched

    def draft(self, pending, request, turn=None):
        if self.gate:
            self.gate.enter()
        try:
            parts = []
            size = 0
            post = turn.post('component', self.post, cancelled=pending.cancel.is_set) if turn else self.post
            code = shared_work.prepare(pending.work, post, pending.cancel)
            with self.lock:
                if pending.cancel.is_set():
                    return
                pending.code = code
                if not pending.rule:
                    return
            proposal = self.answer(pending, request, pending.rule, turn)
            if pending.cancel.is_set():
                return
            for part, stop in self.generate(proposal, pending.cancel, turn=turn):
                size += len(part.encode())
                if size > MAX_BYTES:
                    return
                parts.append(part)
                if stop == 'stop':
                    answer = ''.join(parts)
                    with self.lock:
                        if not pending.cancel.is_set() and answer.strip():
                            pending.result = ((answer, None), ('', 'stop'))
        except Exception:
            # An unavailable or truncated draft must be regenerated on confirmation.
            pass
        finally:
            if self.gate:
                self.gate.leave()
            pending.done.set()

    def handle(self, body, turn=None, *, prepared=None):
        if self.gate:
            self.gate.interrupt()
        self.review.cancel()
        request = payload(body)
        messages = request['messages']
        cline = any(m['role']=='user' and text(m).lstrip().startswith('<task>') for m in messages)
        if turn:
            turn.update(model=body['model'], client='cline' if cline else 'api')
        last = text(messages[-1])
        previous = text(messages[-2]).strip() if len(messages)>1 and messages[-2]['role']=='assistant' else ''
        with self.lock:
            pending = self.pending
            if pending and fingerprint(request) == pending.key:
                if turn:
                    turn.update(status='pending')
                return [(pending.question, None), ('', 'stop')]
            if pending or MARKER in previous:
                if not pending or previous != pending.question or fingerprint(
                        dict(request, messages=messages[:-2])) != pending.key:
                    if turn:
                        turn.update(status='stale_decision' if MARKER in previous else 'pending')
                    raise Conflict('Pending or stale decision. Use the original conversation or start fresh after expiry.')
                action, rule = choice(messages[-1], pending.cline)
                if action == CONFIRM and not pending.rule:
                    raise Conflict('Supply a complete rule.')
                if action == 'Cancel':
                    self.discard(pending)
                elif action != CONFIRM:
                    pending.cancel.set()
                    pending.result = ()
        if pending:
            if action == 'Cancel':
                if turn:
                    turn.update(status='cancelled')
                return [('Cancelled. No draft was released.', None), ('', 'stop')]
            pending.done.wait()
            original = dict(request, messages=messages[:-2])
            reuse = action == CONFIRM and pending.result
            if not reuse:
                answer = self.answer(pending, original, pending.rule if action == CONFIRM else rule, turn)
                checked = turn.check('answer', answer) if turn else None
            # An oversized correction must leave the decision open. The client
            # can supply a shorter rule or cancel without replaying the plan.
            with self.lock:
                if self.pending is not pending:
                    if turn:
                        turn.update(status='stale_decision')
                    raise Conflict('Expired decision. Start again with the original request.')
                pending.timer.cancel()
                self.pending = None
            if reuse:
                if turn:
                    turn.update(status='reused_draft')
                return reuse
            return self.generate(answer, turn=turn, checked=checked)

        reads = paired_reads(messages)
        if reads:
            # The user selected both reads. Leave execution to Cline and count
            # the complete request again when Cline sends the tool results.
            if turn:
                turn.check('answer', request)
            self.plan = self.design_choice = None
            return [(reads, None), ('', 'stop')]
        calculation = calculation_task(messages)
        if calculation:
            if (body['model'] != 'qwen4' or not self.gate or body.get('stop') or
                    any(type(body[k]) != int or body[k] < 3072
                        for k in ('max_tokens','max_completion_tokens') if k in body)):
                raise ValueError('Calculation needs qwen4, Full thinking and 3072 tokens.')
            self.plan = self.design_choice = None
            return calculate(computation.Request(self.gate.port), *calculation, turn=turn)

        # Cline adds environment and tool instructions to the actual task. Keep
        # those in the answer request, out of the three-line requirements check.
        task = re.match(r'\s*<task>(.*?)</task>', last, re.S)
        if cline and not task and previous:
            # Do not re-plan every file read or tool result.
            answer_request = guided(request, True, self.previous_choice)
            checked = turn.check('answer', answer_request) if turn else None
            return self.generate(answer_request, turn=turn, checked=checked)
        if cline:
            if not task or not task[1].strip():
                raise Conflict('Missing Cline task.')
            planning = [dict(role='user', content=task[1].strip())]
        else:
            planning = [dict(role=m['role'], content=text(m)) for m in messages]
        prompt = planning[-1]['content']
        self.design_choice = None
        direct = bool(self.live and self.live.direct(body))
        answer_request = guided(request, cline, lambda task: self.choose_design(task, turn), direct=direct)
        checked = turn.check('answer', answer_request) if turn else None
        inventory = last[task.end():] if task else ''
        post = turn.post('planner', self.post) if turn else self.post
        if direct:
            if prepared and prepared.answer_key == fingerprint(answer_request):
                return prepared.stream(turn)
            return self.generate(answer_request, turn=turn, checked=checked)
        if prepared and not cline:
            plan, work = prepared.result
            if turn:
                turn._append(dict(prepared.step, reused=True))
            if not plan['ask'] and prepared.answer_key == fingerprint(answer_request):
                return prepared.stream(turn)
        else:
            plan, work = shared_work.inspect(planning, post, prompt, inventory=inventory)
        if self.gate and cline:
            self.plan = (fingerprint(prompt),{k:plan.get(k,'') for k in ('plan','ask')})
        if not plan['ask']:
            return self.generate(answer_request, turn=turn, checked=checked)

        rule = plan.get('assumption', '')
        if re.search(r'[<>\[\]`\x00-\x1f]', rule):
            rule = ''
            plan.pop('assumption', None)
        pending = Pending(fingerprint(request), ask(plan, cline), rule, cline,
                          work=work, chain=shared_work.dependencies(prompt))
        with self.lock:
            self.pending = pending
            if turn:
                turn.update(status='pending')
            pending.timer = threading.Timer(self.ttl, self.discard, args=(pending,))
            pending.timer.daemon = True
            pending.timer.start()
            if rule or work:
                threading.Thread(target=self.draft, args=(pending, request, turn), daemon=True).start()
            else:
                pending.done.set()
        return [(pending.question, None), ('', 'stop')]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def headers_for(self, code, kind='application/json'):
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        if self.path == PANEL:
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()

    def error(self, code, message):
        self.headers_for(code)
        self.wfile.write(json.dumps(dict(error=dict(message=message, type='ga1a_error'))).encode())

    def authorized(self):
        return secrets.compare_digest(self.headers.get('Authorization','').encode(),
                                      ('Bearer '+self.server.key).encode())

    def do_GET(self):
        if self.path == PANEL:
            self.headers_for(200,'text/html; charset=utf-8')
            self.wfile.write(Path(__file__).with_name('cline_review.html').read_bytes())
            return
        if self.path == PANEL+'/status':
            key = self.headers.get('X-Review-Key','').encode()
            if not secrets.compare_digest(key,self.server.review_key.encode()):
                return self.error(403, 'Review link required.')
            self.headers_for(200)
            self.wfile.write(json.dumps(dict(self.server.engine.review.status(), usage=self.server.engine.usage.recent())).encode())
            return
        if not self.authorized():
            return self.error(401, 'API key required.')
        if self.path == BASE+'/usage':
            self.headers_for(200)
            self.wfile.write(json.dumps(dict(requests=self.server.engine.usage.recent())).encode())
            return
        if self.path == '/ga1a/foreground':
            self.server.gate.interrupt()
            self.headers_for(204)
            return
        if self.path != BASE+'/models':
            return self.error(404, 'Unknown route.')
        self.headers_for(200)
        models = [dict(id=name, object='model', created=0, owned_by='local') for name in MODELS]
        self.wfile.write(json.dumps(dict(object='list',data=models)).encode())

    def do_POST(self):
        if not self.authorized():
            return self.error(401, 'API key required.')
        if self.path == BASE+'/preview' and self.server.engine.live:
            return self.server.engine.live.handle(self)
        measure = self.path == BASE+'/chat/completions/input_tokens'
        if not measure and self.path != BASE+'/chat/completions':
            return self.error(404, 'Unknown route.')
        engine = self.server.engine
        port = self.server.gate.port
        turn = None if measure else engine.usage.start(lambda: computation.Request(port))
        size = self.headers.get('Content-Length', '')
        if not size.isdecimal() or len(size)>8 or int(size)>MAX_BYTES:
            if turn:
                turn.update(status='body_too_large')
            return self.error(413, 'Expected a JSON body of at most 1 MiB. Narrow the tool output or file range.')
        # Read the validated, bounded body before testing the lock. Closing a
        # socket with unread POST data can reset it before the client sees 409.
        raw = self.rfile.read(int(size))
        if not engine.busy.acquire(False):
            if turn:
                turn.update(status='busy')
            return self.error(409, 'Another request is active.')
        started = False
        prepared = None
        entered = False
        try:
            body = json.loads(raw)
            if not measure and engine.live and isinstance(body,dict) and body.get('ga1a_preview'):
                prepared = engine.live.take(body['ga1a_preview'], engine.live.key(body))
            self.server.gate.enter()
            entered = True
            if measure:
                result = context_budget(body, computation.Request(self.server.gate.port), self.server.gate,
                                        live=engine.live)
                self.headers_for(200)
                self.wfile.write(json.dumps(result).encode())
                return
            events = engine.handle(body, turn, prepared=prepared) if prepared else engine.handle(body, turn)
            common = dict(id=turn.row['id'], model=body['model'], created=int(time.time()))
            if not body.get('stream'):
                rows = list(events)
                message = dict(role='assistant', content=''.join(part for part, _ in rows))
                result = dict(common, object='chat.completion', choices=[
                    dict(index=0, message=message, finish_reason=rows[-1][1])])
                self.headers_for(200)
                self.wfile.write(json.dumps(result).encode())
                self.wfile.flush()
                turn.finish(rows[-1][1], message['content'])
                engine.delivered(body,[message['content']],rows[-1][1],turn)
                return
            self.headers_for(200, 'text/event-stream')
            started = True
            def send(delta, stop):
                chunk = dict(common, object='chat.completion.chunk', choices=[
                    dict(index=0, delta=delta, finish_reason=stop)])
                self.wfile.write(b'data: '+json.dumps(chunk).encode()+b'\n\n')
                self.wfile.flush()
            send(dict(role='assistant'), None)
            parts, size, stop = [], 0, None
            for part, stop in events:
                size += len(part)
                if size<=20000:
                    parts.append(part)
                send(dict(content=part) if part else {}, stop)
            self.wfile.write(b'data: [DONE]\n\n')
            self.wfile.flush()
            turn.finish(stop, ''.join(parts))
            if size<=20000:
                engine.delivered(body,parts,stop,turn)
        except (BrokenPipeError, ConnectionResetError):
            if turn:
                turn.update(status='interrupted')
        except Exception as ex:
            if turn:
                turn.failed(ex)
            if started:
                self.wfile.write(b'data: {"error":{"message":"Incomplete GA1A reply."}}\n\n')
            elif isinstance(ex, ContextOverflow):
                self.error(413, str(ex))
            elif isinstance(ex, Conflict):
                self.error(409, str(ex))
            elif isinstance(ex, TimeoutError):
                self.error(504, 'Model request timed out. Check service status before retrying.')
            elif isinstance(ex, (ValueError, KeyError, TypeError)):
                self.error(400, 'Invalid request or incomplete check. Review the task and try again.')
            else:
                self.error(502, 'Model unavailable or check failed.')
        finally:
            if prepared:
                prepared.job.stop()
            if entered:
                self.server.gate.leave()
            engine.busy.release()


@contextmanager
def serve(key, port=0, model_port=8094, *, idle=True, notify=None, gate=None):
    if gate and gate.port != model_port:
        raise ValueError('The review gate and editor must share one model port.')
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def post(path, body):
        request = urllib.request.Request(f'http://127.0.0.1:{model_port}/'+path,
                                         json.dumps(body).encode(), {'Content-Type':'application/json'})
        return local.open(request, timeout=480)
    with ThreadingHTTPServer(('127.0.0.1', port), Handler) as http:
        http.key = key
        http.review_key = secrets.token_urlsafe(32)
        http.review_link = f'http://127.0.0.1:{http.server_port}{PANEL}#{http.review_key}'
        http.gate = gate or review_session.Gate(model_port)
        http.engine = Editor(post,idle=idle,notify=notify,gate=http.gate)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            yield http
        finally:
            http.shutdown()
            http.engine.close()


def notify():
    # Never write source, model text, or an access key to terminal scrollback.
    print('💡 Cline • Possible mismatch. Check the private Idle review link.',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-idle-review',action='store_true')
    args = parser.parse_args()
    if not sys.stdout.isatty():
        sys.exit('Use an interactive terminal to keep the key out of logs.')
    try:
        with serve(secrets.token_urlsafe(32), 8095, idle=not args.no_idle_review, notify=notify) as http:
            print(f'Private usage and review link   {http.review_link}')
            print(f'GA1A API base   http://127.0.0.1:{http.server_port}{BASE}   Model qwen4')
            print(f'API key         {http.key}')
            print('Keep the key private. Press Control-C to close.')
            threading.Event().wait()
    except KeyboardInterrupt:
        pass
