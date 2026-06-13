# Install Guide: Cities: Skylines II on macOS via CrossOver

Complete walkthrough from a clean Mac to a working game.

**Tested on:** Apple M3 / 16 GB / macOS 26.4 "Tahoe" / CrossOver 26.2

---

## Prerequisites

- Apple Silicon Mac (M1/M2/M3/M4) — Intel not tested
- macOS 13 Ventura or later (macOS 26 Tahoe recommended)
- ~25 GB free disk space for Steam + CS2
- A **CrossOver** licence (codeweavers.com) — CrossOver 26.2 recommended
- A **Steam** account that owns Cities: Skylines II
- Python 3 — included with Xcode Command Line Tools (`xcode-select --install`)

---

## Step 1 — Install Apple Game Porting Toolkit (optional but recommended)

CrossOver 26.x bundles its own D3D-to-Metal translation layer, so GPTK is not
strictly required.  Installing it separately can improve compatibility and
performance on some titles.

```bash
# Install Homebrew if not present
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Add Apple's tap and install GPTK
brew tap apple/apple http://github.com/apple/homebrew-apple
brew install game-porting-toolkit
```

> **Note:** If you skip GPTK, CrossOver's bundled D3DMetal is used.  The
> Metal HUD will show "GPTK 4.0b1" even without a separate GPTK install —
> that refers to CrossOver's internal version.

---

## Step 2 — Install CrossOver

1. Download CrossOver from [codeweavers.com](https://www.codeweavers.com/crossover).
2. Open the `.dmg` and drag CrossOver to `/Applications`.
3. Launch CrossOver and complete the licence activation.

---

## Step 3 — Create a Steam bottle

1. In CrossOver, click **Install a Windows Application**.
2. Search for **Steam** and click **Install**.
3. CrossOver will create a new bottle (default name: `Steam`) and install Steam.
4. Let Steam update itself fully before proceeding.

---

## Step 4 — Configure the Steam bottle

In CrossOver, right-click the **Steam** bottle → **Settings**:

| Setting | Value |
|---------|-------|
| Graphics | **D3DMetal** |
| Synchronization | **MSync** |
| DLSS | **Enabled** |
| High-Resolution / Retina mode | **Enabled** |

---

## Step 5 — Install Cities: Skylines II via Steam

1. Launch Steam from CrossOver.
2. Sign in to your Steam account.
3. Find and install **Cities: Skylines II** (~20 GB).
4. Wait for the download to complete — do not launch the game yet.

---

## Step 6 — Apply the patches

The game will show a black screen without these patches.  Run them once before
the first launch and again after every CS2 update.

```bash
# Find the game directory (replace <BOTTLE> with your bottle name, usually "Steam")
GAME="$HOME/Library/Application Support/CrossOver/Bottles/<BOTTLE>/drive_c/Program Files (x86)/Steam/steamapps/common/Cities Skylines II"

# Clone the patcher
git clone https://github.com/YOUR_USER/cs2-macos-patcher.git /tmp/cs2-patcher

# Run
bash /tmp/cs2-patcher/patcher/patch.sh "$GAME"
```

Expected output:
```
=== Cities: Skylines II — macOS Compatibility Patcher ===
[OK] Game buildid 23468665 matches tested version.
[1] Patch A — cohtml_Unity3DPlugin.dll …
[2] Patch B — Colossal.IO.dll …
[3] Patch C+F — Colossal.IO.AssetDatabase.dll …
[4] Patch D+E — Colossal.PSI.Common + PSI.Steamworks …
[5] Settings stubs …
=== Patching complete ===
```

If you see `[WARN] Game buildid … differs from tested`, the patcher will still
attempt pattern matching.  If a patch fails, open an issue with the buildid.

---

## Step 7 — Launch the game

1. In CrossOver, launch **Steam** from the Steam bottle.
2. Click **Play** on Cities: Skylines II.
3. On first launch you will see a **"Corrupted Content: Game"** dialog — this is
   expected.  Check **Don't show again** and click **OK**.
4. The main menu should appear.

---

## Step 8 — Recommended in-game video settings

Go to **Options → Video** and set:

| Setting | Recommended |
|---------|-------------|
| Display mode | **Fullscreen Windowed** |
| Resolution | **1920×1080** (or 2560×1440 if your display supports it) |
| Depth of Field | **Off** |
| Motion Blur | **Off** |
| Volumetric Clouds | **Off** (big FPS win on 16 GB) |

These settings provide the best balance of performance and stability.  Native
Retina resolution is not recommended — the game doesn't scale UI well at very
high resolutions under Wine.

Expected performance on M3 / 16 GB (1080p, medium-high settings):

| City size | FPS (approx.) |
|-----------|--------------|
| New city (empty) | 40–60 |
| Small city (~10k population) | 25–40 |
| Large city (100k+) | 15–25 |

---

## After a game update

Steam overwrites patched DLLs when CS2 updates.  Re-run:

```bash
bash /tmp/cs2-patcher/patcher/patch.sh "$GAME"
```

The script is idempotent — backups are never overwritten.

---

## Uninstalling / restoring originals

Each patched DLL has a `.bak` file alongside it.  To restore:

```bash
MANAGED="$GAME/Cities2_Data/Managed"
PLUGINS="$GAME/Cities2_Data/Plugins/x86_64"
for f in "$MANAGED"/*.bak "$PLUGINS"/*.bak; do
    original="${f%.bak}"
    cp "$f" "$original"
    echo "Restored: $original"
done
```

---

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for common issues including:
- Persistent black screen after patching
- Recurring FileNotFound / settings dialogs
- Performance issues
- How to find and report new error paths in Player.log
