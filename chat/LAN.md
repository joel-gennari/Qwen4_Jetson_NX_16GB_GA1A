# Browser and coding API on your LAN

One optional HTTPS listener gives you a private browser link and a separate API key. The Jetson runs inference. Your editor can keep the checkout, edit files and run tests on your workstation. Plain browser chat needs no checkout at all.

## Start on the Jetson

Use an installed, trusted [runtime](../SETUP.md) with the original loopback settings and no server tools. Place this source checkout in a **separate directory** from the installed `~/qwen4` runtime. Run as your own user. You need Python 3.10+ with SQLite and [Caddy](https://caddyserver.com/docs/install) on PATH. Use the standalone Caddy binary. No system service, public DNS or internet-facing port is required. The local check used Caddy 2.11.9.

From the source checkout on the board, start the existing model and find the private IPv4 address of the interface connected to your LAN.

```sh
~/qwen4/qwen4 start
ip -4 -brief address
```

Set `LAN_IP` to that address in the same terminal. For a check limited to the same machine use `127.0.0.1`. Start the gateway in Bash and leave it open.

```sh
read -r -p "Private IPv4 address: " LAN_IP
python3 -B chat/lan.py "$LAN_IP"
```

The launcher prints the path to a public CA certificate, a private browser link, the API base URL and an API key. It also prints a separate [Cline review link](CLINE.md#idle-review) unless you pass `--no-idle-review`. A fresh launch changes all credentials. Control-C stops the gateway. The Jetson keeps its existing profile and serving state. Never forward these ports from a router. Limit inbound traffic to your trusted LAN. The launcher binds HTTPS to the selected address on port 8443. The raw model stays at `127.0.0.1:8094`.

**To keep the extra work off the Jetson**, run the same launcher on a trusted Linux or Mac host with the [SSH tunnel](../SETUP.md#one-computer-over-ssh) open. Use that host's LAN address. The gateway always contacts the model through its own loopback port 8094.

### Foreground priority

[Idle review](../quality/IDLE_REVIEW.md) uses the Jetson while you read. Browser chat, Cline and authenticated raw inference requests through this gateway interrupt the current review before asking the model for new work. Direct clients on port 8094 and independent gateways cannot signal this helper. Route clients through the same gateway for cancellation. Raw clients receive their normal streams and never start automatic review.

## Open the browser link

1. On first use, copy **only** the printed `root.crt` from the host using a trusted channel such as SSH. Verify it against the host copy. Configure the browser or client to trust that certificate. Prefer per-client trust when available. A trusted CA can issue certificates for other sites. Protect its private keys under `~/.local/share/qwen4/https/`. Never copy that directory or bypass TLS warnings. See [Caddy local HTTPS](https://caddyserver.com/docs/automatic-https#local-https) and [Apple certificate trust](https://support.apple.com/en-us/102390).
2. Open the **full browser link**, including the part after `#`, on your phone, tablet or computer. There is no account or password prompt. The app removes the fragment from the address bar and keeps the key in tab session storage. Treat the link like a password. The IP alone shows only the interface.
3. Ask a question. Every device using this link shares one conversation. Reload to see another device's latest turn. **New chat** clears the helper's conversation. It cannot erase content already displayed elsewhere. Stop the gateway to revoke access.

### Optional project search and memory

When the gateway runs directly on the Jetson, anyone with the browser link can also check the board's power mode, GPU limits, temperature and fan-controller status via **Power status**, with or without a project. The check runs locally and cannot change settings. Gateways on other hosts do not initiate SSH for this feature.

Start with an explicit, trusted Git root on the gateway host. This requires Git and Python linked to SQLite 3.43+ with FTS5. The launcher checks the required index feature before listening.

```sh
python3 -B chat/lan.py "$LAN_IP" --project "/path/to/checkout"
```

Anyone with the browser link can search that checkout, read excerpts, and read, save or forget notes. **Preview** sends your question to the host and returns the selected context to the browser without calling the model. **Send** calls the model. The index and explicitly saved notes stay under `~/.local/share/qwen4/{index,memory}` on the host. They are unencrypted. There is no automatic migration from a Mac. Plain mode disables these operations on the server.

## Coding clients

Set the model to `qwen4`. Use the printed API key in the client's private credential store. Keep the browser link out of client settings. Both APIs bypass the browser transcript, index and notes. The [GA1A editor route](CLINE.md#how-decisions-work) supplies thinking, a requirements check and automatic private drafting. The raw API leaves reasoning and the interaction loop to the client. Your client is responsible for context, tool execution, approval prompts and any external services it uses.

| Client protocol | Base URL | Routes |
| --- | --- | --- |
| GA1A text Chat Completions · Cline XML | `https://<host>:8443/ga1a/v1` | GET `/ga1a/v1/models` and [`/ga1a/v1/usage`](CLINE.md#see-what-stopped-a-request), POST `/ga1a/v1/chat/completions` and `/ga1a/v1/chat/completions/input_tokens` |
| Raw OpenAI Chat Completions | `https://<host>:8443/v1` | GET `/v1/models`, POST `/v1/chat/completions` and `/v1/chat/completions/input_tokens` |
| OpenAI Responses | Same as above | POST `/v1/responses` and `/v1/responses/input_tokens` |
| Anthropic Messages | `https://<host>:8443` | POST `/v1/messages` and `/v1/messages/count_tokens` |

Use `Authorization: Bearer <key>` or `X-Api-Key: <key>`. The gateway verifies the API key. No client credentials reach the model. It preserves streaming and forwards only these model routes. Check with a synthetic question before opening a real project. The following Python example works on Windows, Linux and macOS with the public certificate copied to the current directory.

```python
import getpass, json, ssl
from http.client import HTTPSConnection

host = input("Gateway IPv4 address > ").strip()
key = getpass.getpass("API key > ")
body = {"model": "qwen4", "max_tokens": 128, "messages": [
    {"role": "user", "content": "Write a Python test for an empty input list."}
]}
tls = ssl.create_default_context(cafile="root.crt")
conn = HTTPSConnection(host, 8443, context=tls, timeout=480)
conn.request("POST", "/v1/chat/completions", json.dumps(body),
             {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
response = conn.getresponse()
if response.status != 200:
    raise RuntimeError(response.status)
print(json.load(response)["choices"][0]["message"]["content"])
conn.close()
```

### Editor and terminal examples

These are starting points for a separate local client configuration. Verify that your client trusts the CA and supports a custom endpoint. Keep real credentials out of source files and workspace settings.

- **[Cline](CLINE.md)**. Choose OpenAI Compatible, the printed GA1A base URL including `/ga1a/v1`, model `qwen4` and the API key. Set 32,768 context on boost. Model ID `qwen4-off` disables only answer thinking. Both choices keep Check task, prompt caching and private drafting with eligible component reuse. See the guide for Plan and Act settings and the tested CLI path.
- **VS Code with [Continue](https://docs.continue.dev/customize/model-providers/top-level/openai)**. Set `provider` to `openai`, `apiBase` to the printed URL including `/v1`, `model` to `qwen4` and `apiKey` to the gateway key. Start with chat.
- **[Codex](https://developers.openai.com/codex/config-reference)**. In a separate configuration, select the Responses provider below and supply the key through the `QWEN4_API_KEY` environment variable. Replace `<host>` with the actual address.
- **[Claude Code](https://code.claude.com/docs/en/env-vars)**. In a separate shell set `ANTHROPIC_BASE_URL` to the HTTPS origin **without** `/v1`, `ANTHROPIC_AUTH_TOKEN` to the gateway key and `ANTHROPIC_MODEL` to `qwen4`. Check the client's selected model, authentication and policy before sending code.

```toml
model = "qwen4"
model_provider = "jetson"

[model_providers.jetson]
name = "Jetson"
base_url = "https://<host>:8443/v1"
env_key = "QWEN4_API_KEY"
wire_api = "responses"
```

The [pinned server](https://github.com/ggml-org/llama.cpp/blob/1f48d0c2dfbd2677bfd728649b71ef49e93afa80/tools/server/server.cpp#L204-L237) registers these routes. A route alone does not guarantee full client compatibility. Live model tool calls, model discovery, context limits, client-specific extensions and end-to-end IDE sessions remain unverified. Keep command and file permissions under review.

## Performance and verification

When the gateway is off, existing requests follow their original path. When enabled, Caddy handles TLS. The GA1A route goes through a separate local editor helper. Raw API traffic goes directly to the loopback model. Browser chat uses the Python helper. HTTPS, network latency and any on-board indexing add work. One model slot serves both paths. Use one active generation at a time, since parallel agent requests can queue or replace a cached prefix. No LAN throughput or Jetson memory result has been measured.

Run these checks from the source root with Caddy on PATH and Playwright and Chrome available. They use loopback, temporary certificates, a disposable checkout and synthetic responses. They do not exercise the deployed model.

```sh
python3 -B -m unittest discover -s chat -p 'test_lan.py'
node chat/check_browser.cjs --lan --plain
node chat/check_browser.cjs --lan --trial
```
