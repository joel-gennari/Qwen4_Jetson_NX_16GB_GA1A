# Automatic Qwen4 routing

The server checks the most recent user message in each chat. It ignores fenced code and inline backticks while classifying. The first clear action wins. A request to add something to existing work counts as an edit. General questions, explanations and ambiguous requests use the new-code path. If no prior text matches, an edit falls back to normal drafting automatically. The full prompt always reaches Qwen4 unchanged.

The build reads the two lists below. Use one lowercase English action per bullet. Rebuild the isolated server library after changes. This file is never added to the model context.

## Edit actions

- update
- improve
- refactor
- edit
- modify
- fix
- patch
- change
- rewrite
- revise
- optimize
- optimise
- replace
- repair
- rename
- remove
- extend
- simplify
- convert
- debug
- adjust
- amend
- correct
- tweak
- rework
- enhance
- migrate
- adapt
- clean up
- speed up
- make it faster
- make this faster
- make it more
- make this more
- tidy up
- add

## New work and questions

- create
- generate
- design
- write
- implement
- build
- develop
- explain
- describe
- review
- analyse
- analyze
- summarize
- summarise
- compare
- what
- why
