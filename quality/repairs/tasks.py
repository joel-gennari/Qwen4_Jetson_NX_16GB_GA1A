"""Reviewed patch alternatives. Each bracketed slot has three choices in A/B/C order."""
import re

SLOT = re.compile(r'«([^»]+)»')
TASKS = {
    'py_cursor': """Patch both files for stable keyset pagination. Rows are (timestamp, id) tuples with unique integer IDs. Order newest first, smaller ID first on ties. A raw cursor tuple is the last delivered row. Exclude that row on resume.
```python
# order.py
def key(row):
    t, i = row
    return «(-t,-i)§(t,i)§(-t,i)»
# page.py
def page(rows, cursor):
    return [r[1] for r in sorted(rows, key=«key§lambda r:r§lambda r:r[1]»)
            if cursor is None or «key(r)>=key(cursor)§key(r)>key(cursor)§r<cursor»]
```""",
    'cpp_bucket': """Diagnose why pre-epoch readings land in the wrong bucket. Return the left edge of the half-open interval of width w containing x. C++17 signed ints, |x| <= 10000, 1 <= w <= 100. Correct all gaps.
```cpp
int bucket(int x,int w) {
    int q=«x%w§(x-1)/w§x/w»;
    if («x<0§x%w>0§x%w<0») «--q§++q§q=0»;
    return q*w;
}
```""",
    'js_price': """Format a compact price label. Defaults are 5 units and 'USD' only for null or undefined. Both zero and the empty currency code are meaningful. No space for an empty code.
```js
function price(n,c) {
    const value = «n ?? 5§n || 5§n === undefined ? 5 : n»;
    const unit = «c ?? "USD"§c || "USD"§c === null ? "USD" : c»;
    return String(value) + («unit§" "+unit§unit ? " "+unit : ""»);
}
```""",
    'py_retry': """Diagnose duplicate webhooks after retries. For each key, accept only strictly increasing nonnegative sequence numbers. A failed delivery must not advance the watermark. Return accepted input indices in arrival order.
```python
def accept(events):
    high, out = {}, []
    for i,(key,seq,ok) in enumerate(events):
        if «seq < high.get(key,0)§seq <= high.get(key,-1)§seq <= high.get(key,0)»:
            continue
        if «ok§not ok§False»:
            continue
        high[key] = «i§seq-1§seq»
        out.append(i)
    return out
```""",
    'cpp_ring': """Patch both files of a circular log. head is the index of the next write in a full array with n>=1 entries. Return the kth newest item, k=0 for newest. Return -1 for any invalid k. Inputs are small signed integers.
```cpp
// ring.hpp
int pos(int head,int k,int n) {
    return («head-1-k+n§head-k+n§head+1+k») % n;
}
// log.cpp
int readLog(vector<int> a,int head,int k) {
    int n=a.size();
    if («k<=0 || k>=n§k<0 || k>=n-1§k<0 || k>=n») return -1;
    return a[pos(head,«k§0§n-1-k»,n)];
}
```""",
    'js_async': """Debug stale results. Each start event supersedes every older request. End events have unique request IDs, and an older completion must never clear newer pending work. On current failure keep the previous successful value. Return [value,pending] after all events. IDs and values may be zero. Starts have distinct IDs and at most one end each.
```js
function run(events) {
    let active=null, value=null;
    for (const [type,id,data] of events) {
        if(type==="start") active=id;
        else if («active§active!==id§active===id») {
            if («type==="ok"§data§type!=="ok"») value=data;
            active=null;
        }
    }
    return [value,«!!active§active===null§active!==null»];
}
```""",
    'py_rle': """Compress a string into a list of [character,count] runs, splitting every run into chunks of at most three characters, longest first.
```python
def pack(s):
    out = []
    for c in s:
        if out and «out[0][0]==c§out[-1][0]!=c§out[-1][0]==c» and «out[-1][1]<3§out[-1][1]<=3§len(out)<3»:
            out[-1][1] += 1
        else:
            out.append([c,«0§len(out)§1»])
    return out
```""",
    'cpp_mask': """Extract a field from a 32-bit unsigned integer. Positions are zero based from the least significant end. lo is 0..31, width is 0..32-lo inclusive. Return the field right aligned, with all other bits zero.
```cpp
uint32_t field(uint32_t x,unsigned lo,unsigned width) {
    uint64_t m = «(1ULL<<width)-1§1ULL<<width§(1ULL<<(width+1))-1»;
    return «(x<<lo)§x§(x>>lo)» «| m§^ m§& m»;
}
```""",
    'js_merge': """Patch both files of a partial update. Only own fields count. Missing fields keep their previous values. Null clears a field to zero. Preserve explicitly supplied falsy numbers. Return a new [x,y].
```js
// fields.js
function pick(obj,k,old) {
    if («k in obj§Object.hasOwn(obj,k)§obj[k]») return «obj[k] ?? 0§obj[k] || old§obj[k] ?? old»;
    return old;
}
// points.js
function apply(prev,obj) {
    return [pick(obj,"x",prev[0]), pick(obj,«"x",prev[1]§"y",prev[0]§"y",prev[1]»)];
}
```""",
    'py_weight': """Implement weighted interval scheduling by dynamic programming. Jobs are (start,end,profit), start < end. Jobs touching at endpoints may both run. Return the maximum total profit, with the option of doing nothing.
```python
def best(jobs):
    jobs=sorted(jobs,key=lambda j: «j[0]§j[2]§j[1]»)
    dp=[0]
    for i,(s,e,p) in enumerate(jobs):
        k=i
        while k and «jobs[k-1][1]>=s§jobs[k-1][1]>s§jobs[k-1][0]>s»:
            k-=1
        dp.append(«max(dp[i],dp[k]+p)§max(dp[k],dp[i]+p)§max(dp[i],p)»)
    return dp[-1]
```""",
    'cpp_window': """Implement a sliding window. Return the maximum number of adjacent nonnegative costs with sum at most cap. Zero costs are valid. cap is nonnegative. All totals fit in int.
```cpp
int span(vector<int> a,int cap) {
    int left=0, sum=0, best=0;
    for(int r=0;r<int(a.size());++r) {
        sum+=a[r];
        while(left<=r && «sum>=cap§sum>cap+1§sum>cap»)
            { sum-=«a[r]§a[left]§0»; ++left; }
        best=max(best,«r-left§r+left§r-left+1»);
    }
    return best;
}
```""",
    'js_lru': """Implement a bounded LRU cache using Map insertion order. Each [k,v] is a write, [k] is a read. Hits and overwrites become most recent, misses do nothing. Capacity may be zero. Return entries oldest first. Values are integers.
```js
function cache(cap,events) {
    const m=new Map();
    for(const [k,v] of events) {
        if(v===undefined && «!m.get(k)§!m.has(k)§m.has(k)») continue;
        const next=v ?? m.get(k);
        «m.clear()§m.has(k)§m.delete(k)»;
        m.set(k,next);
        if(«m.size>=cap§m.size>cap§m.size>cap+1») m.delete(m.keys().next().value);
    }
    return [...m];
}
```"""
}


def prompt(name):
    def menu(match):
        return '[' + ' / '.join(f'{label}: {option}' for label, option in
                                 zip('ABC', match[1].split('§'), strict=True)) + ']'
    return SLOT.sub(menu, TASKS[name]) + (
        '\nChoose one replacement for each of the three bracketed A/B/C menus in source order. '
        'Reply only with three uppercase letters, no spaces or explanation.')
