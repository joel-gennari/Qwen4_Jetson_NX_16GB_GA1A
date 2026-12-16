"""Fresh Python repair tasks. The first failing example is public, the rest stay private."""
from textwrap import dedent


def case(spec, code, tests):
    code = dedent(code).strip() + "\n"
    name = code.split("(")[0].split()[1]
    return name, (spec, code, tests)


BANK = dict([
    case("Compute the total length of the union of half-open integer intervals. Ignore empty or reversed intervals.",
         """
         def coverage(rows):
             total = 0
             end = None
             for a,b in sorted(rows):
                 if b <= a:
                     continue
                 total += b - (a if end is None else max(a,end))
                 end = b
             return total
         """, [
             ([[[1,10],[2,4],[8,12]]],11), ([[[5,9],[6,7]]],4), ([[]],0),
             ([[[2,2],[4,1]]],0), ([[[-3,1],[2,4],[0,2]]],7), ([[[4,5],[1,2]]],2)]),
    case("Return the zero-based index of the first longest run of equal adjacent values. Empty input gives -1.",
         """
         def streak(values):
             best = -1
             size = 0
             for i,x in enumerate(values):
                 if i == 0 or x != values[i-1]:
                     start = i
                 if i-start+1 >= size:
                     size = i-start+1
                     best = start
             return best
         """, [([[3,3,4,4]],0), ([[]],-1), ([[5]],0), ([[1,2,2,2]],1),
               ([[0,1,2,3]],0), ([[2,2,1,3,3,3,4]],3)]),
    case("Normalize a slash-separated Unix path lexically. Ignore empty components and dots. Resolve double dots but keep unmatched parents on relative paths. Empty relative result is a dot.",
         """
         def clean(path):
             parts = []
             for p in path.split('/'):
                 if p == '..':
                     if parts:
                         parts.pop()
                 elif p and p != '.':
                     parts.append(p)
             return ('/' if path.startswith('/') else '') + '/'.join(parts) or '.'
         """, [(['../../a/../b'],'../../b'), (['/../../a/'],'/a'), (['a/../../..'],'../..'),
               ([''],'.'), (['./x//a/..'],'x'), (['/a/..'],'/'), (['../x/../y'],'../y')]),
    case("Return all starting indices of an exact substring, including overlaps. An empty needle matches every boundary.",
         """
         def offsets(text, needle):
             found = []
             start = 0
             while start <= len(text):
                 i = text.find(needle, start)
                 if i == -1:
                     break
                 found.append(i)
                 start = i + max(1,len(needle))
             return found
         """, [(['ababa','aba'],[0,2]), (['aaaa','aa'],[0,1,2]), (['',''],[0]), (['x',''],[0,1]),
               (['tiny','bigger'],[]), (['abcdab','ab'],[0,4])]),
    case("Return [key, value] rows for the last occurrence of each key in order of those last occurrences. Keys are strings.",
         """
         def compact(updates):
             out = {}
             for k,v in updates:
                 out[k] = v
             return [[k,v] for k,v in out.items()]
         """, [([[['a',1],['b',2],['a',3]]],[['b',2],['a',3]]), ([[]],[]),
               ([[['a',0],['b',None]]],[['a',0],['b',None]]),
               ([[['z',1],['x',2],['y',3],['x',4],['z',5]]],[['y',3],['x',4],['z',5]]),
               ([[['',0],['',2]]],[['',2]])]),
    case("Count nonempty contiguous subarrays whose sum equals target. Values may be negative or zero.",
         """
         def windows(values, target):
             seen = {0:1}
             total = count = 0
             for x in values:
                 total += x
                 count += seen.get(total-target,0)
                 seen[total] = 1
             return count
         """, [([[0,0,0],0],6), ([[1,-1,1,-1],0],4), ([[],0],0),
               ([[1,1,1],2],2), ([[-2,2,-2],-2],3), ([[4,3],7],1)]),
    case("Allocate total nonnegative integer units to nonnegative integer weights proportionally. Use integer arithmetic. Distribute remaining units by largest fractional remainder, ties to earlier indices. Zero total weight gives all zeros.",
         """
         def shares(total, weights):
             s = sum(weights)
             if not s:
                 return [0]*len(weights)
             out = [total*w//s for w in weights]
             order = sorted(range(len(weights)),key=lambda i:weights[i], reverse=True)
             for i in order[:total-sum(out)]:
                 out[i] += 1
             return out
         """, [([2,[3,1,1]],[1,1,0]), ([5,[1,1,1]],[2,2,1]), ([0,[3,2]],[0,0]),
               ([8,[0,0]],[0,0]), ([4,[]],[]), ([7,[2,0,3]],[3,0,4]),
               ([10**18+1,[1,1]],[5*10**17+1,5*10**17])]),
    case("Return FIFO cache misses for a sequence of string keys. Hits must not affect replacement order. Capacity may be zero.",
         """
         def misses(keys, capacity):
             active = []
             count = 0
             for k in keys:
                 if k in active:
                     active.remove(k)
                 else:
                     count += 1
                 active.append(k)
                 if len(active) > capacity:
                     active.pop(0)
             return count
         """, [([list('abacb'),2],3), ([list('aaaa'),0],4), ([list('abba'),1],3),
               ([[],2],0), ([list('abaca'),2],4), ([list('abcabc'),3],3)]),
    case("Given [start,end] meetings with integer times, return the peak number simultaneously active. Intervals are half-open. Skip zero length meetings.",
         """
         def peak(slots):
             events = []
             for start,end in slots:
                 events.extend([[start,1],[end,-1]])
             active = best = 0
             for t,d in sorted(events,key=lambda e:(e[0],-e[1])):
                 active += d
                 best = max(active,best)
             return best
         """, [([[[1,4],[4,6],[2,4]]],2), ([[]],0), ([[[2,2]]],0), ([[[2,3],[2,3]]],2),
               ([[[0,5],[1,4],[2,3],[4,5]]],3), ([[[-3,0],[0,1]]],1)]),
    case("Return the number of distinct other nodes reachable from start following directed edges. Edges are pairs of string labels. Cycles and duplicates are allowed.",
         """
         def reachable(edges, start):
             todo = [start]
             seen = set()
             while todo:
                 node = todo.pop()
                 for a,b in edges:
                     if a == node and b not in seen:
                         seen.add(b)
                         todo.append(b)
             return len(seen)
         """, [([['ab','ba','bc'],'a'],2), ([['aa'],'a'],0), ([[],'a'],0), ([['xy','zy'],'y'],0),
               ([[['aa','bb'],['bb','cc'],['aa','cc']],'aa'],2), ([['ab','ab','cb'],'a'],1)]),
    case("Return the first value occurring exactly once across the entire list, or None. Values are integers.",
         """
         def lone(items):
             candidates = {}
             for x in items:
                 if x in candidates:
                     candidates.pop(x)
                 else:
                     candidates[x] = True
             return next(iter(candidates),None)
         """, [([[7,7,7,3]],3), ([[]],None), ([[3,2,2,3]],None), ([[1,2,2,3,1,5]],3),
               ([[0,-1]],0), ([[9,9,9]],None)]),
    case("Return the smallest positive number of coins summing exactly to amount, or -1 if impossible. Coins are positive integers available in unlimited quantities. Return zero for amount zero.",
         """
         def change(coins, amount):
             best = [0]+[amount+1]*amount
             for coin in coins:
                 for i in range(amount,coin-1,-1):
                     best[i] = min(best[i],1+best[i-coin])
             return best[-1] if best[-1] <= amount else -1
         """, [([[1,3,4],6],2), ([[2],7],-1), ([[],0],0), ([[],4],-1), ([[2,5],11],4),
               ([[5,7,3],10],2), ([[1],10],10)])
])
