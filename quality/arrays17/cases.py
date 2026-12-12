"""Fresh Python 3 array checks. Send the prompt field alone, in tuple order."""


def case(name, category, task, expected):
    return name, category, f"In Python 3, {task}. Return only a JSON array.", expected


# Each block visits every category. Alternating the leading mode across pairs
# gives each category three trials per order.
CASES = (
    case("floor", "negative",
         "evaluate [x // 4 for x in [-9, -8, -1, 0, 7]]", [-3, -2, -1, 0, 1]),
    case("by_score", "ties",
         "given (ID, score) pairs [(6, 1), (8, 3), (2, 3), (1, 1), (5, 2)], "
         "sort by score descending, preserving ties in input order. Give the IDs", [8, 2, 5, 6, 1]),
    case("row_sums", "empty",
         "evaluate [sum(row) for row in [[], [4, -8], [], [9]]]", [0, -4, 0, 9]),
    case("windows", "boundary",
         "give the sums of all complete consecutive windows of width 3 in [5, -2, 4, 0, 8, 1], "
         "moving one place at a time from the left", [7, 2, 12, 9]),

    case("remainder_order", "ties",
         "evaluate sorted([8, 4, 0, 7, 2, -3], key=lambda x: x % 3)", [0, -3, 4, 7, 8, 2]),
    case("odd_indices", "negative",
         "give the zero-based indices of negative odd numbers in [1, -4, -3, 0, -1, 7, -9] "
         "in increasing order", [2, 4, 6]),
    case("insert_right", "boundary",
         "given a = [1, 3, 3, 3, 8], evaluate [bisect_right(a, x) for x in [0, 1, 3, 7, 8, 9]] "
         "using bisect_right from bisect", [0, 1, 4, 4, 5, 5]),
    case("short_zip", "empty",
         "evaluate [a + b for a, b in zip([6, 5], [])]", []),

    case("fallback", "empty",
         "evaluate [min(row, default=7) for row in [[10], [], [4, -2], []]]", [10, 7, -2, 7]),
    case("clipped", "boundary",
         "clamp each value of [-5, -2, 0, 3, 4, -3] to the inclusive interval [-2, 3] "
         "in input order", [-2, -2, 0, 3, 3, -2]),
    case("remainders", "negative",
         "evaluate [x for x in range(-8, 7) if x % 4 == 3]", [-5, -1, 3]),
    case("word_lengths", "ties",
         "sort ['red', 'p', 'wax', 'on', 'a', 'by'] by length ascending, preserving ties "
         "in input order. Give their original zero-based indices in sorted order", [1, 4, 3, 5, 0, 2]),

    case("slice_bounds", "boundary",
         "evaluate [2, 5, 8, 11, 14, 17, 20][20:0:-2]", [20, 14, 8]),
    case("empty_count", "empty",
         "evaluate [len(row) for row in [[], [0], [0, 0], [], [-1]] if row]", [1, 2, 1]),
    case("closest", "ties",
         "evaluate sorted([6, 2, 4, 3, 5, 1], key=lambda x: abs(x - 4))", [4, 3, 5, 6, 2, 1]),
    case("falling", "negative",
         "given a = [2, -1, -1, -6, 0, -2], evaluate "
         "[b - x for x, b in zip(a, a[1:]) if b < x]", [-3, -5, -2]),

    case("running", "negative",
         "compute the running sums of [-4, 6, -2, -3, 1] from left to right. Give one sum "
         "per input element, including that element", [-4, 2, 0, -3, -2]),
    case("reverse_buckets", "ties",
         "evaluate sorted([7, 3, 5, 1, 6, 2], key=lambda x: x // 4, reverse=True)", [7, 5, 6, 3, 1, 2]),
    case("seed_only", "empty",
         "using itertools, evaluate list(itertools.accumulate([], initial=-2))", [-2]),
    case("half_open", "boundary",
         "give all indices i from 0 through 7 in ascending order where exactly one of "
         "1 <= i < 5 and 3 <= i < 7 is true", [1, 2, 5, 6]),

    case("first_seen", "ties",
         "sort the distinct values in [8, 2, 3, 3, 8, 6, 3, 2, 1] by decreasing frequency. "
         "Break ties by earlier first appearance", [3, 8, 2, 6, 1]),
    case("negative_mod", "negative",
         "evaluate [n % -3 for n in [-5, -3, -1, 0, 1, 5]]", [-2, 0, -1, 0, -2, -1]),
    case("batches", "boundary",
         "given a = [2, 9, 1, 5, 8, 0, 4], evaluate "
         "[sum(a[i:i+3]) for i in range(0, len(a), 3)]", [12, 13, 4]),
    case("row_ids", "empty",
         "evaluate [i for i, row in enumerate([[], [-1, 2], [], [3], []]) for x in row]", [1, 1, 3]),
)
