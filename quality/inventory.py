"""Synthetic, hand-scored inventory tasks. Construct fresh inputs for each run."""

NAME = "allocate"
PROMPT = """Write a single Python function allocate(lots, orders, day). Return just the function, no imports, tests, prose, helpers or global state. Use basic Python lists, dictionaries, loops and builtins.

Each lot is [lot_id, sku, expiry_day, on_hand, held]. Each order is [order_id, priority, lines], where each line is [sku, qty]. The input arrays have exactly these shapes. IDs and SKUs are nonempty case-sensitive strings. All other values are integers.

Return None for the entire request if lot IDs repeat, order IDs repeat, any lot violates 0 <= held <= on_hand, any lines list is empty or any qty is nonpositive. Validate even unusable lots and unfillable orders. Lot and order IDs have separate namespaces. Repeated SKUs are legal.

Process larger priorities first, breaking ties by ascending order ID. An order must be filled completely or rejected without consuming anything. Combine repeated SKU demands within an order. For each SKU, consume from eligible lots in ascending expiry_day, then ascending lot_id, splitting as needed. A lot is eligible only if expiry_day > day. Never consume held units. Missing SKUs have zero supply.

Return a dict with exactly three keys. "filled" maps each accepted order ID to a dict of lot ID to positive units taken for that order. "rejected" lists rejected order IDs in processing order. "left" maps every lot ID to its final physical on_hand, including held units, expired lots and zero balances. Do not mutate the inputs."""


def cases():
    def stock():
        return [
            ["z", "A", 12, 6, 1],
            ["a", "A", 13, 5, 0],
            ["b", "A", 12, 4, 2],
            ["c", "B", 19, 3, 1],
            ["d", "A", 10, 9, 0],
        ]

    return [
        (([], [], 10), {"filled": {}, "rejected": [], "left": {}}),
        (([], [["o", 0, [["A", 1]]]], 10),
         {"filled": {}, "rejected": ["o"], "left": {}}),
        ((stock(), [], 10),
         {"filled": {}, "rejected": [], "left": {"z": 6, "a": 5, "b": 4, "c": 3, "d": 9}}),
        # Same-day expiry is excluded. An earlier expiry outranks an earlier ID.
        ((stock(), [["o", 0, [["A", 8]]]], 10),
         {"filled": {"o": {"b": 2, "z": 5, "a": 1}}, "rejected": [],
          "left": {"z": 1, "a": 4, "b": 2, "c": 3, "d": 9}}),
        # Repeated SKU lines can require several lots and repeated draws from one.
        ((stock(), [["o", 0, [["A", 1], ["B", 2], ["A", 3]]]], 10),
         {"filled": {"o": {"b": 2, "z": 2, "c": 2}}, "rejected": [],
          "left": {"z": 4, "a": 5, "b": 2, "c": 1, "d": 9}}),
        # Both failed orders must leave all 12 available A units for the third.
        ((stock(), [["x", 3, [["A", 8], ["A", 5]]],
                    ["y", 2, [["A", 4], ["B", 3]]],
                    ["z", 1, [["B", 2], ["A", 12]]]], 10),
         {"filled": {"z": {"b": 2, "z": 5, "a": 5, "c": 2}}, "rejected": ["x", "y"],
          "left": {"z": 1, "a": 0, "b": 2, "c": 1, "d": 9}}),
        # Priority, string order within a tie, and order of rejection all matter.
        ((stock(), [["q2", 1, [["A", 6]]], ["z", 9, [["A", 7]]],
                    ["q10", 1, [["A", 3]]], ["a", -1, [["A", 3]]],
                    ["k", 5, [["X", 1]]], ["w", 1, [["A", 2]]]], 10),
         {"filled": {"z": {"b": 2, "z": 5}, "q10": {"a": 3}, "w": {"a": 2}},
          "rejected": ["k", "q2", "a"],
          "left": {"z": 1, "a": 0, "b": 2, "c": 3, "d": 9}}),
        # IDs may overlap across namespaces. A fully held lot adds no supply.
        (([["X", "a", 4, 5, 5], ["x", "A", 5, 1, 0], ["u", "A", 6, 0, 0]],
          [["X", 0, [["a", 1]]], ["x", 0, [["A", 1]]]], 3),
         {"filled": {"x": {"x": 1}}, "rejected": ["X"], "left": {"X": 5, "x": 0, "u": 0}}),
        ((stock() + [["b", "OTHER", 7, 1, 0]], [], 10), None),
        ((stock(), [["p", 3, [["A", 1]]], ["p", 2, [["B", 1]]]], 10), None),
        (([["bad", "A", 9, 2, 3]], [], 10), None),
        (([["bad", "A", 20, 1, -1]], [], 10), None),
        (([["bad", "A", 20, -1, 0]], [], 10), None),
        ((stock(), [["o", 0, []]], 10), None),
        ((stock(), [["o", 0, [["A", 1], ["A", 0]]]], 10), None),
        ((stock(), [["o", 0, [["missing", 3], ["A", -2]]]], 10), None),
    ]
