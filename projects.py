"""Local repository registry. Store paths outside the checkout. Bench never calls a model."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
for sub in ('index','project_context'):
    sys.path.insert(0,str(ROOT/sub))
from retrieval import retrieve
from scope import render_bundle


def settings():
    return Path.home()/'.config/qwen4/projects.json'


def valid(alias):
    return isinstance(alias,str) and re.fullmatch('[a-zA-Z][a-zA-Z0-9_-]{0,39}',alias)


def registry():
    path=settings()
    if not path.exists(): return {}
    if path.is_symlink() or path.stat().st_mode & 0o077 or path.stat().st_uid!=os.getuid():
        raise ValueError('Use a private projects.json owned by this account with permissions 0600.')
    data=json.loads(path.read_text())
    if not isinstance(data,dict) or any(not valid(k) or not isinstance(v,str) or not Path(v).is_absolute()
                                       for k,v in data.items()):
        raise ValueError('Invalid local registration.')
    return data


def resolve(folder):
    root=Path(folder).expanduser().resolve(strict=True)
    top=subprocess.check_output(['git','-C',str(root),'rev-parse','--show-toplevel'],
                                text=True,stderr=subprocess.DEVNULL).rstrip('\n')
    if root!=Path(top).resolve(): raise ValueError('Choose the root of a Git checkout.')
    return root


def register(alias,folder):
    if not valid(alias): raise ValueError('Use a short alias starting with a letter.')
    data=registry()
    data[alias]=str(resolve(folder))
    path=settings()
    path.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as stream:
        json.dump(data,stream,indent=2)
        stream.write('\n')
    os.replace(stream.name,path)


def bench(root,question):
    output=[]
    for budget,limit in [(10000,4),(46000,8)]:
        found=retrieve(root,question,budget,limit)
        body=render_bundle(root,found,question) if found['selection'] else ''
        row=dict(source_budget=budget,indexed=found['indexed_files'],refreshed=found['refreshed'],
                 excerpts=len(found['selection']),bytes=len(body.encode()),search_s=found['seconds'])
        if body and (Path.home()/'.local/share/qwen4/vocab.json').is_file():
            result=subprocess.run(['node',str(ROOT/'project_context/count.mjs')],input=body,
                                  capture_output=True,text=True,check=True)
            row['estimated_tokens']=json.loads(result.stdout)['source_tokens']
        output.append(row)
    return output


def choose(options):
    if not options: raise ValueError('First register a project with projects.py add.')
    script="""on run names
    set selected to choose from list names with prompt "Open a local project in Qwen4"
    if selected is false then return ""
    return item 1 of selected
end run"""
    return subprocess.check_output(['osascript','-e',script,*options],text=True).strip()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    commands=cli.add_subparsers(dest='action',required=True)
    commands.add_parser('list')
    add=commands.add_parser('add')
    add.add_argument('alias')
    add.add_argument('folder')
    commands.add_parser('chat').add_argument('alias',nargs='?')
    commands.add_parser('bench').add_argument('alias')
    opts=cli.parse_args()
    if opts.action=='add': return register(opts.alias,opts.folder)
    data=registry()
    if opts.action=='list':
        for name in sorted(data): print(name)
        return
    alias=opts.alias or choose(sorted(data))
    if not alias: return
    if alias not in data: raise ValueError('Unknown project. Run projects.py list.')
    root=resolve(data[alias])
    if opts.action=='chat':
        os.execl(str(ROOT/'Project-Chat.command'),'Project-Chat.command',str(root))
    question=input('Search question > ').strip()
    if not question: raise ValueError('Please enter a question.')
    print(json.dumps(bench(root,question),indent=2))


if __name__=='__main__':
    try:
        main()
    except (OSError,subprocess.CalledProcessError):
        sys.exit('Check your local repository, tool installation and access permissions.')
    except ValueError as exc:
        sys.exit(str(exc))
