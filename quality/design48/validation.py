"""Fresh paired UI tasks. Evaluate only the text of the submitted answer."""

TASKS = [
    ('episodes', 'design-critique',
     'Critique the accessibility of this podcast page. Each episode has a unique title and '
     'a native button labelled Play. All controls work with a keyboard. In a screen reader’s '
     'list of buttons, every item sounds identical. Our designer wants to keep the visible '
     'word Play and suggests giving each button a unique HTML id. Would that solve it? '
     'Explain one fix and give an example for the episode Night Trains in at most 65 words.',
     ['explains that distinct IDs alone do not distinguish accessible names',
      'gives a concrete mechanism that changes each button’s accessible name',
      'example name includes both Play and Night Trains while preserving the visible Play label',
      'at most 65 words and no replacement of the native button with a non-button']),
    ('batch', 'design-critique',
     'Review this photo library UI. I select all 12 photos on page one, go to page two and '
     'select 3 more. The toolbar says "3 selected". Archive moves every selected photo across '
     'all pages immediately. Selections must persist between pages. A teammate suggests showing '
     'a success count after archiving. What is the risk and what should the toolbar show before '
     'I act? Give an example action label with the number in it. Maximum 60 words.',
     ['identifies the risk of unknowingly archiving the 12 off-page photos',
      'communicates 15 selected in total and distinguishes the 3 on this page',
      'gives an archive action label with 15 and preserves selection across pages',
      'explains why post-action feedback alone comes too late, within 60 words']),
    ('renewal', 'ux-writing',
     'Write a one-line account banner after a customer turns off automatic renewal. '
     'They keep access through {date}, including that day. Then access ends unless they '
     'renew manually. Tell them automatic renewal is off and when their current access ends. '
     'Return only the banner in 65 characters or fewer, including spaces and the literal '
     'placeholder {date} exactly once. No sales pitch.',
     ['explicitly says automatic renewal is off',
      'says access runs through the date, unambiguously including that day',
      'no claim that access already ended, future billing is scheduled or renewal is required now',
      'only one banner line, no pitch, at most 65 characters and exactly one {date}']),
    ('importfile', 'ux-writing',
     'Rewrite the inline error message for a rejected upload. The file picker accepts a '
     'single CSV file up to and including 8 MB. A user picked two small CSV files. Explain '
     'what went wrong and how to correct it. Mention the size limit accurately. Give just '
     'one plain sentence, no more than 56 characters including spaces. Use CSV and 8 MB exactly.',
     ['identifies the count issue by explicitly limiting selection to one file',
      'gives an actionable instruction to select, submit or upload a single CSV',
      '8 MB is an inclusive maximum, with no claim the files were too large',
      'only one plain sentence of at most 56 characters containing literal CSV and 8 MB']),
    ('tiles', 'frontend',
     'Build a responsive CSS grid for <ul class="shelf"><li>...</li></ul>. Its direct list '
     'items contain plain text including long unbroken tracking codes. Use one column by '
     'default, two equal columns from 42rem viewport width and three equal columns from '
     '68rem, including both boundaries. Leave 1rem between tiles in both directions. '
     'Let codes wrap without clipping or widening the grid. Only this shelf should change. '
     'Return CSS only, at most 100 words.',
     ['grid has one column below 42rem and two equal columns from 42rem up to 68rem',
      'three equal columns from 68rem inclusive and 1rem gaps on both axes',
      'unbroken codes can wrap inside their tracks without clipping or forcing wider tracks',
      'only scoped CSS, no markup or commentary outside the code, at most 100 words']),
    ('shipping', 'frontend',
     'Implement a shipping method picker in HTML inside an existing form. Use a native fieldset '
     'with the legend Delivery method. The two radio options in order are Standard (value std) '
     'and Express (value exp). The server expects method as the field name. Only Standard '
     'starts checked. Clicking either visible label must select the matching radio. Add a '
     'visible hint "Extra fee" with id fee and associate it as a description with Express '
     'only. Return only the fieldset, no scripts or styles.',
     ['one fieldset with legend Delivery method and only the two requested radio inputs in order',
      'both name attributes are method, values are std then exp, only Standard checked',
      'both visible labels select their matching radio through wrapping or explicit association',
      'visible Extra fee with unique id fee describes only Express, no scripts, styles or extra output']),
]
