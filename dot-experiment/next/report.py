"""Aggregate the seven timed rotations from a standalone Q4_K probe."""
from pathlib import Path
from statistics import median

def read(path):
    lines=path.read_text().splitlines()
    for n in [12288,65536,248320]:
        assert f"OK rows {n} parity all six" in lines
        rows=[list(map(float,x.split()[1:])) for x in lines if x.startswith(f"{n} ")]
        assert len(rows)==7 and all(len(row)==7 for row in rows)
        yield n,[median(col) for col in zip(*rows)]

if __name__=="__main__":
    print("rows   reference  warp288 warp304 linear1152 linear1168 linear1184 direct   linear1184_saving")
    for n,values in read(Path(__file__).with_name("run.txt")):
        print(f"{n:6d}",*(f"{x:8.3f}" for x in values), f"{100*(1-values[5]/values[0]):.2f}%")
