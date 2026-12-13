# Development comparison after the primary results

F beat C by one task before feedback. Test if the same five-example screen and one correction close the gap between F and C2. Use every F answer, the first two failures at most, the exact same correction prompt and 1,024 thinking tokens. Keep only the scheduled outcome regardless of hidden scores. A tie or better would warrant trying the simpler workflow on new tasks. Reuse guarded boost and restore idle state. No default changes.

The gradient and locker callers use truthiness. The frozen grader requires integer zero for no result. Both callers also accept None. Keep the primary scores intact and measure sensitivity by allowing either 0 or None only where the reference returns 0 on these tasks. Keep type and mutation checks on every other case. Also report a comparison dropping both tasks for all workflows.
