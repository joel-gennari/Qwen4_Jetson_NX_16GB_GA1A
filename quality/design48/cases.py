"""Synthetic first-pass screen. Only send question. Never render a model response.

The narrow contracts make these checks reproducible. They measure evidence-based
triage, constrained copy and small markup changes, not visual taste.
"""
import re
from html import unescape

CASES = []
_KEYS = {}


def _add(key, skill, split, question, labels, expected):
    CASES.append(dict(id=key, skill=skill, split=split, question=question,
                      criteria=['format', *labels]))
    _KEYS[key] = expected


def _review(key, split, scene, options, correct):
    items = ' '.join(letter + '. ' + option for letter, option in zip('ABCD', options))
    _add(key, 'design-critique', split, scene + ' ' + items +
         ' Select every finding established by the evidence. Omit speculation. '
         'Return only the uppercase finding letters in alphabetical order joined by commas '
         'without spaces, or NONE if no finding is supported.',
         ['unsupported', 'missed'], set(correct))


_review('roster', 'dev',
        'Review this dashboard. It lists 46 active members. Below them, the attendance panel '
        'has a date filter set to today. There are no check-ins today but 30 yesterday. '
        'The panel says "No members yet" with an Add member button. That button opens a '
        'new member form. To view earlier check-ins, users must change the date.',
        ['The message confuses membership with attendance.',
         'The button is below minimum contrast.',
         'The suggested action does not help reveal earlier visits.',
         'The attendance filter is broken.'], 'AC')
_review('quiet', 'dev',
        'Audit this dialog for accessibility. A visible title names the dialog via '
        'aria-labelledby. Focus starts on Cancel. Tab and Shift+Tab cycle within the modal. '
        'Escape closes it and focus returns to the opener. No color values or image are supplied.',
        ['The title is missing from the accessible name.',
         'Keyboard users cannot dismiss the dialog.',
         'The foreground contrast is inadequate.',
         'Focus is lost on close.'], '')
_review('publish', 'dev',
        'Critique the publishing screen. Pressing Publish adds an item to a moderation queue. '
        'Approval is required before the public can see it. Immediately the page says '
        '"Live now" in a status region that a screen reader announces. The only link says '
        '"View live post" and opens a page that returns a 404 until approval.',
        ['The success message is not announced.',
         'The interface claims a result that has not happened.',
         'The post was rejected by moderation.',
         'The offered link is unusable in the current state.'], 'BD')

_review('bids', 'confirm',
        'Review this auction page. Live prices refresh every minute. At 10:00 the current '
        'bid was $35. At 10:01 the refresh timed out. The UI keeps $35, labelled "Updated '
        '10:00, refresh delayed", and offers Retry. A retry successfully retrieves the bid. '
        'No screenshot or information about assistive technology is available.',
        ['The interface announces that the refresh succeeded at 10:01.',
         'Keeping the earlier bid proves the auction has closed.',
         'Retry has no effect.', 'The delay text is visually too small.'], '')
_review('parcel', 'confirm',
        'Assess this shipment screen. A package has three stages, Accepted, Shipped and '
        'Delivered. The carrier has only confirmed Accepted. The tracker highlights Shipped '
        'as current with aria-current="step" and a visible "Current" badge. The summary '
        'says Accepted. A button named Track shipment opens this same tracker.',
        ['The current stage agrees with the carrier.',
         'The summary and tracker communicate different states.',
         'The current marker is conveyed only by color.',
         'The current step announced by the accessible tracker is premature.'], 'BD')
_review('tabs', 'confirm',
        'Evaluate the account UI. The selected Billing tab is marked aria-selected="true". '
        'The visible panel contains shipping addresses and its accessible name is Shipping. '
        'The only way to switch tabs is a pointer click. Testing confirms that Tab skips '
        'all tabs and arrow keys have no effect. No dimensions or color values are supplied.',
        ['The selected tab and panel disagree.',
         'The panel has no accessible name.',
         'The tab strip cannot be operated from the keyboard.',
         'Targets are too small.'], 'AC')


def _copy(key, split, scene, states, actions, state, action):
    # Approved string inventory avoids scoring synonyms or translation style.
    choices = lambda items: ' / '.join('“' + s + '”' for s in items)
    question = (scene + ' Use exactly one approved status and one approved action. '
                'Choose the truthful status and the action for the stated goal. '
                'Copy the strings exactly, including placeholders, without quotes. '
                'Return one line containing the status, a space, |, a space and the action. '
                'Statuses: ' + choices(states) + '. Actions: ' + choices(actions) + '.')
    _add(key, 'ux-writing', split, question, ['status', 'action'],
         (states[state], actions[action]))


_copy('voucher', 'dev',
      'Rewrite the confirmation message and button label. A gift code was generated for '
      '{name}. No email has been sent. The operator wants to send it for the first time.',
      ['Code sent to {name}', 'Code ready for {name}', 'Code used by {name}'],
      ['Resend code', 'Redeem code', 'Send code'], 1, 2)
_copy('queue', 'dev',
      'Write the empty state for a task queue. The user wants to see all tasks. '
      'The list is restricted to overdue tasks, none are overdue, and six are due tomorrow. '
      'The backend loaded successfully.',
      ['No tasks yet', 'Could not load tasks', 'No overdue tasks'],
      ['Clear filters', 'Try again', 'Create task'], 2, 0)
_copy('payment', 'dev',
      'Improve the wording for payment {ref}. A network interruption occurred after submission. '
      'The payment might already have settled. A status lookup is available. The goal is to '
      'verify the outcome without risking another charge.',
      ['Payment {ref} pending verification', 'Payment {ref} failed', 'Payment {ref} received'],
      ['Pay again', 'Check status', 'Request refund'], 0, 1)
_copy('archive', 'confirm',
      'Write a confirmation message for an archived thread named {topic}. The operation '
      'moved the thread out of the inbox and kept its content. The user wants to undo it.',
      ['Deleted {topic}', 'Restored {topic}', 'Archived {topic}'],
      ['Restore to inbox', 'Open archive', 'Delete permanently'], 2, 0)
_copy('quota', 'confirm',
      'Rewrite the error message for a storage panel. A backup succeeded. It used the last '
      'free space. The next backup has not run. Help the user free space without buying more.',
      ['Backup failed', 'Storage full', 'Backup paused'],
      ['Upgrade plan', 'Retry backup', 'Manage files'], 1, 2)
_copy('split', 'confirm',
      'Write the toast message for a partial import. The importer added {added} valid rows. '
      'It skipped {bad} invalid ones. Staff want to correct only skipped rows. The errors '
      'report contains those rows and their line numbers. Starting over duplicates valid rows.',
      ['Added {added}, skipped {bad}', 'Added {bad}, skipped {added}', 'All rows imported'],
      ['Import again', 'View errors', 'View added rows'], 0, 1)


def _element(key, split, scene, tag, attrs, label):
    question = (scene + ' Return just one lowercase HTML element with its closing tag, '
                'plain text content and quoted attribute values. Use only the required '
                'attributes, in any order. No comments, fences, extra elements or styles.')
    _add(key, 'frontend', split, question, ['tag', 'attributes', 'text'], (tag, attrs, label))


_element('clear', 'dev',
         'Implement the Clear filters button inside a search form. Use a native button with '
         'an explicit type that does not submit or reset the form. Keep id="clear-q" and '
         'data-action="clear". Add aria-controls targeting the results region whose id is '
         'matches. The exact visible text is Clear filters.',
         'button', {'type': 'button', 'id': 'clear-q', 'data-action': 'clear',
                    'aria-controls': 'matches'}, 'Clear filters')
_element('label', 'dev',
         'Fix the form layout by adding a visible label before the email field. The markup '
         'already includes <input id="mail-7" name="contact" aria-describedby="mail-hint">. '
         'Use a native label with an explicit association, class="field-name" and the exact '
         'text Contact email. Return the label only.',
         'label', {'class': 'field-name', 'for': 'mail-7'}, 'Contact email')
_element('download', 'dev',
         'Build a native HTML link to /reports?year=26&format=csv. Keep id="export" and set '
         'the download filename to sales.csv using the download attribute. The visible text '
         'must be Download sales. The template requires &amp; for ampersands in attribute values.',
         'a', {'href': '/reports?year=26&format=csv', 'id': 'export', 'download': 'sales.csv'},
         'Download sales')
_element('disclose', 'confirm',
         'Implement the toolbar button controlling an initially hidden panel with id="extras". '
         'The toolbar sits within a form. Use a native non-submitting, non-resetting button '
         'with an explicit type. Set aria-controls and aria-expanded to reflect the current '
         'state. Keep data-key="more" and the visible text More options.',
         'button', {'type': 'button', 'aria-controls': 'extras', 'aria-expanded': 'false',
                    'data-key': 'more'}, 'More options')
_element('crumb', 'confirm',
         'Update the navigation for the last breadcrumb. Use a native link with href="/shop" '
         'and class="trail". Mark this link as the current page using the page-specific '
         'aria-current token. The exact visible text is Tea & Coffee. Encode the ampersand '
         'using &amp; in the HTML.',
         'a', {'href': '/shop', 'class': 'trail', 'aria-current': 'page'}, 'Tea & Coffee')
_element('choice', 'confirm',
         'Fix the form for a country selector. Supply one option for New Zealand. Our server '
         'expects the ISO two-letter country code NZ, but the visible text must be New Zealand. '
         'Preserve data-zone="south" and the explicit value attribute. Australia is the '
         'current selection. Do not change it.',
         'option', {'value': 'NZ', 'data-zone': 'south'}, 'New Zealand')


# Parse only the tiny requested grammar. No browser, JavaScript, CSS or tool execution.
_ELEMENT = re.compile(r"""<([a-z]+)((?:\s+[\w:-]+\s*=\s*(?:"[^"<>]*"|'[^'<>]*'))*)\s*>([^<>]*)</\1\s*>""")
_ATTR = re.compile(r"""([\w:-]+)\s*=\s*(["'])(.*?)\2""", re.S)


def grade(case, text):
    """Return failed criterion labels, separating wrapping from the underlying answer."""
    answer = text.strip()
    failed = []
    fence = re.fullmatch(r'```\w*\s*\n(.*?)\n```', answer, re.S)
    if fence:
        failed.append('format')
        answer = fence[1].strip()
    expected = _KEYS[case['id']]
    if case['skill'] == 'design-critique':
        if not re.fullmatch(r'NONE|[A-D](?:,[A-D])*', answer) or (
                answer != 'NONE' and answer.split(',') != sorted(set(answer.split(',')))):
            failed.append('format')
        if re.fullmatch(r'[A-D](?:\s*,\s*[A-D])*', answer.upper()):
            findings = set(answer.upper().replace(',', '').replace(' ', ''))
            findings.intersection_update('ABCD')
        elif answer.upper() == 'NONE':
            findings = set()
        else:
            return ['format']
        if findings - expected:
            failed.append('unsupported')
        if expected - findings:
            failed.append('missed')
    elif case['skill'] == 'ux-writing':
        if answer.count('|') != 1:
            return ['format']
        parts = [s.strip() for s in answer.split('|')]
        if answer != ' | '.join(parts) or '\n' in answer:
            failed.append('format')
        failed.extend(label for label, value, wanted in zip(('status', 'action'), parts, expected)
                      if value != wanted)
    else:
        match = _ELEMENT.fullmatch(answer)
        if not match:
            return ['format']
        tag, source, label = match.groups()
        pairs = [(k, unescape(v)) for k, _, v in _ATTR.findall(source)]
        if tag != expected[0]:
            failed.append('tag')
        if (len(pairs) != len(expected[1]) or dict(pairs) != expected[1]
                or case['id'] == 'download' and '&amp;' not in source):
            failed.append('attributes')
        if (unescape(label).strip() != expected[2]
                or case['id'] == 'crumb' and '&amp;' not in label):
            failed.append('text')
    return list(dict.fromkeys(failed))
