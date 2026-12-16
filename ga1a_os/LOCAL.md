# Try the blue GA1A terminal with Magnitude

On a Mac or Linux computer with Python 3.10+, open [Magnitude](https://magnitude.dev/) and [download a model](https://docs.magnitude.dev/get-started) that fits your computer. Keep Magnitude open. If you already have the [CLI](https://docs.magnitude.dev/installation/cli-only) and a model, you can run `magnitude serve` in a separate terminal instead.

In the folder containing `ga1a_os`, run

```sh
python3 -B -m ga1a_os.local
```

If several models appear, enter a number. Try asking “What is 7 times 8? Reply with just the number.” The first request can take longer while the model loads. Use `/status` to check that the server lists the selected model, `/new` for a fresh chat and `/exit` to leave.

This is **local text chat only**. Magnitude supplies the model and inference speed. This mode leaves out the Jetson engine, OS services, coding tools and live preview. It requires no Jetson, SSH or extra Python packages.

## Connection details

GA1A uses [Magnitude’s local API](https://docs.magnitude.dev/api/overview) at `http://127.0.0.1:10100/inference/v1`. It lists models and streams [chat completions](https://docs.magnitude.dev/api/endpoints). The [desktop application](https://github.com/magnitudedev/magnitude) serves locally without a key. If discovery fails, run `magnitude status` and `magnitude models list` using the [CLI](https://docs.magnitude.dev/reference). To skip discovery, append `--model 'MODEL_ID'` with the exact ID from the API.

For another compatible local server, supply its port and path, for example `--port 8080 --base /v1`. If that server requires a bearer key, set `GA1A_LOCAL_API_KEY` privately in the environment for this process. Only use a server you trust. The terminal sends each submitted message and the completed turns in this chat to that local port. It keeps history in memory and never runs model output. The server and terminal scrollback can retain data separately.
