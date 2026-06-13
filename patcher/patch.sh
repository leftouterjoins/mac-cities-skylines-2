#!/usr/bin/env bash
# Cities: Skylines II — macOS/Wine compatibility patcher
#
# Applies six binary patches to game DLLs and optionally creates settings stubs
# in the Wine bottle.  Run from the game root directory or from the patcher/
# subdirectory.
#
# Usage:
#   bash patcher/patch.sh [GAME_ROOT] [--bottle-dir DRIVE_C]
#
# Options:
#   GAME_ROOT        Path to the "Cities Skylines II" folder.
#                    Auto-detected from the script location if omitted.
#   --bottle-dir     Path to the Wine bottle's drive_c (for settings stubs).
#                    Auto-detected if omitted.
#   --skip-stubs     Do not run fix_settings_stubs.py.
#   --skip-cohtml    Skip Patch A (cohtml_Unity3DPlugin.dll).
#                    Use only if you are testing whether this patch is needed.
#
# Re-safe to run after a game update — backups are never overwritten.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
GAME_ROOT=""
BOTTLE_DIR_ARG=""
SKIP_STUBS=false
SKIP_COHTML=false

# --- argument parsing ---
while [[ $# -gt 0 ]]; do
    case "$1" in
        --bottle-dir) BOTTLE_DIR_ARG="$2"; shift 2 ;;
        --skip-stubs) SKIP_STUBS=true; shift ;;
        --skip-cohtml) SKIP_COHTML=true; shift ;;
        -*) echo "Unknown option: $1"; exit 1 ;;
        *)  GAME_ROOT="$1"; shift ;;
    esac
done

# If GAME_ROOT not provided, infer from script location.
# Expected layout: <game root>/patcher/patch.sh
if [[ -z "$GAME_ROOT" ]]; then
    GAME_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
fi

# Sanity-check we have the right directory.
if [[ ! -d "$GAME_ROOT/Cities2_Data" ]]; then
    echo "ERROR: Cities2_Data not found under: $GAME_ROOT"
    echo "Pass the path to the 'Cities Skylines II' folder as the first argument."
    exit 1
fi

PY="$(command -v python3 2>/dev/null || command -v python 2>/dev/null || true)"
if [[ -z "$PY" ]]; then
    echo "ERROR: python3 not found. Install Python 3 and re-run."
    exit 1
fi

echo "=== Cities: Skylines II — macOS Compatibility Patcher ==="
echo "Game root : $GAME_ROOT"
echo "Python    : $PY ($($PY --version 2>&1))"
echo

STEP=0

# A — cohtml UI crash
if [[ "$SKIP_COHTML" == false ]]; then
    STEP=$((STEP+1))
    echo "[$STEP] Patch A — cohtml_Unity3DPlugin.dll (UI render crash)"
    "$PY" "$SCRIPT_DIR/patch_cohtml.py" "$GAME_ROOT"
    echo
fi

# B — Colossal.IO FindNextFile error
STEP=$((STEP+1))
echo "[$STEP] Patch B — Colossal.IO.dll (FindNextFile Win32 error crash)"
"$PY" "$SCRIPT_DIR/patch_colossal_io.py" "$GAME_ROOT"
echo

# C + F — AssetDatabase (.priority skip + TryGetValue gate)
STEP=$((STEP+1))
echo "[$STEP] Patch C+F — Colossal.IO.AssetDatabase.dll (.priority + DLC gate)"
"$PY" "$SCRIPT_DIR/patch_asset_database.py" "$GAME_ROOT"
echo

# D + E — PSI DLC integrity / ownership
STEP=$((STEP+1))
echo "[$STEP] Patch D+E — Colossal.PSI.Common + PSI.Steamworks (DLC decryption + ownership)"
"$PY" "$SCRIPT_DIR/patch_psi.py" "$GAME_ROOT"
echo

# G — settings stubs
if [[ "$SKIP_STUBS" == false ]]; then
    STEP=$((STEP+1))
    echo "[$STEP] Settings stubs — create missing config files to prevent FileNotFound dialogs"
    if [[ -n "$BOTTLE_DIR_ARG" ]]; then
        "$PY" "$SCRIPT_DIR/fix_settings_stubs.py" --bottle-dir "$BOTTLE_DIR_ARG"
    else
        "$PY" "$SCRIPT_DIR/fix_settings_stubs.py"
    fi
    echo
fi

echo "=== Patching complete ==="
echo
echo "IMPORTANT: Steam overwrites patched DLLs on game updates."
echo "Re-run this script after every CS2 update."
