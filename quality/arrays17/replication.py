"""Independent replication prompts. Send only the prompt field in tuple order."""


def case(name, category, task, expected):
    return name, category, f"In Python 3, {task}. Return only a JSON array.", expected


CASES = (
    case("overlap", "boundary",
         "give the zero-based starting positions of every occurrence of 'aba' in 'abababa', "
         "including overlaps, in increasing order", [0, 2, 4]),
    case("products", "empty",
         "using math, evaluate [math.prod(r) for r in [[], [-2, 3], [0], [], [3, 4]]]", [1, -6, 0, 1, 12]),
    case("round_even", "negative",
         "evaluate [round(x) for x in [-3.5, -2.5, -1.5, -0.5, 1.5, 2.5]]", [-4, -2, -2, 0, 2, 2]),
    case("merge", "ties",
         "merge two queues of (key, ID) pairs [(1, 4), (2, 8), (2, 3), (5, 7)] and "
         "[(1, 9), (2, 1), (4, 6)]. Always take the smaller front key, first queue on ties. "
         "Give the IDs in merged order", [4, 9, 8, 3, 1, 6, 7]),

    case("vacuous", "empty",
         "give the zero-based indices of rows where every item is strictly positive, "
         "using all(x > 0 for x in row) on [[], [5], [0], [], [-1, 1]] in order", [0, 1, 3]),
    case("range_members", "boundary",
         "evaluate [int(x in range(2, 12, 3)) for x in [1, 2, 4, 8, 11, 12, 14]]", [0, 1, 0, 1, 1, 0, 0]),
    case("popcount", "ties",
         "evaluate sorted([12, 9, 8, 15, 3, 1], key=lambda x: bin(x).count('1'))", [8, 1, 12, 9, 3, 15]),
    case("crossings", "negative",
         "in [4, -2, -5, 0, 3, -1, 7], give in ascending order the zero-based indices i > 0 "
         "where the product of elements i-1 and i is strictly negative", [1, 5, 6]),

    case("last_record", "ties",
         "for each nonempty prefix of [4, 6, 6, 1, 7, 7], give the zero-based index of its "
         "rightmost maximum in order of increasing prefix length", [0, 1, 2, 2, 4, 5]),
    case("complement", "negative",
         "evaluate [~x for x in [-4, -1, 0, 1, 6]]", [3, 0, -1, -2, -7]),
    case("pop_order", "boundary",
         "given a = [8, 2, 5, 7, 3], evaluate [a.pop(0), a.pop(-1), a.pop(1), len(a)]", [8, 3, 5, 2]),
    case("unpaired", "empty",
         "using itertools, evaluate [b for a, b in itertools.product([4, 8], [])]", []),

    case("integer_parse", "negative",
         "parse each of ['-11', '+10', '001', '-100', '0'] as a signed base-2 integer using "
         "int(s, 2). Give the resulting integers in order", [-3, 2, 1, -4, 0]),
    case("alphabet", "ties",
         "given a = ['Bee', 'ant', 'ANT', 'bee', 'Cat'], evaluate "
         "sorted(range(len(a)), key=lambda i: a[i].lower())", [1, 2, 0, 3, 4]),
    case("exhaustion", "empty",
         "given it = iter([0, 4]), evaluate [next(it, -1), next(it, -1), next(it, -1), next(it, -2)]",
         [0, 4, -1, -2]),
    case("peak_edges", "boundary",
         "give the zero-based indices in ascending order where a value in [6, 2, 2, 3, 1, 4] "
         "strictly exceeds all its immediate neighbors. Endpoints have only one neighbor", [0, 3, 5]),
)
