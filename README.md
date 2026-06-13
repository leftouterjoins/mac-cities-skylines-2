# Cities: Skylines II — macOS Patcher

Gets **Cities: Skylines II** running on Apple Silicon Macs via CrossOver.

Without this patcher the game launches but shows a black screen with only the
CS2 cursor — the main menu and all UI are invisible.  Six binary patches to game
DLLs fix Wine incompatibilities that prevent the UI from loading.

## Verified environment

| Component | Version |
|-----------|---------|
| Mac | Apple M3, 16 GB RAM |
| macOS | **26.4 "Tahoe"** (build 25E246) |
| CrossOver | **26.2** |
| Apple GPTK | installed separately (optional — CrossOver bundles its own D3DMetal) |
| Cities: Skylines II | Steam appid 949230, **buildid 23468665** (v1.5.10f1) |
| Unity | 2022.3.71f1 |
| Python | 3.x (any modern 3.8+ install) |

The patcher uses byte-pattern matching and should work on nearby game versions.
If a patch fails after a CS2 update, check the project for updates or open an
issue with your game buildid (found in `appmanifest_949230.acf`).

## Quick start

```bash
# 1. Clone the patcher
git clone https://github.com/YOUR_USER/cs2-macos-patcher.git /tmp/cs2-patcher

# 2. Run (auto-detects game directory and CrossOver bottle)
bash /tmp/cs2-patcher/patcher/patch.sh /path/to/Cities\ Skylines\ II

# 3. Launch CS2 from Steam inside CrossOver
```

Full install guide (CrossOver setup, GPTK, in-game settings): **[docs/INSTALL.md](docs/INSTALL.md)**

## What the patcher fixes

| # | Patch | DLL | Root cause |
|---|-------|-----|-----------|
| A | cohtml UI crash | `cohtml_Unity3DPlugin.dll` | Wrong branch in IAllocator init under Wine |
| B | FindNextFile crash | `Colossal.IO.dll` | `GetLastWin32Error()` returns junk under Wine |
| C | .priority FileNotFound | `Colossal.IO.AssetDatabase.dll` | `File.Exists()` lies under Wine |
| D | Game.ntl non-fatal | `Colossal.PSI.Common.dll` | PKCS7 padding 0x00 rejected by Mono/Wine |
| E | IsDlcOwned always true | `Colossal.PSI.Steamworks.dll` | "Game" absent from ownership dict after D fails |
| F | DLC gate bypass | `Colossal.IO.AssetDatabase.dll` | `TryGetByValue("Game")` fails → content skipped |

Details, byte-level analysis, and the minimal patch set: **[docs/PATCHES.md](docs/PATCHES.md)**

## After a CS2 update

Steam overwrites patched DLLs on update.  Re-run `patch.sh` after every update.

## Known remaining issues

- **"Corrupted Content: Game" dialog on launch** — expected; click *Don't show again* + OK.
  Root cause is the `Game.ntl` PKCS7 padding failure (Patch D makes it non-fatal but the
  game still surfaces the warning).
- **Occasional FileNotFound dialogs for settings files** — run `fix_settings_stubs.py`
  (included in `patch.sh`) or see [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Acknowledgements

- [mbeckenbach/Cities-Skylines-2-MacOS-Patcher](https://github.com/mbeckenbach/Cities-Skylines-2-MacOS-Patcher) —
  original patcher; Patches A, B, C and the pattern-matching approach are
  based on or ported from that project.
- [manolz1/cities2-gptk-fix](https://github.com/manolz1/cities2-gptk-fix) —
  original source of the cohtml je→jne fix (Patch A).
- [AppleGamingWiki — Cities: Skylines II](https://www.applegamingwiki.com/wiki/Cities:_Skylines_II) —
  verified macOS/CrossOver configuration reference.

## License

MIT — see [LICENSE](LICENSE).
