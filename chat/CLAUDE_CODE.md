# Claude Code with a local Qwen4

This opt-in macOS launcher lets you ask about **one text file**. It runs the installed Claude Code CLI as a client. The local Qwen4 model receives the prompt and approved contents through the existing SSH tunnel. The restricted client can read that copy once. It cannot edit your checkout or run a suggested command. Use [Cline](CLINE.md) for the existing GA1A editing workflow.

## Try it

Use the source checkout on the Mac, the [SSH tunnel](../SETUP.md#one-computer-over-ssh), an idle 32K boost server on loopback port 8094, Python 3.10+, Node and the npm installation of Claude Code. The tests used Claude Code 2.0.64 and the macOS sandbox utility. A native binary installation is unsupported. Existing Claude account credentials, profiles and conversation history are unnecessary.

From the GA1A checkout, prepare a disposable example or supply the path to a project and one relative filename that you are allowed to share with your Jetson.

```sh
example=$(mktemp -d)
printf 'default_colour=blue\nitem_limit=24\n' > "$example/options.txt"
python3 -B chat/claude_session.py "$example" options.txt --save options-demo
```

Check the selected path, approve the read, and type a question such as “What is the default colour?” at the prompt. The launcher passes only a snapshot of the selected file to the isolated client under the alias `fixture.txt`. Choose a regular, nonsymlink UTF-8 text file no larger than 16 KiB. The CLI may also send its own local client instructions, workspace path and session context to the Jetson. Exclude secrets and sensitive data.

For a follow-up, run the next command from the same terminal. Confirm the same selection and ask “How many items are allowed?” The second turn uses the earlier approved file contents. A changed project, file path or file content requires a new session.

```sh
python3 -B chat/claude_session.py "$example" options.txt --resume options-demo
```

Omit both flags for a disposable one-turn session. Use a fresh name when saving. A saved session persists **unencrypted**, including source, prompts and replies, under `~/.local/share/qwen4/claude-code/NAME`. Keep this private and outside Git. Delete that specific directory when no longer needed. An interrupted turn can leave incomplete state, which the launcher refuses to resume. Start a fresh session in that case. Control-C stops the client. A cancelled backend request may take time to release the Jetson slot.

## Scope

- The [launcher](claude_session.py) asks for terminal approval before copying a file. It uses a separate home, fixed tool permissions, isolated client settings and no MCP servers. [The macOS profile](claude_client.py) allows the CLI to reach only its ephemeral loopback port. A fresh bearer key authenticates each launch. These controls apply only to the launcher.
- The [broker](claude_protocol.py) rejects startup warm-ups and other models. It calls the Jetson's native `/v1/messages/count_tokens` and `/v1/messages` endpoints. Each request reserves 3,072 output tokens within 32,768 total. It checks the full response before emitting Messages events to the client. Expect the answer after generation finishes.
- The native route supports an initial file read and text answers, with greedy decoding and thinking off. It bypasses the Chat Completions editor workflow, Check task, specialist prompts, calculator and Idle review. Generated code is untrusted. Review it separately.
- Verify [local fixtures](../quality/clients53/README.md) before trying a different client version. A missing tunnel, invalid tool call or unsupported stream stops the turn. There is no automatic provider fallback. Remove the launcher from your workflow to return to your normal client. No persistent server changes are required.

[Round 53](../quality/clients53/README.md) verified the local marker read and follow-up. [Round 54](../quality/client54/README.md) compared the two clients. See the [Claude Code gateway guide](https://code.claude.com/docs/en/llm-gateway) for the upstream protocol. This launcher deliberately supports only the narrow workflow above.
