"""Local one-task guidance. No file access, model calls or conversation state."""
import re

# Each profile is stand-alone. Include only the selected one in the answer request.
PROFILES = {
    'design-critique': ('Design critique', """Identify the user's goal and what should draw their attention first. Trace one likely path from the current screen to the next action. Check whether grouping, reading order, labels and feedback point to that action.
Check the relevant states (loading, empty, filtered, unavailable, error and success). Distinguish missing records from missing activity. Check keyboard access, focus, contrast and narrow layouts only where evidence allows. Never infer measured contrast or rendered spacing from a description.
Lead with the most consequential observation. For each real issue, name the element, the evidence, the impact and a specific remedy. Retain what works. If the design is sound, say so. If a decision turns on missing evidence, name exactly what to inspect. Default to feedback. Implement changes only when requested."""),
    'frontend': ('Frontend design', """Build the requested interface in the project's existing stack and visual language. Identify the primary action and organize content around it. Establish clear type hierarchy, consistent spacing, alignment and readable contrast. Reuse existing components and tokens. Avoid unrelated redesigns and new dependencies.
For a new design, choose a visual direction suited to its audience. Decide what anchors the first viewport, align supporting details to a shared grid and use accent color purposefully. Let related content share space. Reserve panels and borders for meaningful groups. Reflow by priority on small screens.
Use semantic structure, labels, native controls, keyboard operation and visible focus. Scope styles. Preserve data bindings, events, IDs, API contracts and state transitions. Put feedback next to what it describes. Handle relevant loading, empty, error and populated states without inventing data.
Check the proposed layout against long labels, text zoom, a narrow viewport and desktop. Look for overflow, clipping and unreachable actions. Provide the smallest complete working change in the requested format. Distinguish suggested checks from tests actually run.
Trace each state and inspect boundary values including fractional widths. Check selector scope, box sizing, padding and borders, and verify that accessible references resolve to the right element. Review the requirements before responding. Check your proposed answer for errors, missing constraints and unsupported assumptions. Return only the requested result."""),
    'ux-writing': ('Interface wording', """Identify who is reading, which object or action the text refers to, the known state and the next available action. Keep the product's language, tone and terminology. Distinguish no results, filters, pending verification and failure. Never claim success, loss or a recovery option without evidence.
Lead with ready-to-use wording. Prefer familiar concrete words, specific verbs for actions and a brief explanation only where useful. Keep labels distinct and meaningful out of context. Preserve placeholders, markup, localization keys, plural rules and length limits.
If different facts require different wording, give clearly conditional variants or ask for the one missing fact. Otherwise give one recommendation. Change only the requested copy unless the user requests implementation."""),
}

REASONING = {
    'math': ('Mathematical reasoning',
             'Identify the requested quantity and units. Translate each fact into an equation. '
             'For conditional probabilities count only compatible outcomes and weight unequal cases. '
             'Keep exact values until the last step. Check by substitution or bounds, reduce fractions '
             'by the greatest common divisor and round only as requested.'),
    'algorithm': ('Algorithmic reasoning',
                  'Identify the state, allowed transitions, objective and stopping condition. '
                  'Choose a method that covers every valid case without double counting. '
                  'Check a boundary case and a small example against the original requirements.'),
    'exact-text': ('Exact text processing',
                   'Keep the source literal, including case, separators and repeated characters. '
                   'Determine the index base and step before scanning. Track offsets in small blocks, '
                   'checking both endpoints and the expected output length. For groups, check that all '
                   'group and separator lengths sum to the input length.'),
    'constraints': ('Output constraints',
                    'Separate the content request from the required shape of the response. '
                    'Draft within the limits, then check every count, required phrase, forbidden item, '
                    'position, case and delimiter on the final text. Include only the requested output.'),
}
PROFILES.update(REASONING)
ALGORITHM_CHECKS = {
    'signature': 'Preserve the supplied function name, parameters, defaults and return contract. '
                 'Match examples, including ordering and mutation rules. Respect any code-only format.',
    'function': 'Derive the function interface from the request and any examples or callers. '
                'Check types, ordering, ties and mutation rules. Provide working code in the requested language.',
    'optimization': 'For search or counting, combine equivalent states with the correct cost or multiplicity. '
                    'Check global optimality and the final transition. A feasible example alone cannot prove a minimum.',
}

COMMANDS = {**{name: name for name in PROFILES}, 'plain': None,
            'maths': 'math', 'algorithmic': 'algorithm',
            'design:design-critique': 'design-critique', 'design:ux-writing': 'ux-writing',
            'frontend-design': 'frontend'}
PREFIX = re.compile(r'^\s*/([\w:-]+)(?=\s|$)')

# Match nearby actions and objects outside fenced code, inline code and quotations.
LITERAL = re.compile(r"(?ms)^[ \t]*>[^\n]*|(```|~~~).*?(?:\1|\Z)|`[^`\n]*`|"
                     r'''"[^"\n]*"|“[^”\n]*”|(?<!\w)'[^'\n]*'(?=\W|$)''')
UI = (r'(?:ui|ux|user interface|layout|mockup|wireframe|screen|web ?page|page|homepage|'
      r'website|dashboard|sidebar|navigation|navbar|modal|dialog|form|buttons?|toolbar|menu|'
      r'html|css|front[ -]?end|visual hierarchy|web app|search bar|footer|hero section|pricing table|'
      r'(?:checkout|onboarding|registration|sign[ -]?up|log[ -]?in) flow|'
      r'(?:responsive|product|image) grid|(?:settings|checkout|side|control) panel|'
      r'(?:product|checkout|pricing|profile) cards?|hero banner|navigation bar|'
      r'web design|site header|dropdown|carousel|dialogue|search box|date picker|'
      r'checkout flow|mobile preview|mobile view|web form|css grid|html markup)')
COPY = (r'(?:microcopy|ux (?:copy|writing)|ui (?:copy|text)|wording|tooltips?|placeholder|help text|'
        r'(?:button|field|menu|link|form|tab|dialog|banner|screen|page|interface|tooltip|'
        r'empty[ -]state|error|validation|success|confirmation|toast|notification) '
        r'(?:copy|labels?|text|messages?|title|caption)|(?:error|success|warning) toast|'
        r'helper text|hint text|inline error|validation copy|call to action|alt text)')
REVIEW = (r'(?:critique|review|evaluate|assess|audit|feedback on|what do you think of|'
          r"what(?: is|[’']s) wrong with)")
WRITE = (r'(?:write|rewrite|reword|(?:re)?phrase|shorten|clarify|simplify|draft|polish|suggest|'
         r'improve|change|update|fix|review|replace|make|need|give me|propose|compose|tweak)')
BUILD = (r'(?:build|design|redesign|implement|create|generate|make|style|restyle|render|code|'
         r'improve|update|fix|add|change|adjust|move|convert)')
# Filter out excluded changes before looking for competing intents. This is a
# classifier-only view. The original request retains the full constraints.
EXCLUSION = re.compile(r"\b(?:do not|don[’']t|never|avoid|without|preserving)\b[^.!?;,\n]*")
OTHER = re.compile(r'\b(?:backend|back end|database|sql|endpoint|tests?|api|parser|regex|'
                   r'logs?|stack trace|explain|how does|what does|system design|'
                   r'design pattern|architecture|page cache|memory layout|file layout|data layout|'
                   r'code review|class design|schema|cache key|pagination logic|compiler|'
                   r'algorithm|script|python|the build|was asked to|command line|cli|'
                   r'exception|return only the corrected function|service design|parsing|terminal|'
                   r'linter|command-line|function signature|source code analysis|file system|'
                   r'network interface|schema design|package manager|code generator|caching strategy)\b')
# Uncertainty about the data is often the reason for a wording request.
# Suppress hypothetical actions, not every task containing the word "might".
HYPOTHETICAL = re.compile(r'\bmight\s+(?:want to\s+)?(?:'+BUILD+'|'+WRITE+'|'+REVIEW+r')\b')


def intent(action, target):
    return re.compile(r'\b' + action + r'\b[^.!?;\n]{0,64}\b(?:' + target + r')\b')


COPY_REQUEST = intent(WRITE, COPY)
EMPTY_COPY = intent(r'(?:write|rewrite|reword|phrase|shorten|draft)', r'empty[ -]state')
COPY_FOR_UI = intent(WRITE + r'\s+(?:the |a |better |clearer |new |shorter |brief |short ){0,4}'
                     r'(?:text|labels?|copy|message|caption|title|headline) (?:on|for|of|in)',
                     UI + r'|(?:link|field|banner|toast|tab|input|alert|drawer|empty state)')
RENAME = intent(r'(?:rename|relabel|better name for|what (?:should|could) (?:we|i) (?:call|label))',
                r'(?:button|tab|link|field|menu item|action)')
BUTTON_TEXT = intent(r'what (?:should|could)', r'(?:button|label|message|tooltip|link|toast|banner) (?:say|read)')
REVIEW_REQUEST = intent(REVIEW, UI + r'|(?:design(?! of)|prototype|usability|accessibility|empty[ -]state)')
REVIEW_QUESTION = intent(r'(?:^\s*(?:is|are|does|what|which)|check|find)',
                         r'(?:hierarchy|accessibility|usability|confusing|readable|intuitive|obvious|'
                         r'cluttered|clear|visually|easy to|hard to|make sense|stand out|accessible)')
UI_ELEMENT = re.compile(r'\b' + UI + r'\b')
BUILD_REQUEST = intent(BUILD, UI)
MARKUP = intent('write', r'(?:html|css)')
FOLLOWUP_BUILD = re.compile(r'\b(?:build|implement|create|design|code) (?:it|this|that)\b')
VISUAL_REQUEST = intent(r'(?:fix|improve|adjust|change|increase|reduce|make)',
                        r'(?:typography|font size|contrast|breakpoints?|mobile layout|'
                        r'(?:it|this|that) (?:responsive|mobile[- ]friendly))')


# In exact HTML encoding and CSS declaration tasks the profile can lose literal
# text. Explicit commands and system defaults still select the requested profile.
SNIPPET = re.compile(r'\b(?:return|give|reply|output|supply|provide)\s+(?:only|just|exactly|with only)\b'
                     r'|\b(?:no (?:extra )?(?:whitespace|markdown|spaces)|without (?:spaces|markdown))\b')
ENCODING = re.compile(r'\b(?:named (?:html )?entit(?:y|ies)|html entit(?:y|ies)|'
                      r'encode (?:the |both |all )?[^.\n]{0,48}(?:ampersand|angle bracket)s?)\b')
DECLARATION = re.compile(r'\bdeclarations?\b')


# An output reminder is separate from specialist selection. The caller must
# opt in to adding it to an ordinary, direct snippet answer.
FORMAT_REMINDER = ('Follow the requested output format exactly. Omit headings, Markdown, quotes, reasoning and explanations unless explicitly requested. Return only the requested result.')


# Recognize what was requested, independently of any test suite. In particular
# an example quoted in a review or pasted code alone must not become a task.
FUNCTION = re.compile(
    r'\b(?:write|implement|complete|define|create|code|finish|provide|return|fill in)\s+'
    r'(?:(?:a|an|the|this|following|only|new|complete|simple|efficient|pure|recursive|async|'
    r'python\d?|javascript|typescript|java|rust|helper)\s+){0,6}(?:functions?|methods?)\b'
    r'|\b(?:return|provide) (?:only )?(?:a )?(?:complete )?python solution\b')
SIGNATURE = re.compile(r'\b(?:async\s+)?def\s+\w+\s*\(|\bfunction\s+\w+\s*\(', re.I)
CALLABLE = re.compile(r'\b(?:function|method)\s+(?:named |called )?`?\w+\s*\(', re.I)
STUB = re.compile(r'^\s*(?:async\s+)?def\s+\w+\s*\([^\n]*\)\s*(?:->[^:\n]+)?:\s*'
                  r'(?:\.\.\.|pass)?\s*$', re.I)
NON_COMPUTE = re.compile(
    r'\b(?:review|debug|refactor|document|unit tests?|shell command|deploy script|was asked to|'
    r'build (?:a|an|the) (?:app|service|api|site|plugin)|api endpoint|database migration|'
    r'(?:send|deliver) [^.!?\n]{0,40}\b(?:e-?mails?|notifications?)|stack trace|git diff)\b')
OPTIMIZE = re.compile(
    r'\b(?:shortest|longest|lowest|least[ -]cost(?:ly)?|cheapest|optimal|minimum(?:[ -]cost)?|maximum(?:[ -]weight)?) '
    r'(?:total |possible |number of |round[ -]trip )?(?:route|fare|cost|tour|distance|path|journey|'
    r'weight|profit|score|sum|schedule|time|duration|steps|moves|operations|subsequence|substring|flow|spanning tree)\b')
COUNT_CASES = intent(r'(?:how many|count|number of)',
                     r'(?:ways|arrangements|partitions|subsets|sets|combinations|paths|permutations|'
                     r'sequences|orderings|assignments|colorings|configurations)')
ALGORITHM = re.compile(r'\b(?:design|implement|devise|find|give|write)\s+'
                       r'(?:(?:a|an|the|efficient|optimal|fast|new) ){0,3}algorithm\b')
COMPUTE = re.compile(r'\b(?:calculate|compute|determine|find|solve|evaluate|give|what is|what are|'
                     r'what[’\x27]s|how many|how much|how long|how far|how fast|how old|'
                     r'how often|how tall|how large|what (?:fraction|percentage|proportion))\b')
SEARCH = re.compile(r'\b(?:which|return|provide|output|minimi[sz]e|maximi[sz]e)\b')
MIXED = re.compile(r'\b(?:and|then|also)\s+(?:write|compose|draw|design|review|build|'
                   r'critique|rewrite)\s+(?:a |an |the |this )?(?:poem|essay|story|'
                   r'function|algorithm|web ?page|screen|landing page|dashboard|form|layout)\b')
MATH = re.compile(r'\b(?:probability|odds|expected value|expectation|probabilities|'
                  r'percentage|fraction|ratio|mean|median|variance|standard deviation|'
                  r'integral|derivative|roots?|equation|product of|sum of|'
                  r'greatest common divisor|least common multiple)\b')
EXPRESSION = re.compile(r'\d+\s*(?:times|multiplied by|divided by|plus|minus)\s*\d+|'
                        r'\d+\s*[-+*/×÷^%]\s*\d+\s*[-+*/×÷^%]\s*\d+')
TEXT = re.compile(r'\b(?:letters?|characters?|digits?|substrings?|code points?|vowels?|consonants?)\b')
OCCURRENCES = re.compile(r'\b(?:how many times does [a-z]? *appear in|count (?:all )?'
                         r'(?:occurrences|runs) of|lengths? of (?:each |every |all )?'
                         r'(?:(?:consecutive|contiguous|maximal) )?runs? of)\b')
TEXT_ACTION = re.compile(r'\b(?:count|how many|extract|take|read|return|give|list|print|output|select|'
                         r'reverse|remove|replace|concatenate|join|split|lengths?|indices|positions?)\b')
TEXT_BOUNDARY = re.compile(r'\b(?:consecutive|repeated|contiguous|runs?|stride|offsets?|indices|'
                           r'positions?|every|occurrences?|strings?|ascii|unicode)\b')
# A single concrete output requirement (e.g. an explicit word limit) can
# warrant a check. Format words alone need a second independent signal.
LIMIT = re.compile(
    r'\b(?:exactly|at least|at most|fewer than|less than|more than|no more than|'
    r'minimum of|maximum of|under|over) (?:\d+|\w+) (?:italic |bold |highlighted |text ){0,2}'
    r'(?:words?|sentences?|letters?|characters?|lines?|paragraphs?|sections?|bullets?|'
    r'bullet points?|items?|names?|headlines?|times?|placeholders?|keywords?|phrases?)\b'
    r'|\b\d+ or (?:more|less|fewer) (?:words?|sentences?|paragraphs?|characters?|lines?)\b')
OUTPUT_RULE = re.compile(
    r'\b(?:start|begin|end|finish) (?:your |the )?(?:entire )?(?:answer|response|output) with\b'
    r'|\b(?:must|should|please) (?:start|begin|end|finish) with\b'
    r'|\b(?:all lowercase|all uppercase|no other language|word (?:for|by) word|'
    r'double (?:angular brackets|quotation marks|quotes)|(?:avoid|include|never use) the (?:word|phrase)|'
    r'(?:exact|final) phrase|(?:choose|pick) one (?:phrase|answer|option)|'
    r'(?:each|every) section (?:should|must)|(?:post ?script|note) starting with)\b')
FORMAT_SIGNALS = (
    r'\b(?:starting|beginning|ending|finishing) with\b',
    r'\b(?:all caps|uppercase|lowercase|capital letters|lower case|upper case)\b',
    r'\b(?:no (?:commas?|punctuation|markdown|spaces)|(?:do not|don[’\x27]t|never|must not) '
    r'(?:use|mention|include|contain))\b',
    r'\b(?:json|bullet points?|numbered list|markdown table)\b',
    r'\b(?:entire|whole) (?:response|answer|output)\b',
)
CONTENT = re.compile(r'\b(?:write|compose|draft|respond|answer|response|reply|produce|return|name|need|'
                     r'output|generate|summari[sz]e|describe|give|tell|create|translate|list|repeat)\b')
QUANTITY = re.compile(r'\b(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|'
                      r'half|twice|double|triple|quarter)\b')
ARITHMETIC = re.compile(r'\b(?:calculate|compute|evaluate|solve|how (?:many|much|long|far|fast|old)|'
                        r'total|(?:least|greatest) number|average|per (?:hour|minute|day|week|month|year))\b')


def algorithm_variant(question):
    if SIGNATURE.search(question) or CALLABLE.search(question):
        return 'signature'
    if FUNCTION.search(LITERAL.sub(' ', question).casefold()):
        return 'function'
    return 'optimization'


def reasoning(prose, raw):
    if (OPTIMIZE.search(prose) and (COMPUTE.search(prose) or SEARCH.search(prose))
            or COUNT_CASES.search(prose)
            or ALGORITHM.search(prose)):
        return 'algorithm'
    if OCCURRENCES.search(prose) or (TEXT.search(prose) and TEXT_ACTION.search(prose) and (
            TEXT_BOUNDARY.search(prose) or re.search(r'\b(?:count|how many|extract|reverse)\b', prose))):
        return 'exact-text'
    if COMPUTE.search(prose):
        if (MATH.search(prose) or re.search(r'\bsolve for\b', prose)
                or (ARITHMETIC.search(prose) and len(QUANTITY.findall(prose)) >= 2)
                or EXPRESSION.search(prose)):
            return 'math'
    if CONTENT.search(prose) and (
            LIMIT.search(raw) or OUTPUT_RULE.search(raw)
            or sum(bool(re.search(rule, raw)) for rule in FORMAT_SIGNALS) >= 2):
        return 'constraints'


def automatic_design(prose, format_hint):
    if OTHER.search(prose):
        return None
    if UI_ELEMENT.search(prose) and re.search(r'\b(?:feedback|critique|design review) only\b', prose):
        return 'design-critique'
    matches = set()
    for clause in re.split(r'[.!?;\n]|\b(?:and then|and|then)\b', prose):
        if any(pattern.search(clause) for pattern in (COPY_REQUEST, EMPTY_COPY, COPY_FOR_UI, RENAME, BUTTON_TEXT)):
            matches.add('ux-writing')
        elif REVIEW_REQUEST.search(clause) or (REVIEW_QUESTION.search(clause.strip()) and UI_ELEMENT.search(clause)):
            matches.add('design-critique')
        elif BUILD_REQUEST.search(clause) or VISUAL_REQUEST.search(clause) or MARKUP.search(clause):
            matches.add('frontend')
    if not matches and FOLLOWUP_BUILD.search(prose) and UI_ELEMENT.search(prose):
        return 'frontend'
    if matches == {'frontend'} and SNIPPET.search(prose) and (
            ENCODING.search(prose) or DECLARATION.search(prose)):
        return 'format' if format_hint else None
    return matches.pop() if len(matches) == 1 else None


def automatic(question, *, format_hint=False):
    raw = LITERAL.sub(' ', question).casefold()
    prose = EXCLUSION.sub(' ', raw)
    if HYPOTHETICAL.search(prose) or prose.lstrip().startswith(('/', '<', '{', '[')):
        return None
    # Distinguish output in a requested form from a UI form.
    ui_prose = re.sub(r'\bin (?:the|a) form (?:of\b|(?=[^a-z]))|\bform (?:a|an|the)\b|\[\w+\]', ' ', prose)
    design = automatic_design(ui_prose, format_hint)
    if MIXED.search(prose) and (COMPUTE.search(prose) or TEXT.search(prose)):
        return None
    if design or NON_COMPUTE.search(prose):
        return design
    if re.match(r'\s*(?:explain|what does|how does)\b', prose):
        return None
    if UI_ELEMENT.search(ui_prose) and not re.search(r'\bpython\b', prose):
        return None
    if FUNCTION.search(prose) or STUB.match(question):
        return 'algorithm'
    if UI_ELEMENT.search(ui_prose):
        return None
    return reasoning(prose, raw)


# Enable only workflows that cleared the paired screens in quality/loop51.
# A manual command or a frozen research comparison always uses the full profile.
AUTOMATIC_FULL = frozenset({'optimization', 'exact-text'})
AUTOMATIC_SHORT = {
    'function': 'Match the callable in the examples, including argument order and result type. '
                'For code-only requests omit backticks.',
}


def select(question, *, format_hint=False, trial=False):
    """Classify only the user request. Keep commands and original wording intact."""
    prefix = PREFIX.match(question)
    if prefix:
        name = prefix[1].casefold()
        if name not in COMMANDS:
            return None
        if not question[prefix.end():].strip():
            raise ValueError('Add a task after the specialist command.')
        key = COMMANDS[name]
    else:
        key = automatic(question, format_hint=format_hint)
        if key == 'format':
            return dict(key=key, label='Exact output', source='Automatic', guidance=FORMAT_REMINDER)
    if not key:
        return None
    label, steps = PROFILES[key]
    if key in REASONING:
        variant = {}
        if key == 'algorithm':
            kind = algorithm_variant(question)
            variant['variant'] = kind
            steps += ' ' + ALGORITHM_CHECKS[kind]
        guidance = (f'GA1A specialist guidance for this task only — {label}\n' + steps +
                    ' Follow the requested answer format exactly. Do not add explanations, '
                    'formatting or tool calls unless requested or required by higher-priority instructions.')
        domain = variant.get('variant', key)
        if not prefix and not trial and domain not in AUTOMATIC_FULL:
            guidance = AUTOMATIC_SHORT.get(domain)
            if not guidance:
                return None
        return dict(key=key, label=label, source='Manual' if prefix else 'Automatic',
                    guidance=guidance, **variant)
    guidance = (f'GA1A specialist guidance for this task only — {label}\n'
                'Follow the user’s actual scope, confirmed requirements, language, output format and tool rules. '
                'For advice or questions, do not make edits. '
                'Use these checks where relevant. Do not claim access to unseen screens or files.\n' + steps)
    return dict(key=key, label=label, source='Manual' if prefix else 'Automatic', guidance=guidance)
