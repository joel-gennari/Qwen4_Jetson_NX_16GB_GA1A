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

from ga1a_os import terminal
from ga1a_os.workspace import Workspace
from ga1a_os.project import Project, HELP, blue, clean, wants_edit
from ga1a_os.typing_preview import IDEAS, THINKING


def peer_command():
    # Only bundled code in argv. No user inputs, file paths, answers or credentials.
    script = pkgutil.get_data('ga1a_os', 'desktop_peer.py').decode()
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
        if kind == 'closed':
            raise ConnectionError('SSH session ended. Check ssh jetson and the owner service.')
        return kind, value

    def request(self, op, data=None):
        self.send(op, data)
        result = error = None
        while True:
            kind, value = self.read()
            if kind == 'done':
                self.pending = value
                if error:
                    raise ValueError(error)
                return result
            if kind == 'text':
                print(terminal.visible(value), end='', flush=True)
            elif kind == 'error':
                error = value
            elif kind == 'result' and op == 'project':
                result = value
            elif kind == 'page' and op == 'chat':
                self.page = value


FILE = re.compile(r'\b(?:[\w.-]+\.(?:mdx?|txt|[cm]?[jt]sx?|py|css|scss|html?|jsonc?|vue|go|rs|'
                  r'svelte|xml|java|php|rb|toml|sql|ya?ml|swift|cpp|h|sh)|makefile|dockerfile)\b', re.I)
SCOPE = re.compile(r'\b(?:files?|folders?|directories|directory|codebase|repo(?:sitory)?|checkout|'
                   r'(?:my|this|our|current|local|the) project)\b', re.I)
BUG = re.compile(r'\b(?:bug|broken|disappears?|missing|hidden|wrong|crash\w*|fails?|error|fix|debug|trace|'
                 r"doesn['’]?t|isn['’]?t|not working|won['’]?t)\b", re.I)
CODE = re.compile(r'\b(?:css|html|spa|component|button|page|route|stylesheet|sidebar|form|layout|'
                  r'function|class|module|header|footer|app|site|website|webpage|homepage|reset|screen|menu|link)\b', re.I)


def route(text, focused=False):
    """Cheap intent check on the user's words only. No directory access here."""
    q = ' '.join(text.lower().strip().split())
    if q.startswith('/'):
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


class Draft:
    """Display only frames for the exact revision of the current chat draft."""
    def __init__(self, app):
        self.app = app
        self.link = app.link
        self.thinking = self.link.pending or app.thinking
        self.text = ''
        self.sent = False
        self.frame = ('Live on Jetson', [terminal.IDEA_KEYS+'   Load or cycle ideas'])
        if self.link.pending:
            self.frame = ('Decision pending', ['Confirm, correct or cancel before continuing.'])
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
        self.frame = ('Cancelled', ['Enter sends normally.'])

    def cycle_thinking(self):
        if not self.link.pending:
            self.thinking = THINKING[(THINKING.index(self.thinking)+1) % len(THINKING)]
            self.update(self.text)

    def update(self, text):
        self.text = text
        kind = self.app.intent(text)
        if kind != 'chat' or not text.strip() or self.link.pending or len(text) > 4096:
            self.cancel()
            if kind == 'project':
                self.frame = ('Project', ['Enter to find relevant files. Review before sending.'])
            elif kind in ('command', 'list', 'capability'):
                self.frame = ('Command' if kind == 'command' else 'This folder', ['Press Enter to continue.'])
            elif self.link.pending:
                self.frame = ('Decision pending', ['Confirm, correct or cancel before continuing.'])
            else:
                self.frame = ('Live on Jetson', [terminal.IDEA_KEYS if not text else 'Send on Enter.'])
            if self.thinking != 'off':
                self.frame = (self.thinking.title()+' · '+self.frame[0], self.frame[1])
            return
        self.app.revision += 1
        self.sent = True
        self.frame = ('Live on Jetson', [''])
        self.link.send('draft', [self.app.revision, text, self.app.direct, self.thinking])

    def snapshot(self):
        while True:
            kind, data = self.link.read(0)
            if not kind:
                return self.frame
            if kind == 'frame' and self.sent and data[0] == self.app.revision:
                self.frame = data[1], [terminal.visible(line) for line in data[2]]


class Session:
    def __init__(self, workspace, link, save, capable):
        self.link, self.save, self.capable = link, save, capable
        self.live = self.direct = capable and link.live
        self.thinking = self.mode = 'off'
        self.idea = self.revision = 0
        self.focused = False
        self.project = Project(workspace, self.infer)

    def infer(self, prompt):
        if len(prompt.encode()) > 65536:
            raise ValueError('Too much context. Try /new and name a specific file.')
        result = self.link.request('project', [prompt, self.mode])
        if not result:
            raise ValueError('No complete project reply.')
        return result

    def intent(self, text):
        return route(text, self.focused)

    def status(self):
        self.link.request('status', self.thinking)
        print(blue('  Folder   ')+clean(str(self.project.ws.root)))
        print('  Chat normally or ask about a file. Review before sending or saving.')
        print(blue('  /help    /files    /find words    /new    /exit'))
        self.show_mode()

    def show_mode(self):
        if self.live:
            print(blue('  '+('Fast' if self.direct else 'Checked')+' · Drafts on Jetson · /live off to disable'))
        else:
            print('  Preview off · Send on Enter.')

    def turn(self, text, draft=None):
        q = text.strip()
        kind = self.intent(q)
        if draft and (kind != 'chat' or not q or q != draft.text.strip()):
            draft.cancel()
        if not q:
            return
        if len(q.encode()) > 65536:
            if draft:
                draft.cancel()
            raise ValueError('Use a shorter question.')
        self.mode = draft.thinking if draft else self.thinking
        cmd, _, arg = q.partition(' ')
        ws = self.project.ws
        if q == '/new':
            self.link.request('new')
            self.link.page = None
            self.project.reset()
            self.focused = False
            self.idea = 0
            print('  Conversation and file context cleared.')
        elif q == '/status':
            self.status()
        elif q == '/save':
            if self.link.page:
                path = self.save(base64.b64encode(self.link.page.encode()))
                print(blue('  Saved to ')+clean(str(path)))
            else:
                print('  Ask for one complete HTML page, then use /save.')
        elif cmd == '/think':
            value = arg.lower() or ('short' if self.thinking == 'off' else 'off')
            value = 'short' if value == 'on' else value
            if value not in THINKING:
                raise ValueError('Use /think off, /think short or /think full.')
            self.thinking = value
            print(blue('  Thinking '+value))
        elif cmd == '/live':
            if arg not in ('on','fast','checked','off'):
                raise ValueError('Use /live fast, /live checked or /live off.')
            self.live = self.capable and arg != 'off'
            self.direct = self.live and arg != 'checked'
            self.show_mode()
        elif kind == 'capability':
            print(blue('  Yes. ')+ 'I can search this folder and propose edits to existing text files.')
            print('  You review what goes to the Jetson and approve each change. Try /files.')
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
            question = arg if cmd == '/project' else q
            if not question:
                raise ValueError('Try /project followed by your question.')
            self.link.page = None
            # A short answer to a project clarification can specify a requested value.
            replying = (self.focused and self.project.history and '?' in self.project.history[-1][1]
                        and '?' not in question and not re.match(
                            r"(?i)^(?:do not|don['’]t|no|never|why|where|how|can|explain|show|read|what|which)\b",question)
                        and not re.search(r'(?i)\b(?:without|read.only|never|unchanged only)\b',question)
                        and (re.search(r'#[0-9a-fA-F]{3,8}\b', question) or CODE.search(question)))
            self.project.turn(question, choice=bool(replying))
            self.focused = self.project.focus is not None
        elif kind == 'command':
            self.link.request('guide',q)
            if q in ('/help','/about'):
                print(blue('  Project   /files   /project question'))
                print(HELP)
        else:
            self.link.page = None
            self.link.request('chat',[q, self.direct, self.mode])
            self.focused = False
            self.project.focus = None
            self.project.related = ()
            self.idea += 1
            if self.link.page:
                print(blue('  Type /save to save this page to your Desktop.'))


def main(save):
    ws = Workspace(Path.cwd())
    terminal.welcome()
    capable = (os.name == 'posix' and os.getenv('TERM', 'dumb') != 'dumb'
               and sys.stdout.encoding.lower() == 'utf-8')
    if capable:
        from ga1a_os import composer
    try:
        import readline
        readline.set_auto_history(False)
    except ImportError:
        pass
    with connection() as link:
        app = Session(ws, link, save, capable)
        app.status()
        while True:
            try:
                draft = Draft(app) if app.live else None
                line = composer.read_prompt(draft) if draft else input(blue('  You > '))
                if line.strip() == '/exit':
                    return 0
                app.turn(line, draft)
            except (EOFError, KeyboardInterrupt):
                print()
                return 0
            except ConnectionError:
                raise
            except (ValueError, OSError) as exc:
                print('  '+clean(str(exc)))
