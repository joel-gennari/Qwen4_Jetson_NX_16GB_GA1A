# Round 141 · Resident ISTA 32K

**A fresh workstation reached its prompt in a median 0.61 seconds with ISTA loaded.** The [previous launch](../lab-140/README.md) took 33.6 seconds and included a model change. This tests the cost of opening a terminal. It does not measure token generation or time to a first answer.

## Startup check

We expected to remove the per-session model switch by keeping one verified 32K process and its gateway alive. The acceptance check required three launches under three seconds, a stable model PID, authenticated inference, live preview and an intact boost72 fallback. Keep the original owner enabled until the new one passes.

| Workstation launch | Seconds to interactive prompt |
| --- | ---: |
| Previous on-demand load, one observation | 33.6 |
| Resident 1 | 0.601 |
| Resident 2 | 0.624 |
| Resident 3 | 0.674 |
| Installed launcher 1 | 1.647 |
| Installed launcher 2 | 0.532 |
| Installed launcher 3 | 0.542 |

On the reference Mac, start the packaged `ga1a chat` in a fresh 110 × 34 pseudo-terminal with live typing enabled. Time from process launch to the first `You >` prompt, including SSH. Confirm ISTA 32K Quick, exit, and repeat. The first three used a disposable launcher. Repeat with the installed launcher after testing model changes and enabling automatic startup. Each group of three closed normally and kept one server PID throughout that group. An earlier probe reached the prompt but its test driver timed out waiting for exit. The subsequent driver drained terminal output and waited for the input loop before sending `/exit`. The table compares an earlier cold observation with consecutive warm launches, without alternating trials.

The [owner](../../../ga1a_os/ISTA_RESIDENT.md) uses the verified Round 129 CUDA, Round 130 engine, Round 134 router, batch 512 and one 32,768-token slot. The one-second guard recorded at least 1,669 MiB available and at most 44.343 °C in the first 155 samples. This is a short check, not a long-duration memory test.

## Live checks

- The protected API returned 401 without a key and 409 with the slot held. Both API paths returned the expected model ID, 32K counts and correct arithmetic. The piped workstation command delivered a separate correct streaming answer.
- Two workstations joined the same process. A model switch was refused while another was attached. The remaining session still reported the correct context.
- Live preview matched submission on four identifier slices. Cancellation, takeover while writing and chat recall across Moon Duel worked. The game showed successful move times from 561 to 713 ms with no lost or invalid move warning. An immediate Ctrl-T after a scripted paste did not confirm the label. Repeating with 120 ms between paste and Ctrl-T confirmed Standard, the correct answer and Quick on the next turn.
- A first attempt to return from Qwen4 hit an unloaded systemd unit during the restart-counter reset. The failed handoff restored Qwen4. We made the reset optional and kept startup and identity checks mandatory. On repeat, switching to Qwen4 took 61.35 seconds and restoring ISTA took 33.69 seconds. The 8K switch took 29.25 seconds and its return took 29.36 seconds. Both the 32K Qwen4 and 8K ISTA overrides returned a correct isolated arithmetic answer.

The resident service is active and enabled. The existing user manager has lingering enabled and only the ISTA unit appears in its default target. The installed launcher passed the authenticated API and piped answer checks again. Reboot behaviour and prolonged mixed use still need separate checks. Browser access remains on the original Qwen4 gateway.
