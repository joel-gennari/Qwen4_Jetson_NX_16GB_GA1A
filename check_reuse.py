"""Test two different questions over one synthetic shared prefix on the active slot."""
import json
import time
import urllib.request

def send(label, prompt, cache=True):
    body = dict(model="qwen4", messages=[dict(role="user", content=prompt)],
                seed=1, temperature=0, max_tokens=32, cache_prompt=cache)
    request = urllib.request.Request("http://127.0.0.1:8094/v1/chat/completions",
                                     json.dumps(body).encode(), {"Content-Type":"application/json"})
    start = time.monotonic()
    with urllib.request.urlopen(request, timeout=240) as response:
        obj = json.load(response)
    result = obj["choices"][0]
    print(json.dumps(dict(case=label, cache_prompt=cache, wall_s=round(time.monotonic()-start,4),
                          answer=result["message"]["content"], finish=result["finish_reason"],
                          timings=obj["timings"])),flush=True)

if __name__ == "__main__":
    rows = [f"Entry {i:03d} records orchard number {(i*87+31)%997:03d} and a shipment of {(i*47+1)%251} pears."
            for i in range(56)]
    rows[16] = "Entry 016 records the verification phrase: red canoe."
    rows[43] = "Entry 043 records the verification phrase: green balloon."
    prefix = "\n".join(rows) + "\nReturn only the verification phrase from entry "
    send("prefix-first",prefix + "016.")
    send("prefix-second",prefix + "043.")
    send("prefix-second-no-cache",prefix + "043.",False)
