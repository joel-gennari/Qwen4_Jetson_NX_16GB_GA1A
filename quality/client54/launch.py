"""Separate integration probes for the shipped API and the restricted Claude launcher."""
import argparse
import json
import os
from pathlib import Path

from chat import claude_session, claude_protocol
from quality.client54.tasks import PROBE
from quality.client54.transport import Live
from quality.loop51.campaign import private, write


class Guarded:
    """The device verifies the real slot on every batch. No raw reasoning crosses SSH."""
    def __init__(self, live, work):
        self.live = live
        self.allowed = work/'project/fixture.txt'

    def __call__(self, path, payload=None):
        if path=='/slots':
            # The live guard checks this condition on both sides of each real request.
            return [dict(is_processing=False,n_ctx=32768)]
        if path==claude_protocol.COUNT:
            self.count = self.live(path[1:],payload)['data']['input_tokens']
            return dict(input_tokens=self.count)
        if path!=claude_protocol.MESSAGES:
            raise ValueError('Unexpected route')
        row = self.live('native-check',dict(payload,fixture=str(self.allowed)))
        events = claude_protocol.events(row['result'],self.count,row['usage']['output_tokens'])
        return [b'data: '+json.dumps(e).encode() for e in events]

    def cancel(self):
        pass


def verify(live, name):
    if name=='api':
        return live('ga1a',dict(check=True))['data']
    with claude_session.workspace(None,None) as work:
        def answer(text, resume):
            return claude_session.ask(work, PROBE.fixture.encode(),'synthetic',
                                      text+' Return only the value.',resume=resume,model=Guarded(live,work))
        return dict(first=answer(PROBE.target,False).strip()==PROBE.expected,
                    resumed=answer(PROBE.again,True).strip()==PROBE.second)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('client',choices=['api','launcher'])
    args = parser.parse_args()
    os.umask(0o077)
    root = private(args.work)
    api = Live(root)
    report = dict(client=args.client,guard=api.guards,requests=api.rows)
    try:
        report['checks'] = verify(api,args.client)
        print(report['checks'])
    finally:
        write(root/'result.json',report)
