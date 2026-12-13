"""One actual deadline and three alternating cold correction pairs."""
import hashlib
import json
from pathlib import Path
import signal
import sys
from time import monotonic, sleep
import urllib.request

FRAME = """Create scene data for a Three.js HTML illustration. Return ONLY one valid JSON array, no fence or prose. Each row is exactly ["name","shape","#RRGGBB",x,y,z,width,height,depth,rotationZDegrees]. Use only sphere (ellipsoid), box or cylinder. Dimensions are full sizes in world units, cylinders are upright. Use positive dimensions below 4, coordinates between -4 and 6. Each name is unique. Y is up. The ground is at y=0. Camera is in front on positive Z. The child faces the camera. The grip center is exactly [0.95,1.75,0]. Use the literal names below."""
CHILD = """Build a charming small child centered at x=0 with a large head, fully dressed in a teal sweater, dark shorts, and bright shoes. Include these parts with exact names: head, hair, leftEye, rightEye, mouth, sweater, shorts, leftArm, rightArm, leftHand, rightHand, leftLeg, rightLeg, leftShoe, rightShoe. Left is negative x. Eyes and smile on the front of the face. Head center near y=2.3, feet on ground. Right arm reaches out to the rightHand centered exactly at the grip. Give limbs correct lengths and rotations so they connect. Add a few fun details. No ground or background objects."""
KITE = """Build a colorful flying kite with a square thin box rotated 45 degrees named kite above and to the right of the child, a thin cylinder named string from the grip to the kite and a small tail named tail. Include a small handle named handle centered exactly at the grip."""
LIGHT = """Build a small glowing handheld lantern, its thin upright handle named handle centered exactly at the grip, a golden globe named bulb directly above the grip at [0.95,2.08,0] and a metal cap named cap on top of the bulb. Make only these three prop parts."""
TASK = {'base':CHILD+' Only the child. No held object.', 'kite':KITE+' Only the prop. No child.',
        'light':LIGHT+' Only the prop. No child.', 'restart':CHILD+' '+LIGHT, 'whole':CHILD+' '+KITE}
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def generate(stage, start, stream):
    question = FRAME+'\n'+TASK[stage]
    body = dict(model='qwen4', messages=[dict(role='user', content=question)], temperature=0,
                stream=True, seed=1, max_tokens=3072, cache_prompt=False,
                chat_template_kwargs={'enable_thinking':True}, reasoning_budget_tokens=512)
    request = urllib.request.Request('http://127.0.0.1:8094/v1/chat/completions', json.dumps(body).encode(),
                                     {'Content-Type':'application/json'})
    parts = []
    stop = timing = None
    thinking = False
    now = monotonic()
    signal.alarm(210)
    with HTTP.open(request,timeout=190) as response:
        for raw in response:
            if not raw.startswith(b'data: {'):
                continue
            event = json.loads(raw[6:])
            timing = event.get('timings') or timing
            for choice in event.get('choices', []):
                delta = choice.get('delta',{})
                thinking |= bool(delta.get('reasoning_content') or delta.get('reasoning'))
                parts.append(delta.get('content') or '')
                stop = choice.get('finish_reason') or stop
    signal.alarm(0)
    answer = ''.join(parts)
    if not timing or timing['cache_n'] or not thinking or not stop:
        raise ValueError('Unexpected telemetry')
    row = {k:timing[k] for k in ('prompt_n','predicted_n','predicted_ms','cache_n')}
    print(json.dumps(dict(row, stage=stage, start_s=round(now-start,5), wall_s=round(monotonic()-now,5),
                          thought=thinking, finish=stop, prompt_sha256=digest(question),
                          answer_sha256=digest(answer))), flush=True)
    print(json.dumps(answer), file=stream, flush=True)


if __name__ == '__main__':
    with (Path(sys.argv[1])/'scene.private').open('x') as stream:
        start = monotonic()
        for stage in ('base', 'kite'):
            generate(stage, start, stream)
        sleep(max(0, 180+start-monotonic()))
        for stage in ('light','restart','restart','light','light','restart','whole'):
            generate(stage, start, stream)
