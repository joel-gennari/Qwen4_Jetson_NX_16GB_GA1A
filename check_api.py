"""Post-hoc checks through the Mac tunnel. No private input or generated code execution."""
import json
import urllib.request

def ask(case, prompt, **options):
    body = dict(model="qwen4", messages=[dict(role="user", content=prompt)],
                seed=1, temperature=0, max_tokens=128, cache_prompt=False, **options)
    req = urllib.request.Request("http://127.0.0.1:8094/v1/chat/completions",
                                 json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=360) as response:
        r = json.load(response)
    print(json.dumps(dict(case=case, answer=r["choices"][0]["message"]["content"],
                          finish=r["choices"][0]["finish_reason"], timings=r["timings"])), flush=True)


if __name__ == "__main__":
    ask("invoice-schema", "Extract only paid invoice numbers from this message. Invoice 105 is unpaid, 106 was paid on Friday, 107 was cancelled, 108 has been paid. Return only a JSON array of integers.",
        response_format={"type": "json_schema", "json_schema": {"name": "invoices", "strict": True,
                         "schema": {"type": "array", "items": {"type": "integer"}}}})
    rows = [f"Entry {i:03d} records orchard number {(i*87+31)%997:03d} and a shipment of {(i*47+1)%251} pears."
            for i in range(260)]
    rows[119] = "Entry 119 records the secret verification phrase: orange lighthouse."
    ask("long-lookup", "\n".join(rows) + "\nReturn only the secret verification phrase from entry 119.")
