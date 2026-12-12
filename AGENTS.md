# Working on Qwen4

Start with README.md, SETUP.md, PRIVACY.md, RESULTS.md, ROADMAP.md and the latest JOURNAL.md entries. This is an independent project. Preserve measured evidence and previous snapshots. Record new experiments in fresh directories, including rejected variants, paired timings and correctness. Keep private checkout names and raw results from real source outside Git.

Use the configured SSH alias for the Jetson. Preserve network, boot and power settings. Check for other workloads, preserve the working profile, use the thermal monitor for isolated benchmarks, launch detached jobs with redirected input and confirm their exit files. Never launch simultaneous model tests on the shared device.

Work locally on main. Review staged content and run tools/audit.py before committing. Do not publish or add a remote unless asked. Do not submit private source to remote services for testing.
