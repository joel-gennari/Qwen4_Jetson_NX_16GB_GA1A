# Cline with a headless Jetson

Use the [OpenAI Compatible provider](https://github.com/cline/cline/blob/main/docs/provider-config/openai-compatible.mdx) in Cline. The Jetson does inference. Cline runs on the computer with your editor, reads files and proposes changes there. You can leave the repository on that computer. You do not need a copy on the Jetson or the gateway’s `--project` option.

## Connect from VS Code

For one workstation, start the [SSH tunnel](../SETUP.md#one-computer-over-ssh). For multiple devices on a trusted network, start the [HTTPS gateway](LAN.md#start-on-the-jetson) and [verify its public CA certificate](LAN.md#open-the-browser-link) first. The private browser link is for Project Chat only.

| Cline setting | SSH on this computer | LAN gateway |
| --- | --- | --- |
| API Provider | OpenAI Compatible | OpenAI Compatible |
| Base URL | `http://127.0.0.1:8094/v1` | `https://<gateway-ip>:8443/v1` |
| API Key | Any placeholder if required, e.g. `local` | Printed API key, replaced each launch |
| Model ID | `qwen4` | `qwen4` |
| Context window | 32,768 on boost | 32,768 on boost |
| Max output tokens | Start at 2,048 | Start at 2,048 |

Use a private provider profile. If Plan and Act have separate model settings, configure **both** before opening private code. Check any fallback provider, telemetry, MCP integrations and automatic approvals. Keep image and computer use disabled for this text setup. Use Chat Completions with streaming. The client adds `/chat/completions` itself.

The context limit covers system instructions, tools, history, source and output together. The CLI in our test assumed 128K. Set the actual window wherever the client allows it, or keep sessions short and check usage. Only use 49,152 if the board is running **wide**. The one slot serves one generation at a time.

## Check it safely

1. Open an empty disposable folder and put `ORCHARD-17` in `fixture.txt`. Leave auto-approval off.
2. Ask “Read only fixture.txt and return its contents. Do not run commands or change files.” Approve just that read if prompted. Check both the tool result and the final text.
3. Next, try a one-line edit on a disposable branch. Review the proposed diff and the test command. Stop after a repeated identical failure with no new evidence. A per-response token limit cannot bound a whole agent session. Use a client deadline or a supervised session.

For a certificate error, make sure the process running the extension trusts the verified public CA. A browser and a Node process can have different trust stores. Restart the client after setting trust, or use the tunnel. Leave TLS verification enabled. For a 401, replace the key after a gateway restart. For a 404, check the single `/v1` suffix and selected protocol. Use the [standalone API check](LAN.md#coding-clients) to isolate the connection.

## What has been tested

[check_cline.py](check_cline.py) uses **Cline CLI 2.14.0**, Caddy, Python and a temporary home on macOS. From this source root run `python3 -B chat/check_cline.py` with both executables on PATH. It creates a temporary certificate, key and synthetic folder. It launches a real CLI client against the loopback gateway and scripts two streamed replies in place of the model. Cline reads one file using its XML tool protocol and returns the marker on the second request. The test checks the API route, model ID, streaming flag, stripped authorization header, returned marker and final completion.

This checks client and proxy behavior. Qwen’s ability to select tools, native JSON tool calls, the VS Code extension, longer sessions and live board throughput remain unverified. The browser's notes, context search and thinking menu do not apply to API clients. For a chat-first editor workflow, try [Continue](LAN.md#editor-and-terminal-examples).
