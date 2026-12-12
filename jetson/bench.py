"""Single-client, local-only smoke checks and decode timings. Never execute model output."""
import argparse
import json
import time
import urllib.request

CASES = [
    ("math", "What is 17 times 23? Reply with only the integer.", 24, "391"),
    ("facts", "What is the capital of Australia? Reply with only the city name.", 24, "Canberra"),
    ("json", 'Sort the numbers 9, 3, 8, 2, 5 ascending. Return only a JSON array of integers.', 48, [2, 3, 5, 8, 9]),
    ("prose", "In about 90 words explain how a refrigerator cools food. Include the roles of the compressor and evaporator. Use plain English.", 192, None),
    ("code", "Write a Python function called unique_in_order(items) that removes duplicates from a list of strings, preserving first appearance. Include a docstring and two example assertions.", 192, None),
]


def check(expected, answer):
    if expected is None:
        return None
    try:
        if isinstance(expected, list):
            return json.loads(answer) == expected
        return answer.strip().rstrip(".") == expected
    except ValueError:
        return False


def generate(port, case, repeat):
    label, prompt, limit, expected = case
    data = dict(model="qwen4", messages=[dict(role="user", content=prompt)],
                stream=True, cache_prompt=False, max_tokens=limit, temperature=0, seed=1)
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(data).encode(),
        {"Content-Type": "application/json"})
    start = time.monotonic()
    first = finish = None
    chunks = []
    timings = {}
    with urllib.request.urlopen(request, timeout=180) as stream:
        for line in stream:
            if not line.startswith(b"data: "):
                continue
            if line.strip() == b"data: [DONE]":
                break
            event = json.loads(line[6:])
            if "error" in event:
                raise RuntimeError(str(event["error"]))
            if event.get("timings"):
                timings = event["timings"]
            for choice in event.get("choices", []):
                part = choice.get("delta", {}).get("content")
                if part:
                    if first is None:
                        first = time.monotonic() - start
                    chunks.append(part)
                finish = choice.get("finish_reason") or finish
    answer = "".join(chunks)
    if not answer or "predicted_n" not in timings:
        raise RuntimeError(f"missing output or timings for {label}: {answer!r} {timings}")
    return dict(case=label, repeat=repeat, first_s=round(first, 4),
                total_s=round(time.monotonic() - start, 4), finish=finish,
                correct=check(expected, answer), timings=timings, answer=answer)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18094)
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args()
    for n in range(args.repeats):
        for case in CASES:
            print(json.dumps(generate(args.port, case, n)), flush=True)
