#!/usr/bin/env python3
"""
Patch A — cohtml_Unity3DPlugin.dll: fix UI rendering crash.

Under Wine on macOS, Cohtml's IAllocator init takes the wrong branch, crashing
before the main menu appears.  Flipping a single conditional jump (je → jne,
0x84 → 0x85) selects the correct code path.

Original pattern credit: https://github.com/manolz1/cities2-gptk-fix
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "lib"))
from cs2patch import (find_pattern, is_already_patched, backup_dll,
                      apply_patch, write_dll, check_version_warn)

# None = wildcard byte
PATTERN_UNPATCHED = [0xCC, 0x40, None, 0x48, None, None, None,
                     0x80, None, None, None, 0x48, None, None, 0x0F, 0x84]
PATTERN_PATCHED   = [0xCC, 0x40, None, 0x48, None, None, None,
                     0x80, None, None, None, 0x48, None, None, 0x0F, 0x85]
PATCH_OFFSET  = 15      # byte within pattern to change
ORIGINAL_BYTE = 0x84   # je
PATCHED_BYTE  = 0x85   # jne


def patch_dll(dll_path: str, game_root: str) -> bool:
    with open(dll_path, "rb") as f:
        data = bytearray(f.read())

    if is_already_patched(data, PATTERN_PATCHED):
        print("  Already patched (je → jne) — skipping.")
        return False

    matches = find_pattern(data, PATTERN_UNPATCHED)
    if not matches:
        print("  [WARN] Pattern not found. Game may have been updated.")
        return False
    if len(matches) > 1:
        print(f"  [WARN] {len(matches)} matches found; patching only the first.")

    offset = matches[0] + PATCH_OFFSET
    print(f"  Pattern found at file 0x{matches[0]:X}; patching byte at 0x{offset:X}: "
          f"0x{ORIGINAL_BYTE:02X} → 0x{PATCHED_BYTE:02X}")

    backup_dll(dll_path, bytes(data))
    apply_patch(data, offset, bytes([PATCHED_BYTE]))
    write_dll(dll_path, data)
    return True


def main():
    game_root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    check_version_warn(game_root)

    dll_path = os.path.join(game_root, "Cities2_Data", "Plugins", "x86_64",
                            "cohtml_Unity3DPlugin.dll")
    if not os.path.exists(dll_path):
        sys.exit(f"ERROR: not found: {dll_path}")

    print(f"Patching A: {dll_path}")
    if patch_dll(dll_path, game_root):
        print("  Done.")
    else:
        print("  No changes.")


if __name__ == "__main__":
    main()
