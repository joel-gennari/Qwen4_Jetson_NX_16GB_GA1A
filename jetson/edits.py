"""Two maintenance requests. Evaluate the returned module as syntax and data only."""
import argparse
import ast
import json
import re
from bench import generate

CHECKOUT = '''from decimal import Decimal, ROUND_HALF_UP


def money(amount):
    return Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def line_total(item):
    quantity = item["quantity"]
    if quantity <= 0:
        raise ValueError("quantity must be positive")
    return money(item["price"]) * quantity


def checkout(items, shipping, discount):
    if not items:
        raise ValueError("empty cart")
    subtotal = sum(line_total(item) for item in items)
    delivery = money(shipping)
    reduction = money(discount)
    total = subtotal + delivery - reduction
    return {
        "subtotal": subtotal,
        "shipping": delivery,
        "discount": reduction,
        "total": money(total),
    }


def receipt(order):
    lines = [
        f"Subtotal: {order['subtotal']:.2f}",
        f"Shipping: {order['shipping']:.2f}",
        f"Discount: {order['discount']:.2f}",
        f"Total: {order['total']:.2f}",
    ]
    return "\\n".join(lines)
'''

EVENTS = '''import json
from pathlib import Path


def read_events(path):
    events = []
    with Path(path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid event at line {line_number}") from exc
            if not isinstance(event, dict):
                raise TypeError(f"expected object at line {line_number}")
            events.append(event)
    return events


def by_category(events):
    groups = {}
    for event in events:
        category = event.get("category", "other")
        groups.setdefault(category, []).append(event)
    return groups


def write_summary(path, events):
    groups = by_category(events)
    counts = {name: len(group) for name, group in groups.items()}
    text = json.dumps(counts, indent=2, sort_keys=True)
    Path(path).write_text(text + "\\n", encoding="utf-8")
'''

CASES = [
    ("cart", CHECKOUT, 'In checkout, clamp reduction to subtotal using min, so a discount cannot pay for shipping. Add this just after reduction is computed. Reject negative delivery with ValueError("negative shipping") just after delivery is computed.',
     CHECKOUT.replace('    reduction =', '    if delivery < 0:\n        raise ValueError("negative shipping")\n    reduction =').replace('    total =', '    reduction = min(reduction, subtotal)\n    total =')),
    ("events", EVENTS, 'Skip whitespace-only lines at the start of the loop in read_events using if not line.strip(). In by_category, replace the default argument to get with an or expression so falsy categories also become "other".',
     EVENTS.replace('            try:', '            if not line.strip():\n                continue\n            try:').replace('event.get("category", "other")','event.get("category") or "other"')),
]

def match_code(answer, expected):
    fence = re.search(r'```(?:python|py)?\s*\n(.*?)```', answer, re.S)
    try:
        tree = ast.parse((fence.group(1) if fence else answer).strip())
    except SyntaxError:
        return False
    return ast.dump(tree) == ast.dump(ast.parse(expected))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18094)
    args = parser.parse_args()
    for name, source, change, expected in CASES:
        prompt = f"Edit this Python module. {change} Keep all other code unchanged. Return the entire updated module in one Python block and nothing else.\n```python\n{source}\n```"
        row = generate(args.port, (name, prompt, 640, None), 0)
        row["reference_ast"] = match_code(row["answer"], expected)
        print(json.dumps(row), flush=True)
