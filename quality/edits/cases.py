"""Handwritten edits. Each witness records (input, original result, target result)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Edit:
    request: str
    source: str
    # Each tuple lists accepted replacements for one line, in marker order.
    replacements: tuple
    witnesses: tuple


DEV = {
    "py_batches": Edit(
        "Return the minimum number of batches for n items, n >= 0 and size > 0. "
        "Use integer arithmetic.",
        """def batches(n, size):
A|    return n // size""",
        (("return (n + size - 1) // size", "return -(-n // size)"),),
        (((5, 2), 2, 3), ((0, 3), 0, 0))),
    "cpp_clip": Edit(
        "Clamp x to the inclusive interval [lo, hi], with lo <= hi. Use std::min and std::max.",
        """#include <algorithm>
int clip(int x, int lo, int hi) {
A|    return std::max(lo, std::max(hi, x));
}""",
        (("return std::max(lo, std::min(hi, x));", "return std::max(lo, std::min(x, hi));",
          "return std::min(hi, std::max(lo, x));", "return std::min(hi, std::max(x, lo));"),),
        (((4, 2, 7), 7, 4), ((8, 2, 7), 8, 7))),
    "js_prefix": Edit(
        "Report whether the string text starts with the literal string prefix. Use a string method.",
        """function matches(text, prefix) {
A|    return text.includes(prefix);
}""",
        (("return text.startsWith(prefix);",),),
        ((("v42", "42"), True, False), (("hi", ""), True, True))),
}


HELDOUT = {
    "py_trim": Edit(
        "Strip a single literal .bak suffix from the filename if present. "
        "Use a Python 3.11 string method and keep single quotes.",
        """def original(filename):
A|    return filename.rstrip('.bak')""",
        (("return filename.removesuffix('.bak')",),),
        (("data.bak", "dat", "data"), ("a.bak.bak", "", "a.bak"), ("file", "file", "file"))),
    "cpp_mean": Edit(
        "Compute the fractional average of two nonnegative integers up to 1000. "
        "Change only the divisor literal.",
        """double mean(int a, int b) {
A|    return (a + b) / 2;
}""",
        (("return (a + b) / 2.0;", "return (a + b) / 2.;"),),
        (((2, 3), 2, 2.5), ((3, 3), 3, 3))),
    "js_sort": Edit(
        "Return a fresh array of these small integers in ascending numeric order. "
        "Preserve the caller's array. Use sort and an arrow comparator with parameters a and b.",
        """function ascending(values) {
A|    return values.sort();
}""",
        (("return [...values].sort((a, b) => a - b);",
          "return values.slice().sort((a, b) => a - b);"),),
        (([10, 2], [10, 2], [2, 10]), ([1, 1], [1, 1], [1, 1]))),
    "py_groups": Edit(
        "All groups currently share a list. Initialize each of the distinct string keys "
        "with an independent empty list using a dictionary comprehension with variable k.",
        """def group(keys, pairs):
A|    groups = dict.fromkeys(keys, [])
    for key, value in pairs:
        groups[key].append(value)
    return groups""",
        (("groups = {k: [] for k in keys}",),),
        (((["a", "b"], [("a", 1)]), {"a": [1], "b": [1]}, {"a": [1], "b": []}),
         (([], []), {}, {}))),
    "cpp_floor": Edit(
        "Find the largest element of a nonempty array, even if all entries are negative. "
        "Initialize from the array and avoid inspecting any element twice.",
        """int largest(const int* a, int n) {
A|    int best = 0;
B|    for (int i = 0; i < n; ++i) {
        if (a[i] > best) best = a[i];
    }
    return best;
}""",
        (("int best = a[0];", "int best = *a;"), ("for (int i = 1; i < n; ++i) {",)),
        (([-3, -2], 0, -2), ([-4], 0, -4), ([5, 1], 5, 5))),
    "js_remove": Edit(
        "When the given string is absent this deletes the last entry. Remove only the "
        "first occurrence in place. Guard the splice with a one-line if.",
        """function drop(items, value) {
    const i = items.indexOf(value);
A|    items.splice(i, 1);
    return items;
}""",
        (("if (i !== -1) items.splice(i, 1);", "if (i >= 0) items.splice(i, 1);",
          "if (i > -1) items.splice(i, 1);"),),
        (((["a"], "b"), [], ["a"]), ((["x", "x"], "x"), ["x"], ["x"]))),
    "py_alias": Edit(
        "Normalize both lookup keys and stored keys with strip followed by casefold. "
        "Keys are unique after normalization. Keep the comprehension and the get call.",
        """# names.py
def index(names):
A|    return {n.lower(): n for n in names}
# lookup.py
from names import index
def find(names, query):
B|    return index(names).get(query)""",
        (("return {n.strip().casefold(): n for n in names}",),
         ("return index(names).get(query.strip().casefold())",)),
        ((([" Straße "], "STRASSE "), None, " Straße "), ((["Tim"], "tim"), "Tim", "Tim"))),
    "cpp_units": Edit(
        "Fix both directions of the conversion. Use the existing factor. Inputs are "
        "nonnegative, at most 10000. Assume a 32-bit int. Discard fractional seconds.",
        """// units.hpp
constexpr int factor = 1000;
inline int toMillis(int seconds) {
A|    return seconds / factor;
}
// display.cpp
#include "units.hpp"
int wholeSeconds(int millis) {
B|    return millis * factor;
}""",
        (("return seconds * factor;", "return factor * seconds;"), ("return millis / factor;",)),
        ((("toMillis", 2), 0, 2000), (("wholeSeconds", 2501), 2501000, 2))),
    "js_lengths": Edit(
        "Use Array.from to count Unicode code points, then accept any string of at most "
        "limit code points. Use the helper and keep the operand order.",
        """// length.js
export function count(text) {
A|    return text.length;
}
// validate.js
import { count } from './length.js';
export function fits(text, limit) {
B|    return count(text) < limit;
}""",
        (("return Array.from(text).length;",), ("return count(text) <= limit;",)),
        ((("fits", "😀", 1), False, True), (("count", "😀a"), 3, 2),
         (("fits", "", 0), False, True))),
    "py_merge": Edit(
        "Merge sorted positive-length half-open intervals. Merge only genuine overlaps. "
        "Touching intervals stay separate. A nested interval must never shrink the result.",
        """def merge(intervals):
    out = []
    for start, end in intervals:
A|        if out and start <= out[-1][1]:
B|            out[-1][1] = end
        else:
            out.append([start, end])
    return out""",
        (("if out and start < out[-1][1]:",),
         ("out[-1][1] = max(out[-1][1], end)", "out[-1][1] = max(end, out[-1][1])")),
        (([(1, 3), (3, 4)], [[1, 4]], [[1, 3], [3, 4]]),
         ([(0, 5), (1, 2)], [[0, 2]], [[0, 5]]))),
    "cpp_prime": Edit(
        "Fix the primality test for integers from -1000 to 10000. Values below two "
        "are never prime. Try all possible factors up to and including the square "
        "root using integer multiplication. Assume 32-bit int.",
        """bool prime(int n) {
A|    if (n < 1) return false;
B|    for (int d = 2; d * d < n; ++d) {
        if (n % d == 0) return false;
    }
    return true;
}""",
        (("if (n < 2) return false;", "if (n <= 1) return false;"),
         ("for (int d = 2; d * d <= n; ++d) {",)),
        ((1, True, False), (49, True, False), (2, True, True))),
    "js_unique": Edit(
        "Keep the first original spelling of each string ignoring case. All strings are "
        "ASCII. Use toLowerCase on each key and store the normalized key in seen.",
        """function unique(names) {
    const seen = new Set(), out = [];
    for (const name of names) {
A|        const key = name;
        if (seen.has(key)) continue;
B|        seen.add(name);
        out.push(name);
    }
    return out;
}""",
        (("const key = name.toLowerCase();",), ("seen.add(key);",)),
        ((["One", "one"], ["One", "one"], ["One"]), (["x", "x"], ["x"], ["x"]))),
    "py_split": Edit(
        "Use partition to split a setting only at the first equals sign. Preserve spaces "
        "and further equals signs. Return None for the value only when the separator is absent.",
        """def setting(line):
A|    name, sep, value = line.rpartition('=')
B|    return name, value or None""",
        (("name, sep, value = line.partition('=')", 'name, sep, value = line.partition("=")'),
         ("return name, value if sep else None", "return (name, value if sep else None)")),
        (("x=a=b", ("x=a", "b"), ("x", "a=b")), ("x=", ("x", None), ("x", "")),
         ("x", ("", "x"), ("x", None)))),
    "cpp_distance": Edit(
        "The signed result currently depends on argument order. Return the absolute "
        "distance between two signed 32-bit ints, widening before subtraction. Use a ternary.",
        """long long distance(int a, int b) {
A|    long long d = a - b;
B|    return d;
}""",
        (("long long d = static_cast<long long>(a) - b;", "long long d = 1LL * a - b;",
          "long long d = (long long)a - b;"),
         ("return d < 0 ? -d : d;", "return d >= 0 ? d : -d;", "return d > 0 ? d : -d;")),
        (((-2, 3), -5, 5), ((3, 1), 2, 2))),
    "js_numeric": Edit(
        "Sum only finite numbers. Ignore numeric strings, booleans, NaN and infinities. "
        "Use the Number API and add each accepted value directly.",
        """function sum(values) {
    let total = 0;
    for (const v of values) {
A|        if (!isFinite(v)) continue;
B|        total += Number(v);
    }
    return total;
}""",
        (("if (!Number.isFinite(v)) continue;",), ("total += v;",)),
        ((["5", True, 2], 8, 2), ([-1, 0], -1, -1))),
    "py_paths": Edit(
        "Count right/down paths from the top left to the bottom right of a nonempty "
        "rectangular grid of booleans. True blocks a cell. Use the existing one-row DP "
        "with one seed path at column zero. A blocked cell cancels incoming paths.",
        """def paths(grid):
    dp = [0] * len(grid[0])
A|    dp[-1] = 1
    for row in grid:
        for j, blocked in enumerate(row):
            if blocked:
B|                continue
            elif j:
                dp[j] += dp[j - 1]
    return dp[-1]""",
        (("dp[0] = 1",), ("dp[j] = 0",)),
        (([[False, False], [False, False]], 1, 2), ([[True]], 1, 0))),
    "cpp_streak": Edit(
        "Return the longest consecutive run of equal elements in the array. The input "
        "has 0 to 1000 elements. Initialize both counters to zero. Count the first element "
        "and each new run as length one.",
        """int streak(const int* a, int n) {
A|    int best = 1, run = 1;
    for (int i = 0; i < n; ++i) {
        if (i && a[i] == a[i - 1]) ++run;
B|        else run = 0;
        if (run > best) best = run;
    }
    return best;
}""",
        (("int best = 0, run = 0;",), ("else run = 1;",)),
        (([], 1, 0), ([1, 2, 2, 2], 2, 3))),
    "js_balance": Edit(
        "Validate a string containing only parentheses. Reject any prefix with excess "
        "closing parentheses and reject unmatched opens at the end. Use strict equality.",
        """function balanced(text) {
    let depth = 0;
    for (const ch of text) {
        depth += ch === '(' ? 1 : -1;
A|        if (depth < -1) return false;
    }
B|    return depth >= 0;
}""",
        (("if (depth < 0) return false;", "if (depth === -1) return false;"),
         ("return depth === 0;",)),
        ((")(", True, False), ("(()", True, False), ("()", True, True))),
}
