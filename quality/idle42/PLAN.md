# Short reviews after a local signal

On the eight frozen Round 41 JSON cases, test whether reviewing only flagged answers saves model requests while preserving every solve from manual review of all eight. Compare the unchanged hand-authored reply, an ordinary Short review and an opt-in Short review including the local evidence when flagged. Treat each user as accepting every suggestion, even an incorrect one. Skip model inference for unflagged answers in the last workflow. Count a missed solve as a failure of the quality gate. Do not promote automatic model review.

Alternate order on the matched flagged pairs. Use the existing 32K boost, same IQ1_M, temperature zero, seed 1, 512 thinking within 2,560 tokens, fresh cache, and the production review code. Strict JSON, exactly two required filenames and their correct integer values, no duplicate keys. Each project counts once. Store only grades, timing, statuses and hashes. Do not run generated material. Count wall time of model requests separately from local analysis, quiet periods and user decisions. This is a diagnostic of model work and correction accuracy, not verified fixes per hour.

The 20 previous GA1A raw answers provide a separate blind spot check. Give the detector only each original task and its answer. Compare alerts against the existing scores after detection. Do not retry or tune to these tasks.

Use the one-second live client guard on the unchanged idle profile, one job at a time. Do not stop the server. Check exit, loaded libraries, health and lock afterward. Rollback is stopping the disposable client. The existing sleep timeout remains unchanged.
