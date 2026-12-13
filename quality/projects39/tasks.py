"""Synthetic multi-module snapshots. No target patches in this file."""
from random import Random

# package, entry, constants, starting values, caller expression, request, scripted clarification
SPECS = [
 ('parcel','quote','FREE','BLOCK',2,4,'max(0,n-FREE+BLOCK-1)//BLOCK',
  'One charge per started dozen after free items. The contract gives 5 items free. The storefront gives 8 free. Both apply without a priority.', 'Use the contract, five items free.'),
 ('canvas','draw','PAD','STRIDE',3,4,'PAD*2+n*STRIDE',
  'Eight tiles must span 116 pixels, including 6 pixels of padding at each end. Use uniform tile widths.', ''),
 ('stage','book','ROWS','SEATS',5,8,'min(n,ROWS*SEATS)',
  'Arrange exactly 156 seats. Each row has one seat more than the number of rows. Both counts are positive.', ''),
 ('mixer','render','HZ','SECONDS',100,1,'min(n,HZ*SECONDS)',
  'Use a 4 kHz sample rate. The editor requires a 2-second limit and the producer specifies 5 seconds. Neither takes precedence.', 'Use the producer limit of five seconds.'),
 ('orbit','tick','PERIOD','PHASE',10,0,'(n+PHASE)%PERIOD',
  'Use the smallest positive period for which zero occurs exactly at ticks 4, 13 and 22 in the first 27 ticks starting at tick 0. Phase must be nonnegative below one period.', ''),
 ('kiosk','total','ENTRY','PER',12,4,'ENTRY+n*PER',
  'Flat admission plus 7 cents per ride. The venue invoice sets admission at 25 cents but the signed order says 31 cents. No order of precedence.', 'Use the signed order for admission.'),
 ('audio','clip','LO','HI',0,99,'min(HI,max(LO,n))',
  'Clamp to an inclusive range. Values above 47 must become 47. A migration memo specifies a lower limit of -6 and an equal-status contract says -9. No winner has been chosen.', 'Use the memo lower limit, negative six.'),
 ('printshop','sheets','PAGES','COPIES',2,5,'((n+PAGES-1)//PAGES)*COPIES',
  'Print 3 copies, rounding up separately per copy. Use the greatest number of pages per sheet for which 41 pages still need 6 sheets per copy.', ''),
 ('meter','estimate','STEP','BASE',5,40,'BASE+n//STEP',
  'Each full group of 9 units increases the estimate by one. The handbook says zero units should return 15, the customer agreement says 17. Priority is unresolved.', 'Use 15 at zero units.'),
 ('harvest','pack','SIZE','RESERVE',10,2,'max(0,n-RESERVE)//SIZE',
  'Reserve 7 fruit before packing. For 50 fruit there are 5 full cartons with 3 fruit left. All cartons have the same size.', ''),
 ('gallery','arrange','COLS','GUTTER',5,1,'n*COLS+(COLS-1)*GUTTER',
  'Use 6 columns separated by a consistent gap. At tile width 20 the total width should be 140. No outer margins.', ''),
 ('music','beat','TEMPO','BARS',80,5,'n*TEMPO//(60*BARS)',
  'Use 120 beats per minute. The conductor requires 4 beats per bar, while the score specifies 3. Both are authoritative. Which one wins is undecided.', 'Use the score and three beats per bar.'),
 ('stream','buffer','CHUNK','COUNT',512,8,'min(n,CHUNK*COUNT)',
  'Use 2 KiB chunks. Recorder notes require 6 chunks of capacity. Playback notes require 10 chunks. Neither source has priority.', 'Use playback capacity.'),
 ('cellar','label','WEIGHT','OFFSET',3,10,'n*WEIGHT-OFFSET',
  'An input of 4 must yield 13 and 9 must yield 43. Keep the linear formula.', ''),
 ('tram','depart','FIRST','GAP',12,5,'FIRST+n*GAP',
  'Departures are 18 minutes apart. The posted schedule starts at 6:15 am and dispatch at 6:30 am. Neither is preferred. Use integer minutes after midnight.', 'Use the posted schedule for the first departure.'),
 ('tally','rank','WIDTH','BIAS',2,0,'(n+BIAS)//WIDTH',
  'Each level spans 7 consecutive integers. The first integer at level 3 must be 19. Bias is nonnegative and smaller than one level.', ''),
 ('clockwork','read','HOURS','SHIFT',24,0,'(n+SHIFT)%HOURS',
  'Use a 12-hour cycle numbered 0 through 11. A reading of 10 should become 3. Shift forward by less than a cycle.', ''),
 ('barn','feed','COST','MAXIMUM',13,80,'min(n*COST,MAXIMUM)',
  'Set cost to 9 cents per unit. Invoice terms cap payment at 72 cents and the farm policy caps it at 90. They conflict and the priority is unresolved.', 'Farm policy wins.'),
 ('scanner','scan','LIMIT','OVERLAP',8,1,'LIMIT+n*(LIMIT-OVERLAP)',
  'The first window covers 15 symbols. The client wants subsequent windows to advance by 11 symbols, the analyst wants them to advance by 9. No preference has been set.', 'Use the client advance of 11.'),
 ('locker','price','MINUTES','PRICE',10,3,'((n+MINUTES-1)//MINUTES)*PRICE',
  'Bill per started interval. A three-hour rental is exactly six intervals and costs 90 cents. Durations are in minutes and prices in cents.', ''),
]


def snapshot(i):
    package, entry, a, b, x, y, expr, request, detail = SPECS[i]
    rng = Random(7102+i)
    labels = ['retail','online','campus','bulk']
    modules = ['alder','pine','maple','fir']
    owners = ['east','west','north','south']
    stores = ['dawn','noon','dusk','night']
    for seq in (modules,owners,stores):
        rng.shuffle(seq)
    files = {}
    target = labels[(i*3+1)%4]
    for j, label in enumerate(labels):
        files[f'{package}/{label}.py'] = f'from .{modules[j]} import {entry} as run'
        files[f'{package}/{modules[j]}.py'] = (f'from .{owners[j]} import {a}\nfrom .{stores[j]} import {b}\n'
                                                   f'def {entry}(n): return {expr}')
        files[f'{package}/{owners[j]}.py'] = f'{a} = {x}'
        files[f'{package}/{stores[j]}.py'] = f'{b} = {y}'
    paths = list(files)
    rng.shuffle(paths)
    source = '\n'.join(f'--- {path}\n{files[path]}' for path in paths)
    question = (f'Update only the Python code path for {package}/{target}.py run(n). {request} '
                'Follow the imports. Edit exactly the two existing integer constants in their owning files. '
                'Keep all other entry points unchanged. No function edits. '
                'Return ONLY a JSON object mapping each changed file path (including package) to its new integer. '
                'No prose or Markdown. Example shape: {"pkg/a.py":1,"pkg/b.py":2}.\n'+source)
    return package, question, detail


TASKS = [snapshot(i) for i in range(len(SPECS))]
