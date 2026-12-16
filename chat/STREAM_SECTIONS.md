# Revising a streamed file through the headless API

[stream_sections.py](stream_sections.py) is an opt-in Python client for ordered, independently checkable sections. It works with the GA1A headless gateway through a trusted SSH forward. No gateway upgrade, model changes or additional services are needed on 1.10.1. The [device comparison](../quality/stream92/README.md) also uses a private 1.11.0 gateway.

Use it when the client owns an output contract, such as a group of declarations followed by a changing set of rules. A revised request can reuse complete leading sections that still satisfy the contract. The client sends the full revised specification and requests only the remaining code. Previously generated text stays in client memory. The model sees no copy of it on the revised turn, so the specification must include every interface and dependency the remaining sections need.

Ordinary API requests and Cline keep their existing behavior. There is no automatic reuse of rejected responses, tools, approvals or Cline XML. When a user changes an open-ended design, a client without an independent check should submit a fresh request.

## Try the measured example

Start in the source checkout with Python 3.10 or newer. Get the forwarded editor port and key from the [owner session](../ga1a_os/HEADLESS.md). Enter the key privately at the prompt. Run only on an idle, dedicated gateway. This sends two synthetic prompts. The initial stream takes tens of seconds.

```python
from getpass import getpass
from chat.stream_sections import Gateway, revise
from quality.stream92.cases import plan, valid

api = Gateway(int(input("Forwarded editor port? ")), getpass("API key? "))
initial = plan("python", False)
updated = plan("python", True)
partial = api.interrupt(initial, after_lines=201)
result = revise(initial, updated, partial, api.generate,
                check_prefix=valid,
                check_complete=lambda spec, text: valid(spec, len(spec.sections), text))
print(result.kept_lines, "lines reused")
print(len(result.text.splitlines()), "lines checked")
```

For a real UI, use `draft = api.draft(initial, on_chunk)`. The callback receives each visible text fragment. Return exactly `True` when a new revision is ready. This closes the stream on that fragment and checks the request ID and status. If `draft.interrupted` is true, use `draft.text` as the partial input above. When a normal stream finishes, validate the full response before showing it as final. Keep a revision counter in the UI and discard any result superseded while the request was in flight. Escape output for display. Never execute streamed code.

## Define a contract

1. Create a [Plan](stream_sections.py) with a private scope identifier, shared instructions and a tuple of pairs. Each pair contains a section instruction and its expected line count. Rotate the scope whenever the checkout, files, dependencies, model, shared context or user changes. Supply the full requirements in the plan. The scope stays local.
2. Use trusted local code for both checks. `check_prefix(updated, count, text)` must check **all** of the first `count` sections against the revised requirements. `check_complete(updated, text)` must reject any wrong, missing, stale or duplicated content. The [sample validators](../quality/stream92/cases.py) inspect text and Python syntax trees without running code. Do not ask the model to write or perform its own checks.
3. Reuse stops at the first changed, incomplete or rejected section. A missing newline ends eligibility. Changed scope or shared instructions, CR characters or more than 262,144 draft characters disable reuse. A failed combined result allows one fresh generation. A cutoff, interrupted connection or busy gateway raises an error. These errors never cause an automatic resend.
4. Keep the draft and revision within a single client task. Only validated text is returned. Applying it needs the usual approval and source-version checks. The gateway can retain prompt cache state, usage counters and server logs. The client does not write a draft to disk.

The adapter uses the live gateway's direct text path with `qwen4-off` and a 3,072-token response limit. A client behind a different bridge may encounter task checking. Arbitrary partial lines, unknown section lengths, dependencies inferred only from earlier generated code and unstructured prompts are outside the measured contract.
