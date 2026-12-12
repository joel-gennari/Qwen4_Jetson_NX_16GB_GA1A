"""Post hoc inventory retry in a clean temporary memory store. Never run generated code."""
import json
import os
from pathlib import Path
import sys
import tempfile
import server

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'jetson/lab'))
from sustained import jobs

note=('An order is (order_id, SKU, quantity). Validate uniqueness on the FIRST field. '
      'Two different orders for the same SKU are valid. Test both this and duplicate IDs across different SKUs.')
prompt=jobs['stock']+' Give a single Python code block with type hints, a docstring and six unittest cases including edge cases. Standard library only. No explanation.'

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp).resolve()
        os.environ['HOME']=str(home)
        repo=home/'example'
        repo.mkdir()
        server.Chat(repo).action(dict(op='save',text=note),lambda _:None)
        fresh=server.Chat(repo)
        rows=[]
        fresh.ask(prompt,'off',rows.append)
        assert note in rows[0]['context']['notes']
        print(json.dumps(dict(note=note,question=prompt,answer=fresh.transcript[0][1],**rows[-1])))
