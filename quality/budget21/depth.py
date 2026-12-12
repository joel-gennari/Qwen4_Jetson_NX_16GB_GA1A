"""Generate the guarded three-pair replay from the original Round 20 launcher."""
import argparse
import json
from pathlib import Path

from quality.budget21.run import payload
from quality.round19.prepare import read

OLD = Path(__file__).resolve().parents[1]/'loop20'
ORDER = ('01','03','13','11','21','23')


def build(private, dest):
    jobs = [j for j in read(private/'next.jsonl') if j['budget']==512]
    if len(jobs)!=3:
        raise ValueError('Expected all three Round 21 corrections')
    requests = [(j['name'],payload(j['text'],512)) for j in jobs]
    shell = (OLD/'run').read_text()
    client = (OLD/'trial.py').read_text()
    def replace(text, before, after):
        if text.count(before)!=1:
            raise ValueError('Check the Round 20 source')
        return text.replace(before,after)
    shell = replace(shell,'01 02 03 12 13 11 23 21 22',' '.join(ORDER))
    shell = replace(shell,'== 4 ]]','== 1 ]]')
    shell = replace(shell,'    ./serve IQ1_M','    started=$SECONDS\n    ./serve IQ1_M')
    shell = replace(shell,'            python3 -B', '            echo "$((SECONDS-started))" >"$prefix.load"\n            python3 -B')
    client = replace(client,'len(requests) != 12','len(requests) != 3')
    client = replace(client,'requests[block*4:block*4+4]','requests[block:block+1]')
    client = replace(client,"first = stop = timing = None","observed = False\n            first = stop = timing = None")
    client = replace(client,"raise RuntimeError('Unexpected thinking')","observed = True")
    client = replace(client,'if not timing or','if not observed or not timing or')
    client = replace(client, '            row = dict(name=name,', '''            body = json.dumps(dict(content=final,add_special=False)).encode()
            token_req = urllib.request.Request('http://127.0.0.1:18094/tokenize',body,
                                               {'Content-Type':'application/json'})
            with LOCAL.open(token_req,timeout=5) as response:
                answer_tokens = len(json.load(response)['tokens'])
            row = dict(name=name, observed=observed, answer_tokens=answer_tokens,''')
    dest.mkdir()
    for name, data in (('trial.py',client),('run',shell),('requests.json',json.dumps(requests))):
        (dest/name).write_text(data)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('private',type=Path)
    parser.add_argument('destination',type=Path)
    args = parser.parse_args()
    build(args.private,args.destination)
