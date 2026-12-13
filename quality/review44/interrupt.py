"""One guarded live client. Inspect slot state and timing only, never run model output."""
import json
import threading
import time
from review_transport import Request


def now():
    return time.monotonic()


def foreground():
    body = dict(model='qwen4',messages=[dict(role='user',content='Reply only OK.')],
                stream=True,max_tokens=16,temperature=0,cache_prompt=False,seed=1,
                chat_template_kwargs={'enable_thinking':False})
    start = now()
    def read(stream):
        first = None
        for raw in stream:
            if raw.startswith(b'data: {'):
                for item in json.loads(raw[6:]).get('choices',[]):
                    if item.get('delta',{}).get('content'):
                        first = first or now()
        return first-start
    return Request(8094).request('v1/chat/completions',body,read)


def active():
    slot, = Request(8094).request('slots')
    return slot['is_processing']


def interrupted(phase,i):
    req = Request(8094)
    entered = threading.Event()
    finished = threading.Event()
    def read(stream):
        for raw in stream:
            if raw.startswith(b'data: {') and json.loads(raw[6:]).get('choices'):
                entered.set()
            req.check()
    req.read = read
    def task():
        try:
            req.infer('Review these notes for logical errors.\n'+
                      ('row '+str(i)+' test record.\n')*(1200 if phase=='prompt' else 4)+
                      'Give 80 numbered examples.')
        except Exception:
            if not req.cancelled():
                raise
        finally:
            finished.set()
    worker = threading.Thread(target=task)
    worker.start()
    deadline = now()+30
    while not active():
        if finished.is_set() or now()>deadline:
            raise RuntimeError('Missed slot')
        time.sleep(.02)
    if phase=='generation':
        assert entered.wait(12)
    assert not finished.is_set() and entered.is_set()==(phase=='generation')
    start = now()
    req.stop()
    worker.join(2)
    assert not worker.is_alive()
    while active():
        if now()-start>90:
            raise RuntimeError('Release timeout')
        time.sleep(.025)
    idle = now()-start
    return idle, idle+foreground()


def main():
    foreground()
    for phase in ('prompt','generation'):
        for i in range(3):
            if i%2==0:
                control=foreground()
            idle,elapsed=interrupted(phase,i)
            if i%2:
                control=foreground()
            print(json.dumps(dict(phase=phase,pair=i+1,idle_s=round(idle,3),first_s=round(elapsed,3),
                                  control_s=round(control,3),extra_s=round(elapsed-control,3))),flush=True)


if __name__=='__main__':
    main()
