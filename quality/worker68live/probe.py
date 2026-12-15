"""Adapter qualification, staged as client.py in the guarded trial directory."""
from ga1a_worker.provider import LocalModel
import json

if __name__ == '__main__':
    model = LocalModel()
    query = [dict(role='system', content='Return only the requested result, without explanation or formatting.'),
             dict(role='user', content='The header is "unit,section,id". Give only the third field name.')]
    prepared = model.prepare(query, max_tokens=512, thinking=128)
    text, stats = model.complete(prepared)
    ok = text.strip() == 'id' and prepared.context == 32768 and stats.get('tokens', 0) > 0
    print(json.dumps(dict(qualified=ok, usage=stats)))
    if not ok:
        raise SystemExit('Check adapter qualification')
