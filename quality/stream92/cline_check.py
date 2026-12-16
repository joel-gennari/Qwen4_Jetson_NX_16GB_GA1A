"""Bridge exactly one disposable Cline request to a prepared, guarded test directory."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import secrets
import subprocess
import sys
import threading

from quality.client54 import cline

TASK = (
    'Return exactly COBALT92 as the result of attempt_completion. '
    'This is a connectivity test. No file reads, commands, progress list, or other actions are needed.'
)


class Bridge(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        size = int(self.headers['Content-Length'])
        if (
            self.path != '/v1/chat/completions'
            or self.server.used
            or not 0 < size < 512000
            or self.headers.get('Authorization') != 'Bearer ' + self.server.key
        ):
            return self.send_error(400)
        self.server.used = True
        data = self.rfile.read(size)
        if TASK not in json.dumps(json.loads(data)['messages']):
            return self.send_error(403)
        reply = subprocess.run(
            [
                'ssh',
                '-T',
                '-oControlPath=none',
                '-oBatchMode=yes',
                '-oStrictHostKeyChecking=yes',
                'jetson',
                'cd ~/qwen4/' + self.server.trial + ' && bash run-cline',
            ],
            input=data,
            capture_output=True,
            timeout=195,
        )
        if reply.returncode or not reply.stdout.startswith(b'data: '):
            return self.send_error(502)
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        self.wfile.write(reply.stdout)


def main(trial):
    if not re.fullmatch('stream92-[a-zA-Z0-9]{8}', trial):
        raise ValueError('Use the isolated trial name')
    with HTTPServer(('127.0.0.1', 0), Bridge) as server:
        server.trial, server.used, server.key = trial, False, secrets.token_urlsafe(32)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            result = cline.run(
                f'http://127.0.0.1:{server.server_port}',
                TASK,
                None,
                'Synthetic file.',
                timeout=210,
                key=server.key,
            )
        finally:
            server.shutdown()
        if not server.used or result['first'] != 'COBALT92':
            raise RuntimeError('No verified completion')
        print('Cline completion verified', result['first_s'], 's, fixture unchanged')


if __name__ == '__main__':
    main(sys.argv[1])
