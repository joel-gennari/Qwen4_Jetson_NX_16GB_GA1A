"""Opt-in HTTPS access for one user. Both upstream servers stay on loopback."""
import argparse
from contextlib import closing, contextmanager, nullcontext
from http.client import HTTPSConnection
from ipaddress import IPv4Address
import os
from pathlib import Path
import secrets
import signal
import sqlite3
import ssl
from string import Template
import subprocess
import sys
import threading
import time

import server
import editor
import resident
import power


def address(value):
    ip = IPv4Address(value)
    first, second = ip.packed[:2]
    if (ip.is_loopback or first == 10 or (first == 172 and 16 <= second <= 31)
            or (first, second) == (192, 168)):
        return str(ip)
    raise argparse.ArgumentTypeError('Choose a private LAN IPv4 address or loopback.')


def project(path):
    root = Path(path).expanduser().resolve(strict=True)
    top = subprocess.check_output(['git', '-C', root, 'rev-parse', '--show-toplevel'], text=True)
    if Path(top.rstrip('\n')).resolve() != root:
        raise ValueError('Specify the Git root explicitly to avoid sharing a larger checkout.')
    try:
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute("CREATE VIRTUAL TABLE probe USING fts5(t, content='', contentless_delete=1)")
    except sqlite3.Error as ex:
        raise ValueError('Project search needs Python with SQLite 3.43+ and FTS5.') from ex
    return root


def configuration(http, ip, api_key, port=8443, model_port=8094, editor_port=8095):
    ip = address(ip)
    http.host = f'{ip}:{port}'
    http.origin = 'https://' + http.host
    # Send the configuration via stdin only. No admin listener, autosave or HTTP redirect.
    template = Template(Path(__file__).with_name('Caddyfile.template').read_text())
    return template.substitute(ip=ip, origin=http.origin, api_key=api_key,
                               browser_key=http.key, chat_port=http.server_port,
                               model_port=model_port, editor_port=editor_port)


def wait_ready(proxy, ip, port, ca):
    # Verify the new certificate before displaying credentials.
    for _ in range(100):
        if proxy.poll() is not None:
            raise OSError('Caddy exited. Check the address and port.')
        try:
            context = ssl.create_default_context(cafile=str(ca))
            with closing(HTTPSConnection(ip, port, context=context, timeout=1)) as conn:
                conn.request('GET', '/')
                if conn.getresponse().status == 200:
                    return
        except OSError:
            pass
        time.sleep(.1)
    raise OSError('HTTPS did not become ready.')


@contextmanager
def gateway(http, ip, port=8443, model_port=8094, *, idle=True, notify=None):
    api_key = secrets.token_urlsafe(32)
    gate = http.chat.review_gate
    gate.port = model_port
    with editor.serve(api_key, model_port=model_port, idle=idle, notify=notify,gate=gate) as api:
        config = configuration(http, ip, api_key, port, model_port, api.server_port)
        with proxy_server(http, ip, port, config) as (proxy, ca):
            http.review_link = f"{http.origin}{editor.PANEL}#{api.review_key}"
            yield proxy, api_key, ca


@contextmanager
def proxy_server(http, ip, port, config):
    storage = Path.home() / '.local/share/qwen4/https'
    ca = storage / 'caddy/pki/authorities/local/root.crt'
    env = dict(os.environ, XDG_DATA_HOME=str(storage), XDG_CONFIG_HOME=str(storage))
    with subprocess.Popen(['caddy', 'run', '--config', '-', '--adapter', 'caddyfile'],
                          env=env, stdin=subprocess.PIPE, text=True) as proxy:
        try:
            threading.Thread(target=http.serve_forever, daemon=True).start()
            proxy.stdin.write(config)
            proxy.stdin.close()
            wait_ready(proxy, ip, port, ca)
            yield proxy, ca
        finally:
            if proxy.poll() is None:
                proxy.terminate()
            http.shutdown()


def stop(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ip', type=address, help='Private IPv4 address of this host')
    parser.add_argument('--project', type=Path, help='Enable search and notes for this Git root')
    parser.add_argument('--resident',action='store_true',help='Hold a private 32K session with switchable drafting')
    parser.add_argument('--no-idle-review',action='store_true',help='Disable Cline idle checks')
    args = parser.parse_args()
    if not sys.stdout.isatty():
        parser.error('Run interactively to keep credentials out of logs.')
    os.umask(0o077)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    try:
        root = project(args.project) if args.project else None
        if args.resident:
            server.JETSON = resident.URL
        with resident.session() if args.resident else nullcontext() as session, \
                server.serve(root, power_reader=power.local_reader(), session=session) as http, \
                gateway(http, args.ip, model_port=18094 if args.resident else 8094,
                        idle=not args.no_idle_review,notify=editor.notify) as (proxy, key, ca):
            if not args.no_idle_review:
                print(f'Cline review link      {http.review_link}')
            print(f'Public CA certificate  {ca}')
            print(f'Browser link           {http.origin}/#{http.key}')
            print(f'GA1A editor API        {http.origin}{editor.BASE}   Model qwen4')
            print(f'Raw API base           {http.origin}/v1   Model qwen4')
            print(f'API key                {key}')
            print('Keep links and credentials private. Press Control-C to end access.')
            if session is None:
                return proxy.wait()
            while session.poll() is None and proxy.poll() is None:
                time.sleep(1)
            return 1
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as ex:
        parser.error(str(ex))
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    sys.exit(main())
