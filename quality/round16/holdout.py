"""Frozen confirmation only. Run after candidate selection and never use for tuning."""

HOLDOUT = (
    ("json_abs_order", "What is the Python value of sorted([3, -1, 2, -3, 0], key=abs)? "
     "Return only a JSON array.", 64, [0, -1, 2, 3, -3]),
    ("json_divmod", "What is the Python value of list(divmod(29, 6))? "
     "Return only a JSON array.", 64, [4, 5]),
    ("json_zip", "What is the Python value of [a - b for a, b in zip([7, 2, 5], [4, 8, 1])]? "
     "Return only a JSON array.", 64, [3, -6, 4]),
    ("json_lengths", "What is the Python value of [len(s) for s in 'red:lime::ox'.split(':')]? "
     "Return only a JSON array.", 64, [3, 4, 0, 2]),
)
