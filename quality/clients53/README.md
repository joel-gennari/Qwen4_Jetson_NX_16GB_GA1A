# Round 53 · Isolated Claude Code compatibility

[Trial plan](PLAN.md) · [User-facing launcher](../../chat/CLAUDE_CODE.md) · [Matched comparison](../client54/PLAN.md)

Run from the repository root. The following commands use disposable data and a local synthetic peer. They do not use a Jetson, a Claude login or cloud inference.

```sh
python3 -B -m unittest discover -s quality/clients53
python3 -B -m unittest discover -s chat -p 'test_claude_session.py'
```

On 15 December 2026, the installed npm Claude Code 2.0.64 client passed a streamed Read call, marker response and separately resumed answer. An explicit deny rule returned a tool error with no marker. The timeout test stopped a blocked client. The project file stayed unchanged. A hand-written Node check read the synthetic fixture, failed to read a synthetic sibling outside the sandbox, failed to write the fixture, reached the configured loopback listener and failed to reach another test port. Platform-specific tests skip when the required CLI and sandbox utility are unavailable.

Two early trial settings mattered. A two-turn CLI cap stopped before the final response. A cap of three let the client finish the read and return text. Omitting the explicit allow rule did not deny an in-project read, so the negative control uses an explicit file denial. The [mock](mock.py) rejects unsolicited tool-free startup requests even when the CLI requests another model. The production broker additionally requires the exact approved file path and complete read before a reply.

The production fixture exercises bearer checks, unsupported routes, the 32K context boundary, interrupted streams, mismatched paths, actual CLI persistence and stale-file detection. The local peer does not establish Qwen4 quality or native endpoint compatibility. Compare the guarded device runs separately. Keep private session artifacts and raw test outputs outside Git.

## Jetson checks

[Device evidence](../../results/2026-12-15/lab-53/summary.json) · [Paired tasks](../client54/README.md)

The pinned boost runtime accepted a streamed native Read through `/v1/messages`. Its Messages count endpoint returned 174 and 33,165 input tokens on normal and oversized requests. Counting alone allows an oversized prompt. The launcher separately checks room for the reply and rejects overflow. The installed Claude Code client read the synthetic marker and answered a second question after restart. The restricted launcher also passed both turns through the guarded test transport.

The GA1A editor returned HTTP 404 for Messages. Keep Claude Code on the separate local broker. The model’s Chat Completions counter used `/input_tokens`, while `/count_tokens` returned 404 for Chat Completions. Cline’s first read included progress metadata that the development fixture rejected. Allowing one plain checklist in the permitted XML operation fixed the fixture. The repeat passed both answers. Neither launcher test establishes general edit, command or multi-file compatibility.
