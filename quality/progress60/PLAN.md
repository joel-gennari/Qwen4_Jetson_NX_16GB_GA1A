# Round 60 · Recovery test plan

**15 December 2026 · Before the local trial**

**Hypothesis.** A private, checkout-specific progress record can recover the last completed save even when a later write stops partway through. Existing named Cline sessions remain available for conversation history.

**Control.** Save a reviewed task against a disposable Git checkout. Start a separate process to recover it. Compare with the same restart after terminating a writer before it publishes the next update. Use a fresh local home for all operations. No real project data, model answers or device access.

**Pass criteria**

- Both restarts must return the same committed goal, confirmed rule, completed work, blockers and next action. No part of the interrupted update may become active.
- Check fresh handoff inputs against the recovered record. A change in the working tree or revision must invalidate reuse. A second checkout at the same revision must not see the first task.
- No automatic tool execution, edits, saved source bodies or restored approvals. Verify storage permissions and exercise the documented cleanup procedure. Check retention limits separately.

**Rollback.** If a stale or partial record can be reused, keep the existing manual handoff and named Cline saves. Fix and repeat the failed cases before enabling the optional command. This checks process interruption only. It cannot establish durability after a power failure.
