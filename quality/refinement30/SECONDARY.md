# Which passing answers survived further checks?

All 18 successful submissions passed the [predeclared secondary screen](VALIDATION.md). These are submissions across four conditions, including identical answers. They represent six distinct problems. The [results](../../results/2026-12-13/lab-30/validation.json) cover 7,763 additional inputs per submission, or 139,734 checks. Restricted grading took 1.47 seconds in total, excluding fixture construction and inspection.

## A new failure outside both screens

Review of the four successful **alerts** submissions suggested a problem with rounding. All four compared an integer with a floating-point average. With one previous reading of 9,007,199,254,740,995, the mean rounds up by one. A reading one higher should trigger an alert, but instead appears equal to the mean.

A [separate diagnostic](precision.py) on those reviewed answers [confirmed the failure](../../results/2026-12-13/lab-30/precision.json) in all four. Each passed controls for a tie and a two-unit rise. For integer data the exact comparison is to multiply the current reading by the positive window size and compare with the preceding sum.

This test was chosen after inspecting the answers. The [original comparison](README.md) stands. Including this known failure leaves **4, 4, 3 and 3** surviving repairs for the original, rewritten, checklist and offline-edited requests respectively. The decision stays the same. Future integer tasks should check magnitudes around the limit of exact floating-point representation when the contract permits them.

## Repeat on the reviewed synthetic replies

After the [private grading steps](README.md#repeat-privately), use the same private work and results directories. Keep the answers outside Git. These drivers verify that the submitted answers match the recorded requests and use the restricted Mac worker.

```sh
python3 -B -m quality.refinement30.validation "$work" "$results/run.json" "$results/validation.json"
python3 -B -m quality.refinement30.precision "$work" "$results/precision.json"
```
