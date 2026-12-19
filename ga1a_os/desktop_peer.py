"""Run from trusted client source over owner SSH. No workspace or local credentials."""
from contextlib import closing, redirect_stdout, ExitStack
from http.client import HTTPConnection, HTTPException
from io import StringIO
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys

# SSH prepends this module's source so that older installed gateways need no upgrade.
if __name__ != '__main__':
    from ga1a_os.ista_preview import IstaPreview
    from ga1a_os.moon_pilot import ista_decide
    from ga1a_os.ista_session import (SwitchError, RecoveryError, ista_session, ISTA_PROFILES,
                                      ista_limits, thinking_label)


def messages():
    """Poll between frames so drafts can stream without further keystrokes."""
    buf = b''
    while True:
        if not select.select([0], [], [], .024)[0]:
            yield None
            continue
        chunk = os.read(0, 65536)
        if not chunk:
            return
        rows = (buf + chunk).split(b'\n')
        buf = rows.pop()
        if len(buf) > 2**21:
            raise ValueError('Input too long')
        for row in rows:
            yield json.loads(row)


def send(kind, value):
    print(json.dumps([kind, value]), file=sys.__stdout__, flush=True)


class Stream:
    # Only translate the terminal's first label. Never rewrite answer content.
    ista_mode = None

    def write(self, text):
        if self.ista_mode:
            if text in ('  GA1A · Short  ', '  GA1A  '):
                text = f'  ISTA · {thinking_label(self.ista_mode)}  '
            self.ista_mode = None
        if text:
            send('text', text)
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        return False


def qwen_file(runtime, terminal, prompt, thinking):
    """One isolated creation on the owner's local 32K slot. Editor replies cap at 3072."""
    info = runtime.session(runtime.STATE)
    if info['model_port'] != 8094:
        raise SwitchError('Select Qwen4 before creating a file with Qwen4.')
    slot, = runtime.get(8094, 'slots', timeout=2)
    if slot['is_processing'] is not False or slot['n_ctx'] != 32768:
        raise SwitchError('File creation requires an idle Qwen4 32K slot.')

    def transport(_, path, body):
        budget = {'off': 0, 'short': 512, 'full': 1536}[thinking]
        payload = dict(model='qwen4', messages=body['messages'], temperature=0, seed=1,
                       presence_penalty=1.5, max_tokens=8192 + budget, cache_prompt=False,
                       qwen4_mode='coding', chat_template_kwargs=dict(enable_thinking=bool(budget)))
        if budget:
            payload['reasoning_budget_tokens'] = budget
        for stream in (False, True):
            endpoint = '/v1' + path + ('' if stream else '/input_tokens')
            with closing(HTTPConnection('127.0.0.1', 8094, timeout=480)) as conn:
                conn.request('POST', endpoint, json.dumps(dict(payload, stream=stream)),
                             {'Content-Type': 'application/json'})
                with conn.getresponse() as response:
                    if response.status != 200:
                        raise SwitchError('Qwen4 rejected file generation. Check /status.')
                    if stream:
                        yield from response
                    else:
                        count = json.load(response)['input_tokens']
                        if type(count) is not int or not 0 < count <= slot['n_ctx'] - payload['max_tokens']:
                            raise SwitchError('Shorten the request to leave room for the file.')

    terminal.answer(info, [], prompt, plain=True, thinking=thinking, transport=transport)


def run(events, runtime, terminal, typing_preview, notices, controller=None):
    # Resizing keeps the same ISTA conversation, never the Qwen4 history.
    histories = {'qwen4': [], **dict.fromkeys(ISTA_PROFILES, [])}
    history = histories['qwen4']
    lease = ExitStack()
    ista = load = None
    preview = pending = last = None
    revision = 0
    try:
        for event in events:
            if ista and ista.child.poll() is not None:
                if preview:
                    preview.close()
                    preview = None
                lease.close()
                send('fatal', 'ISTA stopped. Check ga1a doctor and reopen ga1a.')
                return
            if event is None:
                if preview:
                    frame = preview.snapshot()
                    if frame != last:
                        send('frame', [revision, *frame])
                        last = frame
                continue
            op, data = event
            if op == 'draft' and ista:
                revision, *draft = data
                if preview and preview.data != draft:
                    preview.close()
                    preview = None
                if preview is None:
                    preview = IstaPreview(ista, history, draft)
                last = None
                continue
            if op == 'draft':
                revision, text, direct, thinking = data
                if preview is None:
                    preview = typing_preview.Preview(runtime, history, direct=direct, thinking=thinking)
                if preview.thinking != thinking:
                    preview.thinking = thinking
                    preview.update(text, switched=True)
                else:
                    preview.update(text)
                last = None
                continue
            if op == 'cancel':
                if preview:
                    preview.close()
                    preview = None
                continue
            if ista and preview and op != 'chat':
                preview.close()
                preview = None
            try:
                with redirect_stdout(Stream()) as stream:
                    if op == 'model':
                        if pending or data not in histories:
                            raise SwitchError('Resolve any pending clarification before switching.')
                        if preview:
                            preview.close()
                            preview = None
                        if controller:
                            if data == 'ista64' and getattr(controller, 'default', None) != 'ista64':
                                raise SwitchError('Upgrade the resident installation for 64K.')
                            ista = controller.select(data)
                        elif data == 'qwen4':
                            lease.close()
                            ista = load = None
                        elif ista is None:
                            with ExitStack() as incoming:
                                load = incoming.enter_context(ista_session(runtime, terminal))
                                ista = load(data)
                                lease = incoming.pop_all()
                        elif ista.context != ISTA_PROFILES[data][0]:
                            try:
                                ista = load(data)
                            except Exception:
                                # The old instance has already stopped. Do not
                                # accept another turn under its former identity.
                                lease.close()
                                send('fatal', 'ISTA resize failed. Qwen4 was restored. Reopen ga1a.')
                                return
                        history = histories[data]
                        send('selected', data)
                        send('prefix', bool(ista and ista.can_reuse))
                        send('paired', bool(ista and ista.can_pair))
                    elif op == 'detach' and controller:
                        controller.close()
                        send('selected', getattr(controller, 'default', 'ista32'))
                    elif op == 'chat':
                        text, direct, thinking = data[:3]
                        mode = pending or thinking
                        if ista:
                            if not (preview and preview.submit(history, data)):
                                if preview:
                                    preview.close()
                                    preview = None
                                stream.ista_mode = mode
                                if data[4:] == ['signature']:
                                    ista.answer(history, text, mode, repair='auto')
                                else:
                                    ista.answer(history, text, mode)
                        elif preview and (local := preview.local_answer(text)) is not None:
                            print('  GA1A  ' + local)
                            history.extend([dict(role='user', content=text), dict(role='assistant', content=local)])
                        else:
                            ticket = preview.submit(text) if preview and preview.thinking == mode else None
                            terminal.answer(runtime.session(runtime.STATE), history, text,
                                            ticket=ticket, direct=direct, thinking=mode)
                        answer = history[-1]['content']
                        pending = mode if not ista and answer.startswith('GA1A decision ') else None
                        if len(data) in (4,5) and pending is None:
                            # Keep the actual question, without repeating one-turn
                            # instructions. A pending decision needs the exact input.
                            history[-2] = dict(role='user', content=data[3])
                        if pending is None:
                            send('result', answer)
                    elif op == 'move':
                        if not ista or pending:
                            raise SwitchError('Moon Duel requires an idle ISTA session.')
                        send('result', ista_decide(ista, data))
                    elif op == 'repair':
                        if not ista or not ista.can_repair or pending:
                            raise SwitchError('Standalone repair requires the verified ISTA 32K or 64K repair router.')
                        # The original standalone client sent a plain string.
                        prompt, mode = (data, 'short') if isinstance(data, str) else data
                        if mode == 'off':
                            raise SwitchError('Standalone repair requires thinking.')
                        if not isinstance(data, str):
                            stream.ista_mode = mode
                        ista.answer([], prompt, mode, repair='standalone')
                    elif op == 'pair':
                        prompt, thinking = data
                        if not ista or not ista.can_pair or pending or thinking == 'off':
                            raise SwitchError('Paired edits require ISTA with thinking enabled.')
                        with redirect_stdout(StringIO()) as output:
                            ista.answer([], prompt, thinking, quiet=True, repair='pair')
                        send('result', output.getvalue().strip())
                    elif op in ('project', 'create') and pending is None:
                        # Never mix approved excerpts into subsequent live drafts.
                        prompt, thinking = data
                        with redirect_stdout(StringIO()) as output:
                            if ista and op == 'create':
                                ista.answer([], prompt, thinking, quiet=True, create=True)
                            elif ista:
                                ista.answer([], prompt, thinking, quiet=True)
                            elif op == 'create':
                                qwen_file(runtime, terminal, prompt, thinking)
                            else:
                                terminal.answer(runtime.session(runtime.STATE), [], prompt, plain=True,
                                                direct=True, thinking=thinking)
                        reply = output.getvalue()
                        send('result', reply if op == 'create' else reply.strip())
                    elif op == 'status':
                        if ista:
                            with ista.http('/health') as response:
                                if json.load(response)['status'] != 'ok':
                                    raise SwitchError('ISTA is not ready.')
                            budget, reply = ista_limits(ista.context, data)
                            print(f'  Ready   /   {ista.context:,} context   /   {ista.context - reply:,} input')
                            print(f'  Thinking {thinking_label(data)}   /   {budget:,} reasoning tokens'
                                  f'   /   {reply:,} total reply tokens')
                            if ista.context in (32768, 65536):
                                print('  Long prompts   /   ' + ('Exact prefix reuse' if ista.can_reuse else 'Full replay'))
                                if ista.can_repair:
                                    print('  /repair   Paste a standalone function and requirements · up to 2,048 input tokens')
                        else:
                            terminal.status(runtime, data)
                            notices.show()
                    elif op == 'new':
                        history.clear()
                        if ista:
                            ista.last_scope = None
                        pending = None
                    elif op == 'guide':
                        if data in ('/help', '/about'):
                            terminal.guide(data, desktop=True)
                        elif not notices.handle(data):
                            print('  ' + terminal.HELP)
                    else:
                        raise ValueError('Invalid request')
            except RecoveryError as exc:
                send('fatal', str(exc))
                return
            except (terminal.Unavailable, SwitchError) as exc:
                send('error', str(exc))
            except (OSError, HTTPException, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                if op == 'model':
                    send('error', 'Switch failed. Check the prepared Jetson, weights and idle status with /status.')
                elif ista:
                    send('error', 'ISTA unavailable. Try /status or /model qwen4.')
                else:
                    send('error', 'Gateway unavailable. Try /status.')
            finally:
                if preview:
                    preview.close()
                    preview = None
                send('done', pending)
    finally:
        try:
            if preview:
                preview.close()
        finally:
            lease.close()
            if controller:
                with redirect_stdout(StringIO()):
                    controller.close()


if __name__ == '__main__':
    # Let EOF or a broken pipe unwind the lease even if the SSH client disappears.
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    controller = None
    addon = Path.home()/'.local/share/ga1a-ista/current/ga1a_os'
    if (addon/'ista_resident.py').is_file() and (Path.home()/'.config/systemd/user/ga1a-ista.service').exists():
        import ga1a_os
        ga1a_os.__path__.insert(0, str(addon))
        # The embedded preview and resident transport must catch the same errors.
        sys.modules['ga1a_os.ista_session'] = sys.modules[__name__]
        from ga1a_os import ista_resident
        controller = ista_resident.Controller()
        send('resident', getattr(controller, 'default', True))
    from ga1a_os import headless, terminal, typing_preview, updates
    send('ready', (Path.home()/'.config/ga1a/live-typing').is_file())
    run(messages(), headless, terminal, typing_preview, updates.Notices(), controller)
