# Arcfall

Open [index.html](index.html) in a desktop browser with this folder intact. No server, model or internet connection is required. Tag 12 floating sentries before they drain your shield. Use cover to separate them and watch the radar in the lower right.

| Action | Control |
| --- | --- |
| Enter or restart | Enter or click the orange button |
| Move and strafe | WASD or up and down arrows |
| Turn | Left and right arrows or mouse after clicking the canvas |
| Pulse | Hold Space or the left mouse button |
| Pause and resume | P or the resume button |
| Release the mouse | Escape |
| Mute and unmute | M |

On touch screens, drag on the left to move. Drag on the right to aim and fire. Tap the top centre to pause. The browser may restrict pointer lock. Keyboard controls work independently.

The renderer uses Canvas 2D, a grid raycaster and procedural artwork. To create a single offline HTML file, run this command at the repository root with a new destination.

```sh
python3 -B -m quality.arena79.pack /tmp/Arcfall.html
```

The [headless project trial](../../quality/arena79/README.md) records Qwen4's contributions, the failed checks and the supervision needed to make this game playable.
