# Troubleshooting

## "Corrupted Content: Game" dialog on every launch

**Expected and non-breaking.**  The game's `Game.ntl` DLC attribute file uses
a PKCS7 padding byte of `0x00`, which Mono/Wine rejects as invalid.  Patch D
makes this failure non-fatal, but the game still surfaces the warning.

**Fix:** Click **Don't show again**, then **OK**.  The dialog will not reappear.

---

## Black screen with only a cursor

If the game launches but shows a black screen:

1. **Check that all patches were applied.**  Run `patch.sh` again — it will
   report any patches that weren't applied.  If a patch says `[WARN] Pattern
   not found`, the game may have updated and overwritten the patched DLLs.

2. **Check the log** (see below) for `'gameui' database does not exist`.  If
   present, Patches D/E/F were not all applied correctly.

3. **Verify the game files via Steam** and re-run `patch.sh` immediately after.

---

## FileNotFound / DirectoryNotFoundException dialogs

The game tries to open settings and config files that may not exist in a fresh
Wine bottle, producing dialogs like:

> DirectoryNotFoundException: Could not find a part of the path
> `C:\users\crossover\AppData\Local\JetBrains\Toolbox\.settings.json`

**Fix:** The `fix_settings_stubs.py` script (run automatically by `patch.sh`)
creates empty stub files for known paths.  If you see a new path:

### Reporting a new settings error path

1. Find the game log:
   ```
   ~/Library/Application Support/CrossOver/Bottles/Steam/drive_c/users/crossover/AppData/LocalLow/Colossal Order/Cities Skylines II/Player.log
   ```

2. Search for the problematic paths:
   ```bash
   grep -E "FileNotFoundException|DirectoryNotFound|Could not find a part of the path" \
     ~/Library/Application\ Support/CrossOver/Bottles/Steam/drive_c/users/crossover/AppData/LocalLow/Colossal\ Order/Cities\ Skylines\ II/Player.log \
     | sort -u
   ```

3. Note the Windows path in the error message and open an issue, or add it to
   the `STUBS` list in `patcher/fix_settings_stubs.py`:
   ```python
   STUBS = [
       # existing entries …
       (
           r"users\crossover\AppData\Local\NewApp\config.json",
           "{}",   # minimal valid JSON
       ),
   ]
   ```
   Then re-run `patch.sh`.

---

## Game updated — patches stopped working

Steam overwrites patched DLLs on every update.  Re-run:

```bash
bash /path/to/cs2-macos-patcher/patcher/patch.sh "$GAME"
```

If the patcher then warns `[WARN] Pattern not found` for a patch, the game
code changed in a way the pattern no longer matches.  Open an issue with:
- The new Steam buildid (from `appmanifest_949230.acf`)
- Which patch failed

---

## Poor performance

Recommendations:
- Set **Display mode: Fullscreen Windowed** (not full-screen — reduces driver overhead).
- Set **Resolution: 1920×1080** (native Retina resolution causes scaling overhead under Wine).
- Disable **Depth of Field** and **Motion Blur** (single biggest FPS wins).
- Disable **Volumetric Clouds** on 16 GB RAM systems.
- Keep **High-Resolution / Retina mode** ON in CrossOver bottle settings (counter-intuitively, OFF can hurt performance on Apple Silicon).

---

## Where to find the game log

```
~/Library/Application Support/CrossOver/Bottles/Steam/drive_c/users/crossover/AppData/LocalLow/Colossal Order/Cities Skylines II/Player.log
```

Quick open in Terminal:
```bash
open ~/Library/Application\ Support/CrossOver/Bottles/Steam/drive_c/users/crossover/AppData/LocalLow/Colossal\ Order/Cities\ Skylines\ II/
```

Key things to look for:

```
# Black screen root cause
'gameui' database does not exist

# DLC integrity failure (expected / non-fatal after Patch D)
Content integrity check failed: Game

# Win32 file-not-found dialogs
FileNotFoundException: Could not find
DirectoryNotFoundException: Could not find a part of the path
```
