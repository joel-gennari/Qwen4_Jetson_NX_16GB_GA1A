"""One guarded session, rotating ordinary and direct replies without a model restart."""
import json
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'chat'))
import resident
import server


def check():
    server.JETSON=resident.URL
    start=time.monotonic()
    rows=[]
    with resident.session() as process:
        load=time.monotonic()-start
        for i,(a,b) in enumerate([(37,46),(28,31),(43,56)]):
            for mode in (('direct','off') if i==1 else ('off','direct')):
                chat=server.Chat(None,session=process)
                events=[]
                text=f'What integer does Python print for print(sum([{a}, {b}]))? Reply with just the integer.'
                chat.ask(text,'off',events.append,lab=mode)
                result=events[-1]
                if (chat.history[-1]['content'].strip()!=str(a+b) or result['done']!='stop'
                        or result['lab']!=mode or result['thought'] or 'restoring' in result):
                    raise RuntimeError('Incorrect reply or dispatch')
                rows.append(dict(mode=mode,elapsed_s=result['elapsed'],cached=result['cached'],correct=True))
        end=time.monotonic()
    if process.returncode!=0:
        raise RuntimeError('Restoration failed')
    print(json.dumps(dict(load_s=round(load,2),restore_s=round(time.monotonic()-end,2),rows=rows)))


if __name__=='__main__':
    check()
