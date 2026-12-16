"""Eight forced stalls independent of the first-repair tasks, with two broken inputs each."""
from .cases import case


def pair(spec, initial, second, tests):
    name, data = case(spec, second, tests)
    if "def "+name+"(" not in initial:
        raise ValueError("Signature mismatch")
    return name, (data,initial+"\n")


STALLS = dict([
    pair("Compute the maximum number of non-overlapping appointments. Endpoints may touch. Each [start,end] is a positive-length interval.",
         "def schedule(rows):\n    return len(rows)",
         """
         def schedule(rows):
             total = 0
             last = None
             for a,b in sorted(rows):
                 if last is None or a >= last:
                     total += 1
                     last = b
             return total
         """, [([[[1,9],[2,4],[4,6],[6,8]]],3), ([[]],0), ([[[1,2],[1,2]]],1),
               ([[[-3,1],[0,1],[1,4]]],2), ([[[1,5],[0,3],[3,4],[4,6]]],3)]),
    pair("Return a list of consecutive chunks of size n. Right-pad the last short chunk with zeroes. Empty input gives no chunks. n is positive.",
         "def block(xs, n):\n    return [xs]",
         """
         def block(xs, n):
             out = []
             for pos in range(0,len(xs),n):
                 out.append(xs[pos:pos+n])
             return out
         """, [([[1,2,3],2],[[1,2],[3,0]]), ([[],2],[]), ([[1,2],2],[[1,2]]),
               ([[0],4],[[0,0,0,0]]), ([[1,2],1],[[1],[2]])]),
    pair("For each price return the distance to the next strictly lower price to the right or zero if none.",
         "def drops(xs):\n    return [0]*len(xs)",
         """
         def drops(xs):
             out = [0]*len(xs)
             stack = []
             for i,x in enumerate(xs):
                 while stack and xs[stack[-1]] >= x:
                     j = stack.pop()
                     out[j] = i-j
                 stack.append(i)
             return out
         """, [([[8,8,7]],[2,1,0]), ([[]],[]), ([[1,2,3]],[0,0,0]), ([[2,2]],[0,0]),
               ([[4,5,2,4,0]],[2,1,2,1,0])]),
    pair("Decode a run of decimal digits before a letter as its count. A letter with no digits appears once. Allow zero counts and ignore trailing digits. Input is ASCII letters and digits.",
         "def expand(text):\n    return text",
         """
         def expand(text):
             result = ''
             count = 0
             for c in text:
                 if c.isdigit():
                     count = 10*count + int(c)
                 else:
                     result += c*(count or 1)
                     count = 0
             return result
         """, [(['0x2yz'],'yyz'), ([''],'') , (['02C03d9'],'CCddd'), (['aa0B'],'aa'), (['12a'],'a'*12)]),
    pair("For each [item,delta] update a running balance starting at zero. Ignore a single update if it would make the balance negative. Return a dictionary with every seen item including zero balances.",
         "def balances(events):\n    return dict(events)",
         """
         def balances(events):
             out = {}
             for key,delta in events:
                 out[key] = max(0,out.get(key,0)+delta)
             return out
         """, [([[['x',2],['x',-5]]],{'x':2}), ([[]],{}), ([[['x',-1]]],{'x':0}),
               ([[['a',1],['b',2],['a',-1]]],{'a':0,'b':2}),
               ([[['x',5],['x',-6],['x',-2]]],{'x':3})]),
    pair("Return the lower median for each sliding window of width k. Omit incomplete windows. k is positive. Use no imports.",
         "def middle(values,k):\n    return []",
         """
         def middle(values,k):
             result = []
             for i in range(len(values)-k+1):
                 window = sorted(values[i:i+k])
                 result.append(window[k//2])
             return result
         """, [([[5,1,4],2],[1,1]), ([[3,2,1,4],3],[2,2]), ([[],1],[]),
               ([[9],4],[]), ([[4,4,-1,0],4],[0])]),
    pair("Given a string of brackets ()[]{} and ordinary characters, ignore other characters and return whether the brackets are properly nested and matched.",
         "def balanced(text):\n    return True",
         """
         def balanced(text):
             depth = 0
             for c in text:
                 if c in '([{':
                     depth += 1
                 if c in ')]}':
                     depth -= 1
                     if depth < 0:
                         return False
             return depth == 0
         """, [(['([)]'],False), ([''],True), (['(a[b]{})'],True), ([')('],False), (['{x'],False), (['(]'],False)]),
    pair("Given [day,value] measurements in any order with unique integer days, return the sum for the last k calendar days ending on the maximum day. Missing days count as zero. k is nonnegative.",
         "def recent(rows,k):\n    return sum(v for d,v in rows)",
         """
         def recent(rows,k):
             return sum(v for d,v in sorted(rows)[-k:])
         """, [([[[1,3],[5,8],[7,10]],2],10), ([[],2],0), ([[[2,1]],0],0),
               ([[[3,8],[2,4],[1,9]],2],12), ([[[-1,5],[-4,3]],4],8)])
])
