# Scoped fix comparison · 2026-12-12

**Hypothesis.** Requiring an explicitly supplied module or symbol to appear in the question should keep fixes for unrelated code out of the prompt. This is useful for repeated names such as `retry` and when the fix describes a symptom without naming the module. Users asking about symptoms alone should leave their fixes unscoped.

**Comparison.** Save the same approved text in two temporary projects, once with today's keyword matching and once with optional scopes. Use the same 3,600-byte allowance and test the questions below before any real use. No model calls or private data. Count each note returned for each question as one recall. A returned note outside that row's expected set counts as an irrelevant recall.

| Label | Note | Optional scope |
| --- | --- | --- |
| A | Cancel the timer before retry. | `Billing.retry` |
| B | Reopen the socket before retry. | `Mail.retry` |
| C | Check the generation after a timeout. | `jobs/queue.py` |
| D | Use integer cents. | Unscoped decision |
| E | Close the file on overflow. | Unscoped fix |

| Question | Expected |
| --- | --- |
| Why does Billing.retry() repeat? | A, D |
| Check Mail.retry on timeout. | B, D |
| Why is jobs/queue.py stuck? | C, D |
| Compare Billing.retry with Mail.retry. | A, B, D |
| Investigate Logging.retry on timeout. | D |
| Is Billing.retryLater related to overflow? | D, E |
| Show the timer in PreBilling.retry. | D |
| Why does jobs/queue.pyx timeout? | D |

**Decision rule and rollback.** Keep the option only if it reduces irrelevant recalls while preserving every expected note found by the baseline. Also test renames, replacement of obsolete notes, deletion, byte limits and separation of checkouts. If it fails, keep keyword recall and discard the option. The temporary projects are deleted after the test. This checks matching mechanics on designed examples, with no claim about end-to-end answer quality.

## Outcome

| Variant | Expected notes returned | Irrelevant notes returned |
| --- | ---: | ---: |
| Keyword matching | 13 of 14 | 11 |
| Three fixes with explicit scopes | 14 of 14 | 0 |

The path mention recalled C even though its note text shared no keyword with the question. All eight decision recalls survived. Keep scope optional. These questions deliberately test overlapping terms and exact names. They do not establish how often a developer will mention the right name. A scoped fix will be missed if the question gives only symptoms. No private projects or model requests were used.

Run `python3 -B -m unittest discover -s memory -p test_project_memory.py -v` for the [comparison and lifecycle tests](test_project_memory.py).
