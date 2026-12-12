"""Frozen round 16 prompts for the independent quality run, never for timing."""
RULES = (
    " Keep inputs unchanged. Return only the requested top-level Python function, "
    "using exactly the given parameter names. Use plain Python with basic builtins. "
    "No imports, exceptions, type annotations, decorators, helper functions, tests or explanations."
)


def function(name, signature, spec):
    return name, "Write a Python function " + name + signature + ". " + spec + RULES, 768, None


FUNCTIONS = (
    function("compact_runs", "(values)",
             "For a list of integers return one [value, count] list per maximal consecutive "
             "run of equal integers, in encounter order. Return an empty list for empty input."),
    function("row_peaks", "(grid)",
             "Each row of grid is a list of integers. Rows can have different lengths. "
             "Return a list with the zero-based column index of the first maximum in each "
             "row. Use -1 for an empty row."),
    function("net_changes", "(rows)",
             "Each entry is a [label, delta] list with a case-sensitive string label and "
             "an integer delta. Return a dictionary mapping each label to the sum of all "
             "its deltas. Omit labels whose final sum is zero."),
    function("allowed", "(events, limit, window)",
             "The events list contains [timestamp, user] lists with integer timestamps "
             "and string users. Return None if the integer limit or window is nonpositive, "
             "or if timestamps decrease anywhere in the input, even across users. "
             "Otherwise return a list of booleans, processing in input order including ties. "
             "Accept an event at time t only if fewer than limit previously accepted events "
             "for that user have timestamps strictly greater than t - window. Rejected events "
             "do not count. True means accepted."),
)

JSON_CHECKS = (
    ("json_stride", "What is the Python value of list(range(11, -4, -4))? "
     "Return only a JSON array.", 64, [11, 7, 3, -1]),
    ("json_filter", "What is the Python value of [x * x for x in range(-3, 3) if x % 2]? "
     "Return only a JSON array.", 64, [9, 1, 1]),
    ("json_rotate", "In Python, a = [4, 8, 1, 6, 2]. What is the value of a[-2:] + a[:-2]? "
     "Return only a JSON array.", 64, [6, 2, 4, 8, 1]),
)

TASKS = FUNCTIONS + JSON_CHECKS
