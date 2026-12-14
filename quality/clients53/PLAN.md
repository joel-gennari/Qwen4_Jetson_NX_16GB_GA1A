# Client compatibility · frozen procedure

15 December 2026. Can an isolated Claude Code client issue an approved synthetic read through a loopback Messages endpoint, use the result, and resume a separate follow-up?

1. Run the installed CLI against a local streaming stub first. Allow only the synthetic project read. Test a policy denial, interrupted call and resumed conversation. Keep prompts, replies, local paths and headers out of public logs. No command execution, writes to the fixture, remote API fallback or external account.
2. Check Messages and token-count handling on the target separately. Test the existing editor bridge independently. Require the same read and resumed answer on the local model before claiming compatibility. Count failed transport and malformed calls separately. Keep client state disposable.
3. Use the same fresh tasks with Cline, same model settings, same context ceiling and a single preapproved file. Compare effective completion, tool errors, persisted follow-up, token accounting and elapsed time. Separate any adapted workflows from native baselines. Record limitations and use Cline as the fallback. No production service changes.
