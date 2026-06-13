"""
cs2patch.py — shared helpers for the CS2 macOS patcher.

Provides:
  - find_pattern / is_already_patched  — wildcard byte-pattern matching
  - get_steam_buildid                  — read Steam appmanifest
  - backup_dll                         — create/manage .bak files (never clobbers a good backup)
  - apply_patch                        — write patch bytes, return True if changed
  - check_version_warn                 — warn loudly when buildid doesn't match tested version
"""

import os
import re
import shutil
import struct
import sys

# The game version this patcher was developed and tested against.
TESTED_BUILDID = "23468665"   # CS2 v1.5.10f1 / Unity 2022.3.71f1
STEAM_APPID    = "949230"


# ---------------------------------------------------------------------------
# Pattern matching
# ---------------------------------------------------------------------------

def find_pattern(data: bytes | bytearray, pattern: list) -> list[int]:
    """Return all byte offsets where `pattern` matches.

    Each element of `pattern` is either an int (exact match) or None (wildcard).
    """
    plen = len(pattern)
    matches = []
    for i in range(len(data) - plen + 1):
        if all(p is None or data[i + j] == p for j, p in enumerate(pattern)):
            matches.append(i)
    return matches


def is_already_patched(data: bytes | bytearray, pattern: list) -> bool:
    """True if the PATCHED form of `pattern` is already present.

    The caller encodes the post-patch bytes in `pattern` (with None wildcards).
    """
    return bool(find_pattern(data, pattern))


# ---------------------------------------------------------------------------
# Steam / version helpers
# ---------------------------------------------------------------------------

def get_steam_buildid(game_root: str) -> str | None:
    """Read buildid from Steam appmanifest_949230.acf adjacent to the game dir."""
    # Typical layout: …/steamapps/common/Cities Skylines II/  →  …/steamapps/
    steamapps = os.path.dirname(os.path.dirname(game_root))
    manifest  = os.path.join(steamapps, f"appmanifest_{STEAM_APPID}.acf")
    if not os.path.exists(manifest):
        return None
    with open(manifest, encoding="utf-8", errors="replace") as f:
        text = f.read()
    m = re.search(r'"buildid"\s+"(\d+)"', text)
    return m.group(1) if m else None


def check_version_warn(game_root: str) -> str | None:
    """Print a warning if the installed game version differs from the tested one.

    Returns the actual buildid string (or None if not found).
    """
    buildid = get_steam_buildid(game_root)
    if buildid is None:
        print("  [WARN] Could not read Steam buildid — cannot verify game version.")
    elif buildid != TESTED_BUILDID:
        print(f"  [WARN] Game buildid {buildid!r} differs from tested {TESTED_BUILDID!r}.")
        print(f"         Pattern matching will still be attempted. If a patch fails,")
        print(f"         check for an updated patcher at the project repo.")
    else:
        print(f"  [OK] Game buildid {buildid} matches tested version.")
    return buildid


# ---------------------------------------------------------------------------
# Backup helpers
# ---------------------------------------------------------------------------

def backup_dll(dll_path: str, data_unpatched: bytes) -> None:
    """Create or refresh a .bak backup — never overwrites a good backup with patched bytes.

    `data_unpatched` is the *original* (pre-patch) content read from disk.
    Call this before writing patches when the DLL is in its unpatched state.
    """
    backup = dll_path + ".bak"
    if os.path.exists(backup):
        # Never clobber an existing backup — it may be a good clean copy.
        return
    with open(backup, "wb") as f:
        f.write(data_unpatched)
    print(f"  Backup created: {backup}")


# ---------------------------------------------------------------------------
# Patch application
# ---------------------------------------------------------------------------

def apply_patch(data: bytearray, offset: int, patch_bytes: bytes) -> bool:
    """Write `patch_bytes` into `data` at `offset`. Return True if bytes changed."""
    before = bytes(data[offset: offset + len(patch_bytes)])
    if before == patch_bytes:
        return False
    data[offset: offset + len(patch_bytes)] = patch_bytes
    return True


def write_dll(dll_path: str, data: bytearray) -> None:
    with open(dll_path, "wb") as f:
        f.write(data)
