# Check task

**High value when a choice changes the answer.** On [12 Python repairs](../quality/clarify31/README.md), asking for the missing rule raised solves from **6 to 11**. All five gains came from simulated user decisions. Clear tasks stayed at 5/6. On [12 public functions](../quality/public32/README.md), Short and Check task + Short both solved 10.

## What you see

Check task starts **on** in GA1A browser chat. Use the switch beside **?** to skip it. Paste code or numbers into **Fixed input** if you want them separate from your instructions.

1. Qwen reads the request with up to 256 thinking tokens. It shows its goal and plan and starts answering automatically if clear.
2. If Qwen asks a question, give a complete rule such as “Use the latest match on ties.” You can also go back to edit. An incomplete check stops with your request intact.
3. The answer uses the original request, data and any confirmed rule. The displayed summary stays out. The answer defaults to Short (512 thinking tokens). You can change it independently.

### Draft while asking

Enable **Options → Draft while asking** to let Qwen propose a likely rule and privately start one answer while you decide. It requires standard decoding and batching. If there is no usable proposal, answer the question yourself.

- **Confirm this rule** uses the work already done. If generation is still running, the answer appears when it finishes.
- **Enter a different rule** to discard the draft and answer from the original input plus your correction. **Back to draft** discards the pending answer and keeps your request.

No provisional answer enters history, review or note suggestions. Chat cannot edit, save, commit or push project code. A wrong guess can add work. In a [small Jetson test](../quality/draft33/README.md) all six answers followed the selected rule, but Qwen also questioned one clear instruction. We have no measured time saving for this option.

## Reuse the original prompt on other models

If your inference server supports prefix caching, put stable instructions, history, files and the original question first. Append the check instructions last. For the answer, reuse the exact same starting tokens on the same model and cache, replacing only the check instructions with any confirmed clarification. Keep the cache private to the user. Measure reused tokens and total time against a fresh answer.

[One long request](../quality/clarify31/README.md#what-did-caching-buy) reused **21,517 of 22,092 tokens (97.4%)**. Checking and answering together took 70.29 s versus 61.66 s for a fresh answer with the decision already supplied. Short prompts reused just 13 tokens each. Caching can save repeated reading. The accuracy gain came from clarifying requirements.

[Browser settings and limits](README.md#check-task) · [Back to the overview](../README.md#what-made-the-difference)
