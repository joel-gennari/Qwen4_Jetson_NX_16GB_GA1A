# Round 135 · Two related edits per Python project

Can ISTA repair both stages of a pipeline while keeping its caller intact? The [previous trial](../ista134/README.md) tested one defective function at a time. These six new synthetic projects each supply two defective files and a read-only third file. Every request contains both contracts and one checked caller example.

| Project | First function | Second function |
| --- | --- | --- |
| Seat queue | Replay reservations and releases | Find the first free block |
| Sensor noise | Discard isolated readings | Rank strict peaks by their smaller drop |
| Bundle sales | Reconcile returns by price | Discount complete groups of items |
| Clock batch | Combine intervals across midnight | Find the longest continuous idle stretch |
| Wire fields | Decode escaped separators | Resolve frequency ties by first appearance |
| Robot path | Expand turn counts into unit steps | Detect a repeat on a circular track |

## Frozen scoring

The [manifest](freeze.json) binds the ordered requests and all check inputs and expected values before inference. Export only `quality.ista135.tasks()` to the trial. Each entry contains a name, prompt and three file contents. Start each arm from fresh copies. Preserve both contracts, the example and the original caller. Keep grading data and control solutions on the workstation. Keep all proposals private.

Count a project once. Require both reviewed edits, unchanged caller and all tests passing. Track missing edits, cutoffs, unsupported operations and failed checks separately. Each arm has 4,949 checks for the first function, 5,355 for the second and 5,503 through the caller, including six public examples. First-function inputs and pipeline inputs are disjoint. The second function also receives independent direct inputs. Multiple inputs can produce the same intermediate result.

After review only, pass the three resulting source strings as a filename dictionary to `quality.ista135.grade(name, files)`. The [restricted Mac grader](../README.md) tests each complete function separately and both nested under the original caller expression, following [Round 19](../round19/README.md#multi-file-repairs). The grader checks values, outer types and input mutation. It never imports a candidate module. This checks integration logic with a fixed caller. Package resolution and autonomous file discovery remain untested.

Run `python3 -B -m unittest discover -s quality/ista135`. The [independent controls](test_projects.py) pair the original defects with separately authored solutions. All six complete pairs passed the restricted grader. All six original pairs and all twelve single repairs failed caller checks. These controls establish that both edits matter for every project.

## Independent confirmation

Before reviewing any coordinated proposal, freeze [four further projects](held.py) with a [separate manifest](held.json). Each still requires two independent changes. The stock log clamps a running balance and counts shortage episodes. Relative routes normalize traversals and find distance through a common parent. Race times reduce attempts before assigning dense ranks. Timecards pair timestamps before finding a contiguous shift under a cap. All 16 [controls](test_held.py) behaved as intended. No single fix passed the caller. Only the four full corrections passed everything.

Run just the eligible joint method with the most solved projects, then least total request time, breaking an exact tie by the listed order. Use the same sampler and budget. Require four of four complete repairs on first attempts for a positive confirmation. If no variant qualifies, keep these four unrun. The absolute check remains fixed. Before any confirmation calls, add a [matched IQ1_M reference](../../jetson/ista135/README.md#matched-confirmation-protocol) on the same prompts to distinguish a possible model advantage from the effect of a shared harness. No selection based on the new answers, no retry and no rollout.
