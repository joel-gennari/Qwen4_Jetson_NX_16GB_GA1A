"""Build one reversible Qwen4 template from a verified, local /props chat_template."""
import argparse
from hashlib import sha256
from pathlib import Path

STOCK = '529011739d28ea415eb66acad3f93e30e7b62c1b6706b90958ed8519efeb53c3'
ANCHOR = '{#- Sort text-only tool-result runs'
RAW_JSON = 'Compute the result step by step internally. Double-check all boundary conditions. Return only the requested JSON array with no formatting or explanation.'
PER_ITEM = ('Implement the requested function at module level with the exact name and parameters. '
            'Keep it outside any test class. When a result is requested per input, return one result for each input in order.')

# Insert one fixed system message after the stock reasoning header. Never put
# user text in that role. Keep unrelated, multi-turn and tool prompts untouched.
GUIDANCE = r"""
{%- if effort == 'off' and not tools and messages | length == 1 -%}
    {%- set request = messages[0].get('content') -%}
    {%- if messages[0].get('role') == 'user' and request is string and request | length <= 2048 -%}
        {%- set text = request | trim | lower -%}
        {%- if '\n' not in text and '`' not in text and '<|' not in text -%}
            {%- set tail = text[:-1] if text[-1:] == '.' else text -%}
            {%- set tail = '. ' + tail -%}
            {%- if (tail[-26:-24] in ('. ', '? ', '! ') and tail[-24:] in ('return only a json array', 'output only a json array'))
                    or (tail[-25:-23] in ('. ', '? ', '! ') and tail[-23:] in ('return only a json list', 'output only a json list')) -%}
                {{- '<|im_start|>system\n@JSON@<|im_end|>\n' -}}
            {%- elif 'python' in text and '(' in text and ')' in text
                    and (text[:10] == 'implement ' or text[:7] == 'create ' or text[:6] == 'write ')
                    and ('implement ' in text or 'function ' in text)
                    and (' per ' in text or ' for each ' in text or ' for every ' in text)
                    and 'class' not in text and 'method' not in text and 'self' not in text -%}
                {{- '<|im_start|>system\n@FUNCTION@<|im_end|>\n' -}}
            {%- endif -%}
        {%- endif -%}
    {%- endif -%}
{%- endif -%}
""".replace('@JSON@', RAW_JSON).replace('@FUNCTION@', PER_ITEM)


def build(template):
    if sha256(template).hexdigest() != STOCK:
        raise ValueError('Unexpected stock template. Check /props and requalify before use.')
    source = template.decode('utf-8')
    if source.count(ANCHOR) != 1:
        raise ValueError('Missing or ambiguous message boundary')
    return source.replace(ANCHOR, GUIDANCE + ANCHOR).encode('utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    payload = build(args.source.read_bytes())
    with args.output.open('xb') as handle:
        handle.write(payload)
    print(sha256(payload).hexdigest())
