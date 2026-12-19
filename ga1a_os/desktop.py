"""One workstation prompt for live conversation and reviewed local project work."""
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import pkgutil
from queue import Queue, Empty
import re
import shlex
import subprocess
import sys
from threading import Thread

from chat import specialists
from ga1a_os import creation, doctor, folder_trust, harness, ista_harness, project_memory, terminal
from ga1a_os.ista_session import ISTA_BUDGETS, ISTA_PROFILES, ista_limits, thinking_label
from ga1a_os.project import Project, HELP, blue, clean, colour, wants_edit
from ga1a_os.typing_preview import IDEAS, THINKING


def peer_command():
    # Only bundled code in argv. No user inputs, file paths, answers or credentials.
    script = '\n'.join(pkgutil.get_data('ga1a_os', name).decode()
                        for name in ('ista_session.py', 'ista_preview.py'))
    pilot = pkgutil.get_data('ga1a_os', 'moon_pilot.py').decode()
    script += '\n' + pilot.split("if __name__ == '__main__':", 1)[0]
    script += '\n' + pkgutil.get_data('ga1a_os', 'desktop_peer.py').decode()
    return 'cd "$HOME/.local/share/ga1a-os/current" && exec python3 -EsBu -c ' + shlex.quote(script)


@contextmanager
def connection():
    ssh = (str(Path(os.environ['SystemRoot'])/'System32/OpenSSH/ssh.exe')
           if os.name == 'nt' else '/usr/bin/ssh')
    args = [ssh, '-T', '-o', 'StrictHostKeyChecking=yes', '-o', 'BatchMode=yes',
            '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=10', '-o', 'ServerAliveCountMax=3',
            'jetson', peer_command()]
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=Path.home()) as proc:
        try:
            yield Link(proc.stdin, proc.stdout)
        finally:
            proc.stdin.close()
            try:
                proc.wait(1)
            except subprocess.TimeoutExpired:
                proc.terminate()


class Link:
    def __init__(self, writer, reader):
        self.writer = writer
        self.events = Queue()
        self.pending = self.page = None
        self.prefix = self.paired = False

        def receive():
            try:
                for row in reader:
                    self.events.put(json.loads(row))
            except (OSError, ValueError):
                pass
            finally:
                self.events.put(('closed', None))
        Thread(target=receive, daemon=True).start()
        kind, value = self.read(15)
        self.resident = kind == 'resident' and (value is True or value == 'ista64')
        self.default_profile = 'ista64' if self.resident and value == 'ista64' else 'ista32'
        if self.resident:
            kind, value = self.read(15)
        if kind != 'ready':
            raise ConnectionError('Expected a GA1A Jetson session.')
        self.live = value

    def send(self, op, data=None):
        self.writer.write(json.dumps([op, data]).encode() + b'\n')
        self.writer.flush()

    def read(self, timeout=500):
        try:
            kind, value = self.events.get(timeout=timeout)
        except Empty:
            if not timeout:
                return None, None
            raise ConnectionError('Timed out waiting for Jetson.') from None
        if kind == 'fatal':
            raise ConnectionError(terminal.visible(value))
        if kind == 'closed':
            raise ConnectionError('SSH session ended. Check ssh jetson and the owner service.')
        return kind, value

    def request(self, op, data=None):
        self.send(op, data)
        result = error = None
        # Quiet edits can spend the entire reasoning and answer window without an SSH frame.
        extended = op == 'create' or (op in ('chat', 'project', 'pair', 'repair') and isinstance(data, list)
                    and data[2 if op == 'chat' else 1] in ('deep', 'ultra'))
        while True:
            kind, value = self.read(8 if op == 'move' else 1200 if extended else 500)
            if kind == 'done':
                self.pending = value
                if error:
                    raise ValueError(error)
                return result
            if kind == 'text':
                print(terminal.visible(value), end='', flush=True)
            elif kind == 'error':
                error = value
            elif kind == 'selected' and op in ('model', 'detach'):
                result = value
            elif kind == 'paired' and op == 'model':
                self.paired = value is True
            elif kind == 'prefix' and op == 'model':
                self.prefix = value is True
            elif kind == 'result' and op in ('chat','create','project','pair','move'):
                result = value
                if op == 'chat':
                    self.page = terminal.html_page(value)


FILE = re.compile(r'\b(?:[\w.-]+\.(?:mdx?|txt|[cm]?[jt]sx?|py|css|scss|html?|jsonc?|vue|go|rs|'
                  r'svelte|xml|java|php|rb|toml|sql|ya?ml|swift|cpp|h|sh)|makefile|dockerfile)\b', re.I)
SCOPE = re.compile(r'\b(?:files?|folders?|directories|directory|codebase|repo(?:sitory)?|checkout|'
                   r'(?:my|this|our|current|local|the) project)\b', re.I)
BUG = re.compile(r'\b(?:bug|broken|disappears?|missing|hidden|wrong|crash\w*|fails?|error|fix|debug|trace|'
                 r"doesn['’]?t|isn['’]?t|not working|won['’]?t)\b", re.I)
CODE = re.compile(r'\b(?:css|html|spa|component|button|page|route|stylesheet|sidebar|form|layout|'
                  r'function|class|module|header|footer|app|site|website|webpage|homepage|reset|screen|menu|link)\b', re.I)


PROJECT_COMMANDS = {'/files', '/open', '/find', '/project', '/tor', '/undo', '/remember', '/resume', '/forget'}


def visibility_path(text):
    match = re.fullmatch(
        r'(?:can you (?:see|access|find)|do you see|is there|does) (?:the file )?'
        r'[`"\']?([^\s`"\']+?)[`"\']?(?: exist| (?:in this folder|here))?[?!.]*',
        text.strip(), re.I)
    if match and FILE.fullmatch(match[1].split('/')[-1]):
        return match[1]
    return None


def route(text, focused=False):
    """Cheap intent check on the user's words only. No directory access here."""
    q = ' '.join(text.lower().strip().split())
    if q.startswith('/') or (q and any(cmd.startswith(q) or q.split()[0] == cmd
                                      for cmd in (r'\write', r'\model'))):
        return 'command'
    if FILE.search(q) or re.search(r'\b(?:src|app|lib|pages|components|styles)/\w',q):
        return 'project'
    if SCOPE.search(q):
        if re.search(r'^(?:can|could|are) you (?:able to )?(?:see|read|edit|access|modify|change|open) '
                     r'(?:(?:all|any|the|these|my|our|local|project|source) )*files?'
                     r'(?: (?:in |inside |under )?(?:(?:this|my|the|our|current|project) )*'
                     r'(?:folder|directory|project|repo|here))?[?!.]*$', q):
            return 'capability'
        if re.match(r'^(?:(?:can|could) you |please )?(?:list|show|what files|which files)', q) and not re.search(
                r'\b(?:contain|use|import|reference|call|define|change|fix|explain|update)\w*\b', q):
            return 'list'
        if re.search(r'\b(?:one|single|a) (?:html )?file\b', q) and re.match(
                r'^(?:write|create|make|generate|build|draw)\b', q) and not re.search(r'\b(?:this|here|existing)\b', q):
            return 'chat'
        return 'project'
    if re.match(r'^(?:write|tell|compose|give|read|recite) (?:me )?(?:a |an |another )?(?:\w+ ){0,3}(?:poem|story|joke|haiku|riddle)\b',q):
        return 'chat'
    if focused and (re.search(r'#[0-9a-f]{3,8}\b', q) or
                    (CODE.search(q) and re.match(r'^(?:the |just |only )?(?:header|footer|menu|button|sidebar|background)\b', q))):
        return 'project'
    if CODE.search(q) and re.search(r"\b(?:colou?r|look|like|prefer|font|spacing|contrast|background|ugly|too|style|size)\b",q):
        return 'project'
    if CODE.search(q) and (BUG.search(q) or wants_edit(q) or re.search(r'\b(?:find|locate|investigate)\b',q)):
        return 'project'
    if focused and re.search(r'\b(?:it|that|this|there|those|these|that rule|the rule|the issue)\b',q) and (
            wants_edit(q) or re.search(r'\b(?:explain|show|where|why|summarize|summarise|read)\b',q)):
        return 'project'
    return 'chat'


CODING_HINT = r'For coding, try ISTA. Type \model and choose 3.'
SOURCE = re.compile(r'\.(?:[cm]?[jt]sx?|py|css|scss|html?|vue|go|rs|svelte|java|php|rb|sql|swift|cpp|h|sh|c|cs|kt)\b', re.I)
PROGRAMMING = re.compile(
    r'\b(?:python\d?|typescript|javascript|golang|rust|csharp|java|swift|ruby|php|shell script|bash|'
    r'sql|html|css|react|code|coding|codebase|program|script|algorithm|api|unit tests?|functions?|methods?|'
    r'compiler|regex|parser|app|website|web ?page|game|cli|class|component|module)\b|\bc\+\+', re.I)
ACTION = re.compile(r'\b(?:write|build|make|create|implement|fix|debug|refactor|patch|optim[is]e|'
                    r'generate|develop|update|change|add|edit|repair|review|compile|port|complete|test)\b', re.I)


def coding_request(text):
    """Match the user's own words locally. Do not consult files, history or preview output."""
    prefix, task = harness.split(text.strip())
    if prefix:
        return bool(task) and prefix.casefold() in ('/code', '/coding', '/algorithm', '/frontend')
    if task.lower().startswith('/project '):
        task = task[9:].lstrip()
    if not task or task.startswith(('/', '\\')):
        return False
    if re.search(r'\b(?:poem|haiku|story|joke|dress code|postal code|zip code|discount code|'
                 r'verification code|access code|morse code|qr code)\b', task, re.I):
        return False
    return bool(specialists.SIGNATURE.search(task)
                or re.search(r'\b(?:code|program) (?:me |us )?(?:a|an|the|this|some)\b', task, re.I)
                or re.match(r'(?i)^(?:please )?(?:code|refactor|debug|implement) .+', task) or
                (SOURCE.search(task) and (ACTION.search(task) or BUG.search(task))) or
                (ACTION.search(task) and PROGRAMMING.search(task)))


def ista_modes(profile):
    return ('quick', *(m for m in ISTA_BUDGETS if m != 'off' and (m != 'ultra' or profile in ('ista32', 'ista64'))))


class Draft:
    """Display only frames for the exact revision of the current chat draft."""
    def __init__(self, app):
        self.app = app
        self.write_mode = app.project.auto_write if app.project else None
        self.link = app.link
        self.thinking = self.link.pending or app.thinking
        self.text = ''
        self.sent = False
        self.suggest = self.hint_shown = False
        self.frame = ('Live on Jetson', [terminal.IDEA_KEYS+'   Load or cycle ideas'])
        if self.link.pending:
            self.frame = ('Decision pending', ['Confirm, correct or cancel before continuing.'])
        elif not app.live:
            self.frame = ('Live off', ['Send on Enter.'])
        elif not app.direct:
            self.frame = ('Checked', ['A pause starts a task check on the Jetson.'])

    def next_idea(self):
        if self.link.pending or not self.app.direct:
            return None
        idea = IDEAS[self.app.idea % len(IDEAS)]
        self.app.idea += 1
        return idea

    def cancel(self):
        self.app.revision += 1
        if self.sent:
            self.link.send('cancel')
            self.sent = False
        self.suggest = False
        self.frame = ('Cancelled', ['Enter sends normally.'])

    def cycle_thinking(self):
        if not self.link.pending:
            modes = ista_modes(self.app.model) if self.app.model != 'qwen4' else THINKING
            current = self.thinking if self.thinking in modes else 'quick'
            self.thinking = modes[(modes.index(current)+1) % len(modes)]
            self.update(self.text)

    def update(self, text):
        self.text = text
        kind = self.app.intent(text)
        if not self.app.live or kind != 'chat' or not text.strip() or self.link.pending or len(text) > 4096:
            self.cancel()
            self.suggest = self.app.recommend_ista(text, kind)
            if kind == 'harness':
                self.frame = ('Prompt', ['Add a question after the space. One turn only.'])
            elif text.strip().casefold() in ('/model', r'\model'):
                self.frame = ('Choose a model', ['Qwen4 · Gateway · 32K', 'ISTA · Small context · 8K',
                                                 'ISTA · 32K / 64K' if self.app.default_profile == 'ista64' else 'ISTA · Default · 32K'])
            elif text.strip().casefold() == '/think' and self.app.model != 'qwen4':
                self.frame = ('Thinking', ['Quick   Standard 512   Deep 4,096   Ultra 8,192 (32K or 64K)',
                                           'Type /think deep to set it, or Ctrl-T for one turn.'])
            elif text.strip() == '/play':
                self.frame = ('Moon Duel', ['Enter opens the arena. Space starts play. Esc returns to chat.'])
            elif text.casefold().split(maxsplit=1)[:1] == ['/remember']:
                self.frame = ('Local note', ['Review before saving. No note is sent while typing.'])
            elif text.strip() == '/':
                self.frame = ('Prompts', harness.HELP.splitlines())
            elif kind == 'blocked':
                self.frame = ('Chat only', self.app.explanation())
            elif kind == 'create':
                self.frame = ('New file', ['Enter to check this folder and generate the file.'])
            elif kind == 'visibility':
                self.frame = ('This folder', ['Enter to check locally.'])
            elif kind == 'project' and self.app.grant and not self.app.tor:
                self.frame = ('Trusted', ['Enter shares relevant excerpts with Jetson.'])
            elif kind == 'project':
                self.frame = (('Tor', ['Enter shares relevant excerpts with Jetson. Review edits before saving.'])
                              if self.app.tor else ('Project', ['Enter to find relevant files. Review before sending.']))
            elif kind in ('command', 'list', 'capability'):
                self.frame = ('Command' if kind == 'command' else 'This folder', ['Press Enter to continue.'])
            elif self.link.pending:
                self.frame = ('Decision pending', ['Confirm, correct or cancel before continuing.'])
            elif not self.app.live:
                self.frame = ('Live off', ['Send on Enter.'])
            elif len(text) > 4096:
                self.frame = ('Long message', ['Send on Enter.'])
            else:
                self.frame = ('Live on Jetson', [terminal.IDEA_KEYS if not text else 'Send on Enter.'])
            if self.thinking != 'off':
                label = self.thinking.title() if self.app.model == 'qwen4' else thinking_label(self.thinking)
                self.frame = (label+' · '+self.frame[0], self.frame[1])
            return
        self.suggest = self.app.recommend_ista(text, kind)
        if self.app.model == 'qwen4':
            data = [harness.message(text), self.app.direct, self.thinking]
        else:
            data = self.app.chat_data(text.strip(), self.thinking)
        if len(data[0].strip()) > 4096:
            self.cancel()
            self.frame = ('Long message', ['Send on Enter.'])
            return
        self.app.revision += 1
        self.sent = True
        label = thinking_label(data[2])+' · ' if self.app.model != 'qwen4' else ''
        self.frame = (label+'Live on Jetson', [''])
        self.link.send('draft', [self.app.revision, *data])

    def snapshot(self):
        while True:
            kind, data = self.link.read(0)
            if not kind:
                status, lines = self.frame
                mode = 'Project' if self.app.project else 'Chat only'
                if self.app.model != 'qwen4':
                    mode = 'ISTA · ' + mode
                elif self.suggest and not self.app.suggested:
                    lines = [self.app.coding_hint(), *lines]
                    self.hint_shown = True
                return (status if status == mode else mode+' · '+status), lines
            if kind == 'frame' and self.sent and data[0] == self.app.revision:
                self.frame = data[1], [terminal.visible(line) for line in data[2]]


class Session:
    def __init__(self, workspace, link, save, capable, *, grant=None, reason=''):
        self.last_reply = None
        self.link, self.save, self.capable = link, save, capable
        self.resident = getattr(link, "resident", False) is True
        self.default_profile = 'ista64' if getattr(link, 'default_profile', None) == 'ista64' else 'ista32'
        self.live = self.direct = capable and link.live
        self.model = 'qwen4'
        self.harness = harness
        self.thinking = self.mode = 'off'
        self.ista_thinking = 'quick'
        self.ista_live = None
        self.suggested = False
        self.idea = self.revision = 0
        self.focused = False
        self.project = Project(workspace, self.infer, trusted=grant is not None) if workspace is not None else None
        self.grant, self.reason = grant, reason
        self.tor = False
        if grant is not None:
            workspace.check_permission = self.check_permission
            self.project.auto_write = grant.automatic()

    def disable(self, reason):
        self.tor = False
        self.project = self.grant = None
        self.focused = False
        self.reason = reason

    def check_permission(self):
        if self.project is None:
            raise ValueError('Chat only · Local project access off.')
        if self.grant is not None:
            try:
                saved = self.grant.saved()
                manual = saved and self.project.auto_write and not self.grant.automatic()
            except (OSError, ValueError):
                saved = False
            if saved:
                if manual:
                    self.project.auto_write = False
                    raise ValueError('Automatic saves were turned off in another session. Please retry.')
                return
            self.disable('Saved access ended or the folder changed.')
            raise ValueError('Chat only · '+self.reason)

    def untrust(self):
        grant = self.grant
        self.disable('Project access is off for this session.')
        if grant is not None:
            try:
                grant.forget()
            except (OSError, ValueError):
                raise ValueError('Chat only · Access stopped, but could not remove saved trust.') from None
            self.reason = 'Saved folder trust removed.'
        self.permissions()

    def infer(self, prompt, *, operation='project'):
        self.check_permission()
        if len(prompt.encode()) > 65536:
            raise ValueError('Too much context. Try /new and name a specific file.')
        result = self.link.request(operation, [prompt, self.mode])
        if not result:
            raise ValueError('No complete project reply.')
        return result

    def chat_data(self, q, mode):
        # Preview and submission must use exactly the same prompt and settings.
        prefix, task = harness.split(q)
        signature = False
        if self.model == 'qwen4':
            message = harness.message(q)
        elif prefix:
            message = ista_harness.guidance(prefix, task) + task
        elif mode == 'quick' and re.search(r'\bdef\s+\w+\s*\(', q):
            message, signature = ista_harness.ista_turn(q)
            if signature:
                mode = 'short'
        elif mode in ('quick', 'off'):
            message, signature = ista_harness.quick_turn(q)
        else:
            message, signature = ista_harness.ista_turn(q)
        data = [message, self.direct if self.model == 'qwen4' else False, mode]
        if prefix or message != q:
            data.append(task if prefix else q)
            if signature and self.model in ('ista32', 'ista64') and mode != 'off':
                data.append('signature')
        return data

    def recommend_ista(self, text, kind):
        return (self.model == 'qwen4' and not self.suggested and not self.link.pending
                and (kind in ('chat', 'project') or text.lower().startswith('/project '))
                and coding_request(text))

    def check_pair(self):
        if self.link.paired is not True:
            raise ValueError('Paired edits need the verified ISTA build. Try /model ista or request one edit.')
        if self.link.pending:
            raise ValueError('Resolve the pending clarification before sharing project files.')
        if self.mode == 'off':
            raise ValueError('Use /think standard or /think deep for an ISTA pair.')

    def pair(self, targets, question, *, explicit=False):
        self.check_pair()
        if not explicit and not self.tor and not self.project.auto_write:
            names = clean(' and '.join(targets))
            if input(f'  Use ISTA /pair for {names}? [y/N] ').strip().lower() not in ('y','yes'):
                print('  Cancelled. Nothing sent. Name one target for a single edit.')
                return
            self.check_permission()
        self.last_reply = self.link.page = None
        if self.project.pair(targets, question, lambda prompt: self.infer(prompt, operation='pair'),
                             self.check_permission, tor=self.tor):
            self.focused = True

    def intent(self, text):
        prefix, text = harness.split(text)
        if prefix and (not text or text.startswith('/')):
            return 'harness'
        if visibility_path(text):
            return 'visibility' if self.project else 'blocked'
        if self.project and creation.target(text):
            return 'create'
        kind = route(text, self.focused)
        if self.tor and text.strip() and not text.lstrip().startswith('/'):
            return 'project'
        q = text.strip().lower()
        if self.project is None:
            if kind in ('capability', 'list') or (q and q.split(maxsplit=1)[0] in PROJECT_COMMANDS):
                return 'blocked'
            if kind == 'project':
                # General coding questions still work without a workspace.
                local = (FILE.search(q) or re.search(
                    r'\b(?:this|current|my|these|our|local|here|your|access|open|read|list|scan|search)\b', q))
                return 'blocked' if local else 'chat'
        return kind

    def explanation(self):
        return ['I can’t read or edit local project files. '+self.reason,
                'Run ga1a inside a project folder and allow access.']

    def permissions(self):
        if self.project is None:
            print(blue('  Chat only')+'  ·  Local project access off')
            print('  '+self.reason)
        else:
            mode = 'Trusted' if self.grant else 'This session only'
            print(blue('  Project')+'  ·  '+mode)
            print('  Folder   '+folder_trust.display_path(self.project.ws.root))
            policy = 'Auto-share relevant excerpts with Jetson' if self.grant or self.tor else 'Ask before sharing'
            print('  '+policy+'  ·  /remember  /undo  /untrust')
            self.write_status()

    def write_status(self):
        enabled = self.project.auto_write
        label = colour('WRITE ENABLED', 196) if enabled else 'ASK BEFORE SAVING'
        print('  '+label+r'  ·  \write to turn automatic saves '+('off' if enabled else 'on'))

    def toggle_write(self, arg):
        self.check_permission()
        if arg not in ('', 'on', 'off'):
            raise ValueError(r'Use \write, \write on or \write off.')
        enabled = arg == 'on' if arg else not self.project.auto_write
        if self.grant:
            self.grant.set_automatic(enabled)
        self.project.auto_write = enabled
        self.write_status()

    def reminder(self):
        if self.project:
            try:
                self.check_permission()
                project_memory.show(self.project)
            except (OSError, ValueError):
                print('  Could not open the local project note. Use /status to check access.')

    def coding_hint(self):
        if self.default_profile == 'ista64':
            return r'For coding, try ISTA. Type \model and choose 4.'
        return CODING_HINT

    def model_menu(self):
        active = {'ista': 'ISTA 8K', 'ista32': 'ISTA 32K', 'ista64': 'ISTA 64K', 'qwen4': 'Qwen4'}[self.model]
        print(blue('  Model selection') + '    Active · ' + active)
        print('  1  Qwen4   32K · Faster replies            /model qwen4')
        print('  2  ISTA     8K · Small context             /model ista')
        if self.default_profile == 'ista64':
            print('  3  ISTA    32K · FP16 cache                /model ista32')
            print('  4  ISTA    64K · Q8 cache                  /model ista64 (default)')
        else:
            print('  3  ISTA    32K · Recommended for coding    /model ista32 (default)')
        print('  Switching models also switches between the Qwen4 and ISTA harnesses.')
        print('  Multi-file Python replay at 4,096 thinking tokens · ISTA 8/9 · Qwen4 4/9')
        print('  ISTA starts on Quick. For harder tasks, try /think deep.')
        print('  ISTA sizes share one chat. Qwen4 has its own. Switching clears project context.')
        if self.resident:
            print(f'  ISTA {self.default_profile[4:]}K stays loaded with its text API. Other models are temporary and renew API keys.')
        else:
            print('  ISTA pauses the browser and API. Returning to Qwen4 renews their keys.')

    def models(self, name):
        target = name.casefold()
        if not target:
            self.model_menu()
            target = input('  Choose a number, or Enter to keep the current model > ').strip().casefold()
            if not target:
                return
        target = {'1':'qwen4', '2':'ista', '3':'ista32', '4':'ista64'}.get(target, target)
        if target == 'ista64' and self.default_profile != 'ista64':
            raise ValueError('Upgrade the resident installation for 64K.')
        if target not in ('qwen4', *ISTA_PROFILES):
            raise ValueError('Use /model to see available profiles.')
        if target == self.model:
            self.status()
            return
        if self.link.pending:
            raise ValueError('Resolve the pending clarification before switching models.')
        if target == 'qwen4':
            print('  Restoring Qwen4 and its gateway…', flush=True)
        elif self.resident:
            size = ISTA_PROFILES[target][0] // 1024
            print(f'  Connecting to ISTA {size}K…' if target == self.default_profile else
                  f'  Loading ISTA {size}K…', flush=True)
        elif self.model == 'qwen4':
            print('  Loading ISTA. Browser and API will pause. Use ga1a --qwen4 to keep them online.', flush=True)
        else:
            print('  Reloading ISTA with this chat…', flush=True)
        if self.link.request('model', target) != target:
            raise ConnectionError('Model switch unconfirmed. Reopen ga1a and check /status.')
        if self.model == 'qwen4':
            self.original = self.live, self.direct, self.thinking
            self.live = self.live if self.ista_live is None else self.ista_live
            self.direct, self.thinking = self.live, self.ista_thinking
        elif target == 'qwen4':
            self.ista_live, self.ista_thinking = self.live, self.thinking
            self.live, self.direct, self.thinking = self.original
            print('  Browser and API keys renewed.')
        if self.thinking == 'ultra' and target == 'ista':
            self.thinking = 'short'
            print('  Ultra needs 32K or 64K. Using Standard on ISTA 8K.')
        self.model = target
        self.harness = harness if target == 'qwen4' else ista_harness
        self.last_reply = self.link.page = None
        self.focused = False
        if self.project:
            # Discard the outgoing project context. Preserve the trusted file boundary and backups.
            session = Project if self.harness is harness else ista_harness.Project
            enabled = self.project.auto_write
            self.project = session(self.project.ws, self.infer, trusted=self.grant is not None)
            self.project.auto_write = enabled
        self.status()

    def status(self):
        if self.model == 'qwen4':
            print(blue('  Qwen4 · Faster replies · /model for coding options'))
        else:
            size = f'{ISTA_PROFILES[self.model][0] // 1024}K'
            print(blue(f'  ISTA {size} · /model qwen4 to return'))
        print('  Harness   /   '+self.harness.NAME)
        if self.harness is ista_harness and self.project and self.link.paired is True:
            print('  /pair first.py second.py TASK   ·   Review both edits')
        self.link.request('status', self.thinking)
        if self.model != 'qwen4':
            self.thinking_options()
        if self.model in ('ista32', 'ista64'):
            print('  Reading new text can take several minutes. Keep unchanged material at the start.')
        self.permissions()
        controls = '/files    /find words    ' if self.project else ''
        if self.model == 'qwen4':
            controls += '/doctor  '
        print(blue('  /help  /model  /play  /prompts  '+controls+'/status  /new  /exit'))
        self.show_mode()

    def thinking_options(self):
        print('  /think quick     Direct chat · Standard for project work and repairs')
        print('  /think standard  512   ·   /think deep  4,096   ·   /think ultra  8,192 (32K or 64K)')
        print('  Ultra has not been benchmarked. Use /think off to disable thinking for all tasks.')

    def show_mode(self):
        if self.live:
            print(blue('  '+('Fast' if self.direct else 'Checked')+' · Drafts on Jetson · /live off to disable'))
        else:
            print('  Preview off · Send on Enter.')

    def new_file(self, name, task=None, prefix=''):
        self.check_permission()
        if self.link.pending:
            raise ValueError('Resolve the pending clarification first.')
        ws = self.project.ws
        with ws.new_target(name):
            print(blue('  New file · ')+clean(str(ws.root / name))+' · Folder writable', flush=True)
        if task is not None:
            self.last_reply = self.link.page = None
            limit = '3,072' if self.model == 'ista' else '8,192'
            print(blue('  Generating '+clean(name)+' · up to '+limit+' output tokens…'), flush=True)
            prompt = self.harness.guidance(prefix, task) + creation.prompt(name, task)
            self.last_reply = self.infer(prompt, operation='create')
            self.link.page = terminal.html_page(self.last_reply)
        content = creation.contents(name, self.last_reply or self.link.page)
        self.check_permission()
        print(blue('  Creating '+clean(name) if self.project.auto_write else '  Review before saving'))
        for line in content.splitlines():
            print('  + '+clean(line))
        question = '  Create '+clean(name)+' in this folder? [y/N] '
        if not self.project.auto_write and input(question).strip().lower() not in ('y','yes'):
            print('  Cancelled. No file created. Use /save NAME to review another filename.')
            return
        path = ws.create(name, content, approved=True)
        self.project.reset()
        self.project.focus = name
        self.focused = True
        print(blue('  Created ')+clean(str(path)))

    def turn(self, text, draft=None):
        q = text.strip()
        kind = self.intent(q)
        if draft and (kind != 'chat' or not q or q != draft.text.strip()):
            draft.cancel()
        if not q:
            return
        limit = 256 * 1024 if self.model == 'ista64' and kind == 'chat' else 65536
        if len(q.encode()) > limit:
            if draft:
                draft.cancel()
            raise ValueError('Use a shorter question.')
        self.mode = draft.thinking if draft else self.thinking
        parts = q.split(maxsplit=1)
        cmd, arg = parts[0].casefold(), parts[1] if len(parts) > 1 else ''
        prefix, task = harness.split(q)
        if q in ('/', '/prompts') or kind == 'harness':
            print(harness.HELP)
            return
        if prefix and self.link.pending:
            raise ValueError('Resolve the pending question before choosing a prompt.')
        if cmd in ('/write', r'\write'):
            self.toggle_write(arg.lower())
            return
        if cmd in ('/model', r'\model'):
            self.models(arg)
            return
        if self.recommend_ista(q, kind):
            if not draft or not draft.hint_shown:
                print(blue('  '+self.coding_hint()), flush=True)
            self.suggested = True
        if self.mode == 'quick' and (kind in ('project', 'create') or cmd in ('/tor','/project','/pair','/pair-fix','/repair')):
            # Preserve the measured repair budget. Explicit Off remains an opt-out.
            self.mode = 'short'
        if cmd in ('/pair', '/pair-fix'):
            if self.harness is not ista_harness:
                raise ValueError('Two-file proposals require /model ista, /model ista32 or /model ista64.')
            self.check_permission()
            if cmd == '/pair-fix':
                self.check_pair()
                self.last_reply = self.link.page = None
                if self.project.fix_saved_pair(arg, lambda p: self.infer(p, operation='pair'),
                                               self.check_permission, tor=self.tor):
                    self.focused = True
                return
            targets, question = ista_harness.explicit_pair(arg)
            self.pair(targets, question, explicit=True)
            return
        if cmd == '/repair':
            if self.model not in ('ista32', 'ista64') or self.mode == 'off':
                raise ValueError('Use /model ista32 or /model ista64 with thinking enabled for /repair.')
            if self.link.pending:
                raise ValueError('Resolve the pending question before a standalone repair.')
            prompt, signature = ista_harness.ista_turn(arg)
            if not signature:
                raise ValueError('Paste the function signature, its code and the requirements after /repair.')
            self.last_reply = self.link.page = None
            self.link.request('repair', [prompt, self.mode])
            return
        if self.model != 'qwen4' and cmd == '/doctor' and not (self.model == self.default_profile and self.resident):
            raise ValueError('Use /model qwen4 first. ISTA has exclusive use of the Jetson.')
        if q == '/untrust':
            self.untrust()
            return
        if kind == 'blocked':
            print(blue('  Chat only  ')+ ' '.join(self.explanation()))
            return
        if self.project is not None and kind != 'chat':
            self.check_permission()
        ws = self.project.ws if self.project else None
        if cmd == '/tor':
            if self.link.pending:
                raise ValueError('Resolve the pending question first.')
            if arg == 'off':
                self.tor = self.focused = False
                self.project.reset()
                print('  Tor mode off.')
                return
            from ga1a_os.project import tor_profile
            tor_profile(ws)
            if not self.tor:
                self.project.reset()
            self.tor = True
            print(blue('  Tor · TOR.md loaded. Relevant excerpts and recent project history go to Jetson automatically.'))
            self.write_status()
            print('  /tor off to leave.')
            if not arg:
                return
            cmd = '/project'
        if q == '/play':
            if self.link.pending:
                raise ValueError('Answer the pending clarification before starting Moon Duel.')
            from ga1a_os import moon
            if self.model == 'qwen4':
                moon.play()
            else:
                moon.play(link=self.link)
        elif q == '/doctor':
            doctor.run(project='Trusted' if self.grant else 'This session only' if self.project else 'Chat only')
        elif q == '/undo':
            if self.project.undo():
                self.focused = False
        elif cmd == '/remember':
            project_memory.remember(self.project, arg.strip())
        elif q == '/forget':
            project_memory.forget(self.project)
            self.project.reset()
            self.focused = False
        elif q == '/resume':
            if self.link.pending:
                raise ValueError('Answer the pending clarification before resuming a project.')
            question = project_memory.resume(self.project)
            if question:
                self.check_permission()
                self.last_reply = self.link.page = None
                self.project.turn(question, read_only=True)
                self.focused = self.project.focus is not None
        elif cmd in ('/undo', '/forget', '/resume', '/doctor'):
            print('  Use '+cmd+' on its own.')
        elif q == '/new':
            self.tor = False
            self.link.request('new')
            self.last_reply = self.link.page = None
            if self.project:
                self.project.reset()
            self.focused = False
            self.idea = 0
            print('  Conversation and file context cleared.')
        elif q == '/status':
            self.status()
        elif kind == 'create':
            self.new_file(creation.target(task), task, prefix)
        elif cmd == '/save' and arg:
            self.new_file(arg)
        elif q == '/save':
            if self.link.page:
                path = self.save(base64.b64encode(self.link.page.encode()))
                print(blue('  Saved to ')+clean(str(path)))
            else:
                print('  Ask for one complete HTML page, then use /save.')
        elif cmd == '/think':
            value = arg.lower() or ('short' if self.thinking in ('off','quick') else 'off')
            value = 'short' if value == 'on' else value
            if self.model != 'qwen4':
                value = 'short' if value == 'standard' else value
                if value == 'ultra' and self.model == 'ista':
                    raise ValueError('Ultra requires /model ista32 or /model ista64.')
                if value != 'off' and value not in ista_modes(self.model):
                    raise ValueError('Use /think quick, /think standard, /think deep, /think ultra or /think off.')
                context = ISTA_PROFILES[self.model][0]
                budget, reply = ista_limits(context, value)
                self.thinking = value
                print(blue(f'  Thinking {thinking_label(value)} · {budget:,} reasoning · {context-reply:,} input'))
                if value == 'ultra':
                    print('  Ultra has not been benchmarked and may take several minutes.')
                return
            if value not in THINKING:
                raise ValueError('Use /think off, /think short or /think full.')
            self.thinking = value
            print(blue('  Thinking '+value))
        elif cmd == '/live':
            if self.model != 'qwen4' and arg == 'checked':
                raise ValueError('Use /live fast on ISTA. Checked preview requires /model qwen4.')
            if arg not in ('on','fast','checked','off'):
                raise ValueError('Use /live fast, /live checked or /live off.')
            self.live = self.capable and arg != 'off'
            self.direct = self.live and arg != 'checked'
            self.show_mode()
        elif kind == 'visibility':
            name = visibility_path(task)
            try:
                ws.read(name)
            except (OSError, ValueError):
                print('  '+clean(name)+' is missing or unavailable in this folder.')
            else:
                print(blue('  Yes. ')+clean(name)+' is readable in this folder.')
                self.project.focus = name
                self.project.related = ()
                self.focused = True
        elif kind == 'capability':
            print(blue('  Yes. ')+ 'I can search this folder, create text files and propose edits to existing text files.')
            self.permissions()
        elif q == '/files' or kind == 'list':
            names = ws.files()
            print(blue(f'  {len(names)} eligible files'+(' (limited search)' if ws.truncated else '')))
            for name in names[:40]:
                print('    '+clean(name))
            if len(names)>40:
                print('  Showing the first 40. Try /find words.')
        elif cmd == '/open':
            file = ws.read(arg)
            print(clean(file.text))
            self.project.focus = file.name
            self.project.related = ()
            self.focused = True
        elif cmd == '/find':
            for file, n in ws.search(arg):
                print(clean(f'  {file.name}:{n}  '+file.text.split('\n')[n-1][:120]))
            if ws.truncated:
                print('  Search limited. Try a smaller project folder.')
        elif kind == 'project' or cmd == '/project':
            if self.link.pending:
                raise ValueError('Answer the pending clarification before sharing project files.')
            question = arg if cmd == '/project' else task
            if not question:
                raise ValueError('Try /project followed by your question.')
            self.last_reply = self.link.page = None
            # A short answer to a project clarification can specify a requested value.
            replying = (self.focused and self.project.history and '?' in self.project.history[-1][1]
                        and '?' not in question and not re.match(
                            r"(?i)^(?:do not|don['’]t|no|never|why|where|how|can|explain|show|read|what|which)\b",question)
                        and not re.search(r'(?i)\b(?:without|read.only|never|unchanged only)\b',question)
                        and (re.search(r'#[0-9a-fA-F]{3,8}\b', question) or CODE.search(question)))
            if self.harness is ista_harness and not prefix:
                targets = ista_harness.requested_pair(question)
                if targets:
                    self.pair(targets,question)
                    return
            guide = self.harness.guidance(prefix, question)
            self.project.turn(question, choice=bool(replying), guidance=guide,
                              files_first=self.model in ('ista32', 'ista64') and self.link.prefix is True,
                              tor=self.tor)
            self.focused = self.project.focus is not None
        elif kind == 'command':
            if q not in ('/help', '/about', '/update', '/update on', '/update off', '/changelog'):
                print('  Unknown command. Try /help or /prompts.')
                return
            if self.model != 'qwen4' and q in ('/help','/about'):
                self.model_menu()
                print('  /play   Moon Duel against ISTA    /live fast   Live drafts    /live off   Wait for Enter')
                if self.project and self.link.paired is True:
                    print('  /pair first.py second.py TASK   ·   Include supporting paths in the task.')
                    print('  /pair-fix FAILURE   ·   Report a failing case after saving a pair')
                if self.model in ('ista32', 'ista64'):
                    print('  /repair   Paste a standalone function and requirements · no file access')
                self.thinking_options()
                print('  /new   Clear ISTA chat    /status    /exit')
            else:
                self.link.request('guide',q)
            if q in ('/help','/about'):
                print(harness.HELP)
                if self.model == 'qwen4':
                    print('  /model    Choose Qwen4 for speed or ISTA for coding repairs')
                    print('  /play     Moon Duel against Qwen4   ·   Esc to return')
                    print('  /doctor   Check connection, model and device health')
                self.permissions()
                if self.project:
                    print('  Create a Python file named hello.py · /save NAME   Save the last reply here')
                    print(blue('  /files   /project question   /untrust to switch to chat only'))
                    print('  /tor [task]   Auto-share relevant excerpts with Jetson   /tor off   Leave')
                    print('  /remember [note]   Save a local reminder   /resume   Review it   /forget   Delete it')
                    print(HELP)
                else:
                    print('  '+self.explanation()[1])
        else:
            self.last_reply = self.link.page = None
            self.last_reply = self.link.request('chat', self.chat_data(q, self.mode))
            self.focused = False
            if self.project:
                self.project.focus = None
                self.project.related = ()
            self.idea += 1
            if self.link.page:
                print(blue('  Type /save to save this page to your Desktop.'))
                if self.project:
                    print('  /save NAME.html   Create a file in this folder.')


def main(save, *, chat_only=False, original=False):
    terminal.welcome('Jetson Orin NX   /   Workstation')
    capable = (os.name == 'posix' and os.getenv('TERM', 'dumb') != 'dumb'
               and sys.stdout.encoding.lower() == 'utf-8')
    if capable:
        from ga1a_os import composer
    try:
        import readline
        readline.set_auto_history(False)
    except ImportError:
        pass
    ws, grant, reason = folder_trust.choose(Path.cwd(), chat_only=chat_only)
    with connection() as link:
        app = Session(ws, link, save, capable, grant=grant, reason=reason)
        resident = app.resident
        if original:
            if resident:
                print('  Loading Qwen4 and its gateway. This can take a minute…', flush=True)
                if link.request('model', 'qwen4') != 'qwen4':
                    raise ConnectionError('Could not confirm Qwen4.')
            app.status()
        else:
            try:
                app.models(app.default_profile)
            except ValueError as exc:
                if resident or app.model != 'qwen4':
                    raise
                print('  ISTA unavailable. Keeping Qwen4. '+clean(str(exc)))
                app.status()
        app.reminder()
        while True:
            try:
                draft = Draft(app) if capable else None
                line = (composer.read_prompt(draft, highlight=harness.command) if draft else
                        input(blue('  Project > ' if app.project else '  Chat only > ')))
                if line.strip() == '/exit':
                    break
                app.turn(line, draft)
            except (EOFError, KeyboardInterrupt):
                print()
                break
            except ConnectionError:
                raise
            except (ValueError, OSError) as exc:
                print('  '+clean(str(exc)))
        if resident:
            if app.model != app.default_profile:
                print(f'  Restoring resident ISTA {app.default_profile[4:]}K…', flush=True)
                if link.request('detach') != app.default_profile:
                    raise ConnectionError('Check ISTA recovery with ga1a doctor.')
        elif app.model != 'qwen4':
            print('  Restoring Qwen4 and its gateway…', flush=True)
            if link.request('model', 'qwen4') != 'qwen4':
                raise ConnectionError('Check Qwen4 recovery with ga1a doctor.')
            print('  Qwen4 ready. Browser and API keys renewed.')
        return 0
