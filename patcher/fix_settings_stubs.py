#!/usr/bin/env python3
"""
fix_settings_stubs.py — create stub files that prevent settings-path errors.

Under Wine on macOS, the game tries to read several settings/config files that
may not exist in a fresh installation or Wine bottle.  Rather than crashing or
showing an error dialog, it should find an empty (but valid) file.  This script
creates those stubs.

The stub list is intentionally kept simple so that newly discovered paths from
Player.log can be added as one-line entries.  See TROUBLESHOOTING.md for how to
find new paths to add.

Usage:
    python3 fix_settings_stubs.py [--bottle-dir PATH]

If --bottle-dir is not provided, the script attempts to auto-detect a CrossOver
or Whisky bottle that contains Steam.
"""

import argparse
import json
import os
import sys

# ---------------------------------------------------------------------------
# Stubs: (relative Windows path from drive_c, file contents)
# Add new entries here as they are discovered in Player.log.
# ---------------------------------------------------------------------------
STUBS = [
    # JetBrains Toolbox settings — game scans for installed JetBrains IDEs
    (
        r"users\crossover\AppData\Local\JetBrains\Toolbox\.settings.json",
        "{}",
    ),
    # Paradox SDK mod playset lock file — created on first launch but the
    # directory may not exist yet, causing DirectoryNotFoundException
    (
        r"users\crossover\AppData\LocalLow\Colossal Order\Cities Skylines II\.cache\Mods\playset_config_lock.json",
        "{}",
    ),
]


# ---------------------------------------------------------------------------
# Bottle auto-detection
# ---------------------------------------------------------------------------

def find_bottles() -> list[str]:
    """Return candidate drive_c directories for CrossOver and Whisky."""
    candidates = []

    # CrossOver
    cx_root = os.path.expanduser(
        "~/Library/Application Support/CrossOver/Bottles"
    )
    if os.path.isdir(cx_root):
        for bottle in os.listdir(cx_root):
            dc = os.path.join(cx_root, bottle, "drive_c")
            if os.path.isdir(dc):
                candidates.append(dc)

    # Whisky
    whisky_root = os.path.expanduser(
        "~/Library/Containers/com.isaacmarovitz.Whisky/Bottles"
    )
    if os.path.isdir(whisky_root):
        for bottle in os.listdir(whisky_root):
            dc = os.path.join(whisky_root, bottle, "drive_c")
            if os.path.isdir(dc):
                candidates.append(dc)

    return candidates


def pick_bottle(candidates: list[str]) -> str | None:
    """Return the bottle that most likely contains Steam + CS2."""
    for dc in candidates:
        steam = os.path.join(dc, "Program Files (x86)", "Steam",
                              "steamapps", "common", "Cities Skylines II")
        if os.path.isdir(steam):
            return dc
    # Fall back to first candidate that has Steam at all
    for dc in candidates:
        if os.path.isdir(os.path.join(dc, "Program Files (x86)", "Steam")):
            return dc
    return candidates[0] if candidates else None


# ---------------------------------------------------------------------------
# Stub creation
# ---------------------------------------------------------------------------

def create_stubs(drive_c: str) -> int:
    created = 0
    for win_rel_path, contents in STUBS:
        # Convert Windows path separators to host OS
        rel = win_rel_path.replace("\\", os.sep)
        full_path = os.path.join(drive_c, rel)
        dir_path  = os.path.dirname(full_path)

        if os.path.exists(full_path):
            print(f"  [exists]  {full_path}")
            continue

        os.makedirs(dir_path, exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(contents)
        print(f"  [created] {full_path}")
        created += 1

    return created


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bottle-dir",
        metavar="PATH",
        help="Path to the Wine bottle's drive_c directory "
             "(auto-detected if omitted)",
    )
    args = parser.parse_args()

    if args.bottle_dir:
        drive_c = args.bottle_dir
        if not os.path.isdir(drive_c):
            sys.exit(f"ERROR: --bottle-dir not found: {drive_c}")
    else:
        bottles = find_bottles()
        drive_c = pick_bottle(bottles)
        if not drive_c:
            sys.exit(
                "ERROR: Could not auto-detect a Wine bottle with Steam.\n"
                "Pass --bottle-dir /path/to/drive_c explicitly."
            )
        print(f"Auto-detected bottle: {drive_c}")

    print(f"\nCreating settings stubs in: {drive_c}")
    n = create_stubs(drive_c)
    print(f"\n{n} stub(s) created.")
    if n == 0:
        print("All stubs already present — nothing to do.")


if __name__ == "__main__":
    main()
