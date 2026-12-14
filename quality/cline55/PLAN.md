# Cline history selection · local test plan

15 December 2026. Hypothesis: A local selector can separate an explicit detour from a coding task while Cline keeps all prior file reads and messages in its task. Inspect the request envelopes in a disposable one-read probe first.

Use the installed Cline CLI 2.14.0 and a temporary sandbox with access to one loopback listener, synthetic fixtures and its own state. No Jetson, private repository, cloud provider or generated commands. Script the provider responses. Keep unmodified requests in memory only. Compare each complete message list with a selection on a copy of the same list. Measure message counts and UTF-8 content bytes, not token use, latency or model correctness.

1. Start one task by reading two fixture files. Complete the answer. Restart the CLI with that task ID for a standalone side question, a follow-up on that answer, the main return and a side return.
2. The full requests must still include both tool results and every prior answer. The selection must retain instructions, the latest input and the correct content for each return. No split tool calls, replaced source, missing user decisions or mid-exchange action. Require removal of the unrelated exchange on both returns to call switching successful.
3. Compare mismatched project and task IDs and a pending decision. Change a synthetic source between turns and measure staleness via content hash. All must keep the supplied full request. A fallback with stale content is not permission to reuse that content.
4. Report any incompatibility. Delete all temporary state at exit. Never modify Cline's own messages or production configuration.
