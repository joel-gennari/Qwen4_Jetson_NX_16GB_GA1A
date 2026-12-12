"""Synthetic, out-of-glossary check of installed native embeddings."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch
from retrieval import retrieve

# Examples use isolated labels. There are no overlapping query and target stems.
EXAMPLES=[
    ('Where are canine records kept?', 'Dog'),
    ('How do we track rainfall?', 'Weather'),
    ('Where are physician details stored?', 'Doctor'),
    ('How do we show trains?', 'Railway'),
    ('How do we track airplanes?', 'Aircraft'),
    ('Where are automobiles kept?', 'Car'),
    ('How do we calculate tuition?', 'University'),
    ('Where do we draw planets?', 'Solar'),
]


def main():
    with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,HOME=str(Path(folder).resolve())):
        root=Path(folder).resolve()/'demo'
        subprocess.run(['git','init','-q',str(root)],check=True)
        for stem in [s for _,s in EXAMPLES]+['Bridge','Butter','Tree','Hall','Piano','Marble','Water','Dirt']:
            (root/(stem+'.py')).write_text('pass\n')
        subprocess.run(['git','-C',str(root),'add','.'],check=True)
        for q,stem in EXAMPLES:
            results=[]
            for flag in ('0','1'):
                with patch.dict(os.environ,QWEN4_SEMANTIC=flag):
                    row=retrieve(root,q,10000,4,expand=flag=='1')
                results.append([x['path'] for x in row['selection']])
            print(json.dumps(dict(query=q,expected=stem,backend=row['semantic'],
                                  lexical=results[0],expanded=results[1])),flush=True)


if __name__=='__main__':
    main()
