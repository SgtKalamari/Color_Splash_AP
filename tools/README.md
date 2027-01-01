# Tools

## VioletPassageState.ps1 (start it with VioletPassageState.cmd)

A test tool for Violet Passage showing a painted sea with a broken bridge. That happens when the Big Blue Paint
Star comes before the pirate ship part, which the original game never allows. The script shows, and on request
changes, the three values the level keeps for this. Read the script before you run it.

- It only reads and writes those three bytes of the running game, through Cemu. It changes no files, installs
  nothing and doesn't need Archipelago, so it works with any version of the randomizer and with the US and EU game.
- It changes nothing until it has shown the old and new values and you type `yes`.
- Change values only while Mario is **not** in Violet Passage, for example on the world map.

| Value | Offset | Game name | Meaning |
|---|---|---|---|
| Ship | 1128 | `GS_V2_PirateShipState_FLG` | the pirate ship's progress |
| Sea | 1130 | `GS_V2_VioletPortWhite_FLG` | 4 or more: the sea is painted |
| Port | 1131 | `GS_V2_VioletPort_FLG` | 2 or more: the bridge to the ship is fixed |

Run it with Cemu and the game running:

- **Easiest:** double-click `VioletPassageState.cmd` (next to the script). It starts the script for this one run,
  without changing PowerShell's settings. The script shows the values, then asks for each one whether to change it
  (press Enter to keep it). The window stays open afterwards, also when something goes wrong, so you can read it.
  The `.cmd` is four lines: open it in Notepad to see what it runs. Double-clicking the `.ps1` itself only opens it
  in Notepad.
- **From a PowerShell window** in the folder with the script (the options skip the questions):

```
powershell -ExecutionPolicy Bypass -File .\VioletPassageState.ps1
powershell -ExecutionPolicy Bypass -File .\VioletPassageState.ps1 -Sea 3
```

`-ExecutionPolicy Bypass` applies to that one run only and changes no settings.

If it can't find Cemu's `log.txt`, give its path with `-CemuLog "C:\path\to\log.txt"`.

If you'd rather not run a script, Cemu's own **Debug > Memory searcher** can show and change the same bytes. The
flag manager's address is stored at `0x100B5F58`, and the values are at that address + the offsets above.
