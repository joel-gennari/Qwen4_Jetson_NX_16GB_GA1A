# A reply before Return

GA1A 1.12.3 · 17 December 2026 · Jetson owner terminal

On a Mac or Linux workstation, run `ga1a` in a folder for live replies and [reviewed project reads and edits](PROJECT.md) in one prompt. Use `ga1a chat` to start in chat only. Type `/` in the workstation prompt to browse [one-message prompts](PROJECT.md#one-message-prompts). A recognised name turns yellow in the colour editor.

The workstation defaults to [ISTA 64K Quick](PROJECT.md#model-selection) on the prepared Jetson. Fast preview uses the same ISTA prompt, history and thinking mode as submission. The peer starts work after 25 ms at a sentence ending, 180 ms for other Quick drafts and 320 ms with thinking. An edit, Escape or a mode change cancels the previous draft. Enter continues an exact match, including a reply still streaming. Only a completed, submitted answer enters history. Commands and project file operations wait for Enter. Turn previews off with `/live off` before typing anything sensitive.

**Find your way around.** Type `/help` for controls or `/about` for capabilities and limits. In an empty fast prompt, **Ctrl-G** (**Fn+Ctrl-G** on Mac) loads a starter such as a six-word mystery on Mars. Press it again to cycle suggestions. The preview can start on the Jetson, but only Return submits a turn. Once you edit, Ctrl-G leaves your words alone. It is inactive during clarification.

**Ask once.** From the shell use `ga1a help`, `ga1a about` or `printf '%s\n' 'What is a mutex?' | ga1a ask`. On a Mac use the latest [SSH launcher](../GA1A.command). Ask accepts up to 256 KiB on resident ISTA 64K and otherwise up to 64 KiB of UTF-8 plain text on stdin and prints a complete visible answer. It skips the planner and sends no conversation history, tools or project files. Use the [worker](../ga1a_worker/README.md) for a reviewed edit plan. Never pipe generated answers into a shell.

Run `ga1a` and type `/live on` or `/live fast`. Both select fast mode. On the reference account this is already enabled. Restart older terminals to pick up the client code. Try typing “Repeat the word cobalt exactly once. Reply with just that lowercase word.” Pause without pressing Return.

- **Fast on Qwen4** starts a direct reply after about 12 ms at a sentence ending (`.`, `?` or `!`) or 180 ms of quiet otherwise. Spaces between words reset the quiet period. This skips the separate planner even if you press Return immediately. The model may make an assumption where the planner would have asked you. You can switch modes at any prompt.
- **Checked on Qwen4** starts a task check after 320 ms of quiet. Use `/live checked` when a clarification matters. The first hint comes from the client. The panel can show the model’s interpretation, then the answer as it streams. Both modes show only visible output.
- **Reply ready** means the answer is prepared. Press Return to submit the unchanged turn. If a question needs answering, **Question ready** shows the clarification first. Only submission can create a pending decision. No tools run in the preview.
- Use Page Up and Page Down to read a longer reply. Edit the request to discard the old preview. Ctrl-U clears the input. Escape cancels preview work and leaves your input intact. Return still sends normally.
- **Checking task** means the planner is still running. Return can finish this check and use it for the answer. If you submit before the pause, the normal request starts on Return. A busy model, expiry or an interrupted check can also mean waiting for a fresh answer.

## Moon Duel

Type `/play` in the current workstation launcher on Mac or Linux with a connected Jetson. Use a UTF-8 terminal at least 55 columns by 15 rows with a font that supports Unicode Braille patterns. Each standing astronaut uses four columns and two rows. The game works in chat only and in a project. Finish any pending clarification first. A fresh workstation install from this source works with the signed 1.13.0 Jetson gateway. The older launcher bundled with that release predates the game.

You're the blue astronaut. Press **Space** to launch. Both astronauts fire automatically. **You have five lives. GA1A has unlimited respawns.** Every hit on GA1A adds one to the centre score. A hit on you costs one life. If both land together, both count. A hit breaks the astronaut into fragments and shows the result. Respawning preserves your score, remaining lives and firing rate. Losing your last life ends the run.

| Key | Action |
| --- | --- |
| A / D or ← / → | Move on your own ledge. The edge stops you. |
| W or ↑ | Jump and fire in the high lane. |
| Space during play | Slide under high shots in the last direction you moved. The first slide defaults to forward. |
| A or ←, then Space | Slide backwards |
| D or →, then Space | Slide forward |
| R at a retry prompt | Reconnect and keep your match |
| P | Pause or resume. The game pauses after 45 seconds without input. |
| M | Mute or unmute effects for this game |
| Space or R after game over | Start over with five lives, zero points and the initial firing rate |
| Esc, Q or `/stop` then Enter | Return to the same chat |

**S and Down have no movement binding.** Slide with Space. At the edge, reverse direction. If you're at the front, press A then Space to slide back. At the rear, use D then Space. The footer shows which way to go. Trying to slide farther into an edge leaves you standing. A jump, a pause or a respawn keeps your last direction. Jump over low shots. If a shot is due during a slide, it travels along the ground. Sliding never delays the next shot.

**Sound** plays on the workstation. Listen for a high pop from blue, a lower pop from red, a rising jump tone and a quiet sliding sound. Hits have a short explosion sound. The game creates five short local clips, plays them with macOS `afplay` or an available Linux player and removes them on normal exit. Playback is optional. A missing player or a native Jetson session over SSH leaves the game silent. Mute never changes system volume.

**Three heights, one way through.** A slide fires low, standing or running fires through the middle and jumping fires high. Opposing shots at the same height cancel in a flash of blue and red sparks. Shots at different heights pass each other. If both astronauts stay upright, try sliding just before the next shot. Watch for the red shot coming back through the middle.

A clear shot across the starting gap takes **2.5 seconds** throughout the game. Moving closer cuts that time. Both astronauts move up one AUTO level every 12 seconds of active play. Pauses and respawn breaks freeze the clock.

| AUTO | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seconds between shots | 1.30 | 1.05 | 0.85 | 0.70 | 0.60 |
| Slide duration in seconds | 0.60 | 0.57 | 0.53 | 0.50 | 0.47 |

**Double-tap Space to chain slides.** A full slide covers half the distance from the starting position to the front edge. Tap Space again during a slide and the next one starts without a gap. The footer shows **Slide queued**. Only one extra slide can wait, so repeated taps never leave you committed to a long sequence. The ledge stops the chain.

**Change your mind mid-slide.** W jumps immediately. Pressing the opposite direction breaks the slide and clears the queued move. A then W jumps backwards from the front edge, and A then Space slides back. Tap Space in the final 0.15 seconds of a jump to slide on landing. The arrow keys work too.

The active model picks the red astronaut's moves. ISTA uses the existing session and asks for one capital letter from the first move. Qwen4 uses its separate game channel. Before asking, the game simulates up to **2.5 seconds** (150 ticks) in a private copy. It advances both players and checks which shots cancel. It estimates the scene when a reply should arrive and checks for an impact through the end of the flight. Each request starts fresh. The forecast assumes no new keypresses and cannot change the live score, play sounds or move either astronaut. The [Jetson pilot](moon_pilot.py) turns the [arena state](moon.py) into a short direct question. The model chooses to slide either way, jump, advance or retreat. It gets a cue to slide before firing at a standing player and to jump when a low shot is about to arrive. It can miss a late shot. The footer shows the latest successful request time. [Timing check](../JOURNAL.md#17-december-2026--moon-duel-timing)

**If a match pauses**, look at the centre of the arena. Moon Duel shares the Jetson’s inference slot with chat. It checks again after a brief busy signal. Qwen4 tries one automatic reconnect if the link drops or a move times out. A failed shared ISTA connection requires reopening the workstation. If the problem persists, the game shows the reason and stops making requests. Press **R** to retry with your score and lives intact, or **Esc** to return to chat and run `/doctor`. Pause with P or exit before starting another task.

## Save an HTML page

1. Start a new chat with the [desktop launcher](../GA1A.command) and a compatible Jetson terminal, both version 1.12.3 or later. Ask for one complete HTML document in a single code block.
2. Press Return and wait for **Type /save to save this page to your Desktop.**
3. Type `/save` and press Return. Look for **Saved to** and the full path. Review the file before opening it. Pages may contain scripts or load external resources.

The page travels over the existing SSH connection. The desktop launcher chooses a new timestamped HTML filename on every save and reports success after closing the file. No second command or remote export is needed. If access fails, check Desktop permissions and retry before asking a new question. Only the latest submitted reply is eligible. A draft, an interrupted reply, multiple blocks, a missing closing `</html>` tag or a page larger than 2 MiB cannot be transferred. The document check cannot establish safety or correctness.

**Mac.** Use Python 3.10+ with the verified `jetson` SSH alias. Start `./GA1A.command chat` from the checkout or [install the workstation launcher](PROJECT.md#install-the-workstation-launcher) and run `ga1a chat`. The destination is `~/Desktop`. macOS may ask Terminal for Desktop access.

**Windows.** With the Python 3 launcher, [OpenSSH client](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh-overview) and a verified `jetson` alias, keep `GA1A.cmd` beside `GA1A.command`. Run `.\GA1A.cmd chat` in Windows Terminal. The launcher asks Windows for the [Desktop known folder](https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid) so it can follow redirection. Tested with a simulated folder lookup only. Native Windows SSH and console behaviour still need verification.

**Direct Jetson login.** Without the desktop launcher, `/save` creates a separate private file in `~/.local/state/ga1a-pages/` on the Jetson and prints a manual copy command. Clearing chat leaves saved files in place on either device.

## Give one reply more time

The live preview controls below apply to Qwen4. On coding requests the blue panel can suggest switching with `\model`. On ISTA, **Ctrl-T** cycles the available [ISTA thinking modes](PROJECT.md#ista-thinking-modes) for one message. The coding suggestion stays hidden.

Start `ga1a --qwen4` in a new terminal session. Type “Draw a boy holding a light” and wait for the answer to start. Append “ blue balloon” and press **Ctrl-T**. The preview clears and the panel shows **Short this turn**. Press Enter whenever you like. GA1A can continue the current generation while you wait. Your following message returns to the session default.

| Control | Effect |
| --- | --- |
| Ctrl-T in the live composer | Cycle Off → Short → Full → Off on this draft. Keeps the text, cursor and prior conversation. |
| `/think` | Toggle the session between Off and Short. From Full it returns to Off. |
| `/think short` or `/think full` | Allow up to 512 or 1,536 reasoning tokens within the 3,072-token response budget. |
| `/think off` | Return to direct generation. Each new terminal session starts here. |
| `/status` | Show the default, model readiness and context size. |

Thinking and task checking are independent. `/live checked` adds a planning step. A pending clarification keeps its original mode until resolved. `/live off` disables previews and Ctrl-T, while the slash commands still work. The local arithmetic path remains exact. These controls are for the Jetson terminal. The Magnitude client uses its own backend.

When thinking is enabled, ordinary edits wait 320 ms before starting work. Ctrl-T starts the switch immediately. A mode change invalidates the previous reply, even for identical text. The moving dot and timer indicate the server has emitted a reasoning signal. Only the visible reply enters history. The extra budget can delay the first word and leaves less space for long answers. It cannot guarantee a better result.

In a 1.10.0 SSH replay, the light drawing was already streaming when “ blue balloon” and Ctrl-T arrived. Short spent 15.56 s between the thinking indicator and visible writing. Enter at that point showed the opening SVG in 39 ms. The revised output named a balloon, ended the SVG and finished normally. The gateway recorded 40.25 s for the entire answer. Markup was checked as text only. In 1.10.1 a prepared Short reply took 26 ms from Enter to the requested word. A fast follow-up remembered that word. Enter during Full thinking continued the running request. All three used their own matching previews.

## Try a running sum

Type `calculate 1 + 1` and add ` + 1` a few times. After a plus sign the panel shows **Subtotal**. Each new number shows **Exact sum**. Change an earlier number and the [terminal calculator](running_sum.py) rebuilds the total. Extending the last number reuses the subtotal through the last unchanged plus. Only Return adds the complete expression and result to the conversation.

In fast mode the word `calculate` is optional for expressions with a binary operator. Type `1+1+1` to see **3**. Type `*` and the panel waits for the next number. Append `2` to see **4**. Parentheses change the result of `(1+1+1)*2` to **6**. These are terminal calculations. They work independently of the model’s choice of language and formatting.

The parser supports addition, subtraction, multiplication, division, decimal numbers, unary minus, parentheses and a final `?` or `=`. It uses exact fractions and displays terminating decimals up to 128 places. Limits are 4,096 characters, 128 digits per number, 32 nested parentheses and 2,048 bits per intermediate numerator or denominator. Plain numbers and common date formats need `calculate` to force arithmetic. Explanations, unsupported syntax, checked mode and replies to a pending decision use normal chat. No expression is executed as code.

On 1.8 the final digit of `1+1+1*2` appeared with the correct total after 26 ms in one 131-column SSH check. Enter delivered **4**. The panel also redrew the same result through 146 → 131 → 72 → 131 columns. The renderer disables automatic wrapping during each frame so a delayed SSH resize cannot turn a border into extra rows.

In a real SSH session, starting with `calculate 1` and appending nine ones took 14–27 ms per new digit to visible total, median 21 ms. Extending the final number to 10 gave 19. Undo restored 10 and changing the first 1 to 4 gave 13. The gateway recorded no model submissions for these calculations. A separate chat check prepared the correct word in 1.22 s on the first run following service restoration and 636 ms on the warm repeat. Return to word took 142 ms and 23 ms respectively. Both discarded a superseded word correctly.

## What goes to the Jetson

With preview on, unsent text and completed turns can reach the local model. Use `/live off` **before** entering sensitive text. This command applies to the current session. An empty `~/.config/ga1a/live-typing` file on the Jetson enables preview for future compatible terminals. Fast mode starts automatically when live typing is enabled. The old live-fast file is no longer needed. Remove the live-typing file to start future sessions with preview off. Use a UTF-8 terminal over trusted SSH.

The [client](typing_preview.py) limits speculative work to ordinary messages of 2–4,096 characters and 64 KiB including encoded history. Commands and replies to pending decisions use the submitted path. The [gateway](live.py) checks the same request and answer settings as the [editor](../chat/editor.py). A single-use ticket binds the work to the request including history. It requires a connected client and expires within three minutes of planning. A matching submission can take over an answer in progress. Changed input discards the old work. Unsent turns stay out of chat history and request accounting. The model cache, server logs and terminal scrollback can still retain data. Editing frequently can waste GPU work and displace useful cached context on the single slot.

## Prefix reuse while typing

[Round 89](../jetson/typing89/README.md) puts long automatic guidance before the editable text for fast replies. In the private Jetson replay, changing a light to a light blue balloon kept 375/402 input tokens. After a 750 ms pause, first text arrived 7 ms after Enter and the complete answer took 9.76 seconds. With a 100 ms pause on a night scene first text took 347 ms. These are warm client timings on the device, before SSH and terminal drawing. An incomplete draft or an edit near the beginning can take longer.

Changing the prompt still discards the old answer. [Partial continuation](../jetson/partial90/README.md) kept about half of the interrupted text but produced a wrong configuration before a task-specific retry. [Verified proposals](../jetson/reuse91/README.md) preserved revised answers but saved only 1.3% overall in the stricter replay and slowed SQL. The separate [snapshot test](../jetson/typing89/README.md#editing-completed-code-in-memory) asked the model to edit completed SVG code in memory. The terminal does not automatically submit discarded drafts as context.

[Round 88](../jetson/prefix88/README.md) keeps the original checkpoint for exact repeats and adds an earlier one for long, changing fast drafts on the reference Jetson. A first marked draft can be slower. The first single paste, checked replies and ordinary submitted requests skip the hint. Other installations with the original r6 router retain the same preview controls without the extra checkpoint.

On the deployed 1.8 client, editing a synthetic travel question from France to Japan replaced Paris with Tokyo in 654 ms over SSH. The submitted reply reused 684 of 708 prompt tokens and arrived 36 ms after Enter. This single interactive check includes the terminal pause and network. It is separate from the paired loopback measurements.

## Live terminal tests

These measurements and the terminal capture are from version 1.6. Version 1.7 changes the mode selector and adds running sums.

[This capture](terminal.svg) reproduces an 88-column SSH terminal frame as SVG. The model began streaming a haiku at 540 ms and finished at 1.473 s. The input had not been submitted. Only the visible frame is included. On a second run, pressing Return during generation delivered the start of the answer in 46 ms and the stream completed with one reused answer step.

We sent the same synthetic request in the two modes in fresh terminal conversations on the same warm 32K boost72 slot. The instruction was “Repeat the word cobalt exactly once. Reply with just that lowercase word.” We varied the word, alternated which mode went first, waited for **Reply ready**, submitted and checked the word. All six submissions produced the requested word. The guard measured at most 46.09 °C and at least 2,077 MiB available.

| Word | First mode | Checked to ready | Fast to ready | Fast Return to word |
| --- | --- | ---: | ---: | ---: |
| cobalt | Checked | 5,555 ms | 358 ms | 18 ms |
| amber | Fast | 7,722 ms | 619 ms | 28 ms |
| violet | Checked | 8,142 ms | 426 ms | 14 ms |

The numbers include SSH, the pause and screen refresh. Cache conditions varied between turns. The three fast requests reused 34/38, 13/37 and 33/37 prompt tokens respectively. The checked answer steps reused none after planning. These observations describe short replies only. They do not establish accuracy or a fixed latency gain on other tasks.

We also sent each prompt immediately in fast mode. The requested words appeared in 524, 429 and 529 ms after Return. With 95 ms between keystrokes and Return 95 ms after the last character, the corresponding delays were 481, 499 and 466 ms. Sending early still incurs model time.

### Edits and cache limits

Changing France to Japan with backspaces replaced Paris with Tokyo. Only Tokyo was delivered, in 15 ms after Return. Clearing a story mid-stream and asking for Italy’s capital produced Rome in 858 ms. The first automated check missed Paris because the word was already on screen and the terminal redraws only changed lines. The repeat checked both the stream and ready frame.

The server can reuse an unchanged prefix when a compatible model state is available. Edits near the end of 149- and 708-token requests both reused only 13 tokens. The longer replacement took 2.579 s. A common text prefix alone cannot guarantee token reuse. The current router can restore a checkpoint at the start of the user message. It cannot rewind every intermediate recurrent state. Keep full history and exact request matching. No extra snapshots or persistent draft cache were enabled.

## Earlier reference checks

These are individual functional checks on boost72 at 32K. The generation engine was unchanged. The times measure different parts of a turn and should not be used to estimate sustained tokens per second.

| Check | Observed |
| --- | --- |
| [Old 600-second idle policy](AUTOSTART.md#live-qualification) | The same one-word task took 26.30 s from confirmed sleep. |
| Keep loaded | A warm check took 5.15 s. An observation window over ten minutes included requests. It was not an uninterrupted idle test. |
| 1.5.0 planning only | A prepared check still left 696 ms of work after Return. |
| 1.5.1 full reply | 5.609 s from synthetic input to ready, then 20 ms from Return to seeing the requested word over SSH. Both steps were reused. The planner accounted for 4,503 ms and generation for 661 ms. |
| Replace the word before submission | The new word was correct and neither step was reused. The paired terminal check peaked at 45.94 °C with at least 2,004 MiB available. |
| Ambiguous input | A question appeared after 5.935 s without Return. Clearing the line left no submitted turn. |

[Keep loaded](../SETUP.md#install-the-owner-tools) disables the idle unload on the reference boost72 service. The original timer makes shared RAM available for other software. Short samples found about 9.5 GiB more memory available in sleep. Both idle readings were near 8.1 W at the board input. Longer power and thermal comparisons remain open. Keep the timer on a shared device if other workloads need that memory. Disabling live typing and restoring idle unload are independent choices.

## Build record

For the 1.12.1 build use commit `a38bc3b`. To reproduce the historical 1.10.1 artifacts use commit `a5f2916`, the [package builder](PACKAGE.md) with version `1.10.1` and the [overlay builder](IMAGE.md) with its verified digest. These local artifacts exclude model weights and engine binaries. The overlay still requires a separately provisioned Linux target.

| Private artifact | SHA-256 on the build host |
| --- | --- |
| ga1a-1.10.1.pyz | `6f6a4c4087d0e92ae2917e84bbf57cc09f0023bbdca2bf0af739e043e8110b92` |
| ga1a-1.10.1-overlay.tar | `f64397d6954609bff4486b5d49857d7316983cf475c9f20ddb3e07d36ec0af76` |
| ga1a-1.12.1.pyz | `06710a39f559cae84a850df4c5503836f4911eb96cb5523381cedef1d67ec3f2` |
| ga1a-1.12.1-overlay.tar | `e2e3ac19d4cec98157f5afcb5658c9a7692afb133eb29cd04d5e4b112dc3145c` |
| ga1a-1.12.2.pyz | `a55b270f8ab5dd48be0a3111ea9c7da7432e9ead56550eacf3c4a6a4ec0fecca` |
| ga1a-1.12.2-overlay.tar | `5306c79555a6c6c602aaf5373b60b253b2ef11438ccc44464412204b1f47c763` |
| ga1a-1.12.3.pyz | `7aaec0967bfa68b01a81b73f582f4f7080589fda66f468dd4dac05b8a37349db` |
| ga1a-1.12.3-overlay.tar | `c88fdf60b4f38766929698754b0249b1a99ceacffdc2e50119c0ff1c5a50dd2f` |
