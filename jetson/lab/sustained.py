"""Independent longer new-code workload. Never execute a model answer."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bench import generate
from coding import syntax

jobs = {
    'stock': 'Create an inventory allocation library. Implement allocate(stock, orders) for a dict of SKU to quantity and a list of (order_id, SKU, quantity). Fill in order with no partial orders. Return the remaining stock, filled IDs, and rejected IDs. Reject invalid quantities and duplicate IDs with ValueError. Do not mutate input.',
    'tiles': 'Create a game pathfinding library. Implement shortest_path(grid, start, goal) using breadth-first search of a rectangular grid of strings. Use (row, column), four neighbours and # walls. Return the path including both endpoints or [] if blocked. Raise ValueError for invalid inputs.',
    'sphere': 'Create a geometry library. Implement hit_time(position, velocity, center, radius) for a ray moving in 3D space and a stationary sphere. Return zero when already touching or inside, None for a miss and the earliest nonnegative time otherwise. Handle zero velocity and tangencies. Raise ValueError for negative radius.',
}
if __name__=='__main__':
    for label,request in jobs.items():
        prompt=request+' Give a single Python code block with type hints, a docstring and six unittest cases including edge cases. Standard library only. No explanation.'
        row=generate(8094,(label,prompt,1536,None),0)
        row['syntax']=syntax(row['answer'])
        print(json.dumps(row),flush=True)
