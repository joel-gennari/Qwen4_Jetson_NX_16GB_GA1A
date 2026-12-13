# Check task

**High value when a choice changes the answer.** On [12 Python repairs](../quality/clarify31/README.md), asking for the missing rule raised solves from **6 to 11**. All five gains came from simulated user decisions. Clear tasks stayed at 5/6. On [12 public functions](../quality/public32/README.md), Short and Check task + Short both solved 10.

## What you see

Check task starts **on** in GA1A browser chat. Use the switch beside **?** to skip it. Paste code or numbers into **Fixed input** if you want them separate from your instructions.

1. Qwen reads the request with up to 256 thinking tokens. It shows its goal and plan and starts answering automatically if clear.
2. If Qwen asks a question, give a complete rule such as “Use the latest match on ties.” You can also go back to edit.
3. The answer uses the original request, data and any confirmed rule. The displayed summary stays out. The answer defaults to Short (512 thinking tokens). You can change it independently.

If the check is incomplete, **Back to draft** lets you edit or retry. **Continue without checking** sends your original request once with the same fixed input, selected context and thinking setting. Check task stays on for the next message. This option only appears when the check is unusable. A valid question still needs your decision.

### Draft while asking

With standard decoding and batching, **Check task** automatically starts one private answer in memory when Qwen proposes a rule. There’s no extra switch. Without a proposed rule, only an eligible shared helper can start. Other decoding and batching settings wait for your reply.

- **Confirm this rule** uses the work already done. If generation is still running, the answer appears when it finishes.
- **Enter a different rule** to drop the proposed answer. Qwen uses the original input and your correction. It can recheck a separately prepared helper. **Back to draft** discards the pending answer and keeps your request.

No provisional answer enters history, review or note suggestions. Chat cannot edit, save, commit or push project code. A wrong guess uses the model slot and can add work. Qwen can also [question a clear instruction](../quality/draft33/README.md).

In [four Jetson trials](../quality/overlap34/README.md), confirming after three seconds cut the combined wait after confirmation from **19.49 to 7.40 seconds**. You can save up to the time you spend deciding, limited by the draft duration. With a different rule, cancellation took extra time on some prompts. The largest extra wait we measured was **2.52 seconds**. Larger inputs could take longer. Qwen can reuse cached input, but keeps the rejected answer out of the new request.

**In VS Code**, the [GA1A editor endpoint](CLINE.md#how-decisions-work) asks through Cline. Use the reply commands shown in the question. The raw API skips this step.

## Automatic component reuse

When a task names several files, the same check asks which files matter. Cline can supply a short list of relative filenames. Project Chat can use the excerpts you already selected. A local pass follows simple `from .module import name` lines from one named entry point through supplied Python excerpts or pasted `--- path.py` sections. It never opens extra files. Missing imports, aliases and dynamic loading can leave gaps.

For example, try this request with standard settings.

```text
In both cases create core/area.py with area(w, h) returning width times height.
Update price.py to charge by area. Our contract says net, but the store
specification says gross. Both apply and neither has priority.
```

If Qwen asks a question and identifies an independent helper, GA1A can prepare that helper first. The user can also mark an unconditional requirement with “in both cases”. A separate private request sees just that sentence. It gets up to 384 tokens with thinking off. Only one new, self-contained Python function with a named file and explicit arguments qualifies. A clear request skips this extra call.

- GA1A checks the signature and a restricted syntax tree. It cannot prove the calculation is right. No code is executed, saved, merged or sent to a client tool.
- If a user changes the rule, incomplete work and the proposed answer are dropped. A completed helper may go to the answer model as **untrusted scratch work** to verify. A correction naming a file or function, changing scope or lacking a recognizable link to the decision skips the helper. These checks are conservative heuristics. Review the final code.
- The helper can consume model time, displace a cached prompt and delay a quick confirmation. The simple fallback is the original private draft. Back, cancellation and a fresh check clear the pending work. In the editor it also expires after ten minutes.

[Component tests](../quality/components40/README.md) · [Manual kite-to-light split](../quality/scene38/README.md) · [Why we drop whole rejected answers](../quality/shared36/README.md)

## Reuse the original prompt on other models

If your inference server supports prefix caching, put stable instructions, history, files and the original question first. Append the check instructions last. For the answer, reuse the exact same starting tokens on the same model and cache, replacing only the check instructions with any confirmed clarification. Keep the cache private to the user. Measure reused tokens and total time against a fresh answer.

[One long request](../quality/clarify31/README.md#what-did-caching-buy) reused **21,517 of 22,092 tokens (97.4%)**. Checking and answering together took 70.29 s versus 61.66 s for a fresh answer with the decision already supplied. Short prompts reused just 13 tokens each. Caching can save repeated reading. The accuracy gain came from clarifying requirements.

[Browser settings and limits](README.md#check-task) · [Back to the overview](../README.md#what-made-the-difference)
