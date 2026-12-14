"""Local, one-task UI guidance. No file access, model call or conversation state."""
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

COMMANDS = {**{name: name for name in PROFILES}, 'plain': None,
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


def automatic(question, *, format_hint=False):
    prose = EXCLUSION.sub(' ', LITERAL.sub(' ', question).casefold())
    if OTHER.search(prose) or HYPOTHETICAL.search(prose) or prose.lstrip().startswith(('/', '<', '{', '[')):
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


def select(question, *, format_hint=False):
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
    guidance = (f'GA1A specialist guidance for this task only — {label}\n'
                'Follow the user’s actual scope, confirmed requirements, language, output format and tool rules. '
                'For advice or questions, do not make edits. '
                'Use these checks where relevant. Do not claim access to unseen screens or files.\n' + steps)
    return dict(key=key, label=label, source='Manual' if prefix else 'Automatic', guidance=guidance)
