# Lunar Freight

Open [index.html](index.html) with the other five files in the same folder. Guide the rover through four cargo depots and push every orange crate onto a docking ring. You can push one crate at a time. If you trap one against a wall, undo the move or restart the sector.

| Action | Keyboard | Touch or mouse |
| --- | --- | --- |
| Move | Arrow keys or WASD | Direction buttons |
| Undo | Z | Undo |
| Restart this sector | R | Restart |
| Advance after a win | Enter | Next Sector |

Clearing the last sector takes you back to the first. Refreshing the page starts a new game. No server, network or saved state is required.

GA1A wrote the six game files from empty targets. The [experiment report](../../quality/freight80/README.md) covers the supplied interfaces, automatic checks, earlier failures and independent play tests. To embed the CSS and scripts in a single offline page, run this at the repository root with a new destination.

```sh
python3 -B -m quality.freight80.pack /tmp/Lunar-Freight.html
```
