# Round 124 · Final three gate/up pairs

Hypothesis — The [IQ1_S specialisation](../../dot-experiment/ista122/README.md) should reduce three native gate/up calls per verification pass. Reuse the full five-position IQ2_S guard with only the type changed. Check the identical mode 7 launch dimensions and both weight types. Require distinct gate markers, all prior dense and down markers, answer parity, exact edits and both rate gains under the [same paired conditions](../ista123/README.md). Take the last qualified model as control and change only IQ1_S gate/up. No changes to production. Follow the same idle check, one-second guard and full recovery.

## 18 December 2026 · Keep all 40 five-position gate/up paths

[Matched benchmark](../../results/2026-12-18/lab-124/ista124/pairs/summary.json) · [Build hashes](../../results/2026-12-18/lab-124/ista124/pairs/qualification.txt)

Pair rates were 45.10 → 45.49, 44.46 → 44.89 and 44.49 → 44.97 generation tokens/s. Pooled generation rose 44.71 → **45.14** (+0.96%), request rate 42.60 → 43.00 (+0.94%). Six requests took 133.46 → 132.22 seconds with median first text 0.996 → 0.995 s. Generation cost 83.40 ms per pass. Same 5,685 tokens and answer hashes, cold coding route, 4,169 of 6,040 accepted drafts and no cutoffs. Three exact edits passed in 15.34 vs 15.48 s. Startup 24–27 seconds, minimum available 1,478 MiB and peak 48.812 °C. Original owner, library maps, idle port, gateway, lock and SSH passed after restoration.

Use the [paired procedure](../ista116/README.md) with `jetson.ista124` and a fresh name. Preserve this control for the remaining speed work. All 40 expert down and all 40 gate/up pairs now have custom paths for five positions. Unsupported shapes still use the original fallbacks. This remains a 2K research build.
