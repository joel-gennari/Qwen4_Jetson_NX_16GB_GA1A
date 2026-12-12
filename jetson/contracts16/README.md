# Round 16 answer guidance

The earlier quota answer placed the function on a class and returned one boolean for the batch. The calendar check returned fenced JSON and missed the last element. These were model responses. The existing function and JSON checks stay intact.

[build.py](build.py) inserts one fixed system message after the model's own reasoning header. It only considers a single plain user message up to 2,048 characters, with thinking off and no tools. Multiline text, backticks and special-token markers bypass the rule.

- An explicit final sentence asking to return or output only a JSON array or list gets a reminder to check boundaries and return only the array.
- Python creation requests that resemble a function signature and ask for a result per item get a reminder about a module-level function, its parameters and ordered results. Requests mentioning a class, method or `self` bypass this rule.

The template never interpolates user content into a system message. Caller system and developer messages, tools and later turns use the original template. A follow-up to a guided request can lose prefix reuse at the inserted message. The reminder does not enforce a schema or verify program behavior. It is an English-language heuristic and may miss other phrasing or misinterpret ambiguous requests.

## Reproduce and check

Extract the stock `chat_template` string from the pinned server's loopback `/props` as UTF-8, preserving exact bytes without an added newline. Keep both templates in a private scratch directory outside Git. The builder verifies the source digest and refuses to overwrite the destination.

```sh
python3 -B jetson/contracts16/build.py "$scratch/template.jinja" "$scratch/contract.jinja"
python3 -B -m unittest discover -s jetson/contracts16
```

Jinja2 enables three optional offline rendering tests. The builder and [server probe](probe.py) use the standard library. For a [guarded isolated trial](../../ROUND7.md), pass `--chat-template-file` pointing to the generated file. During that trial run `python3 -B contracts16/probe.py 18094` on the Jetson to check exact rendered prompts without model inference. The first trial used the current entry of [the message screen](../round16/json16.py) in place of RAW_JSON. The revised builder uses pilot4. Omit the flag to restore stock formatting. Continue to measure generated values, answer quality and speed separately.
