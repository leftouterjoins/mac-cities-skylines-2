#!/usr/bin/env python3
"""
Patches Colossal.IO.AssetDatabase.dll — two fixes in one script.

Patch C — skip .priority File.Exists check
  Under Wine, File.Exists() returns wrong results for files that don't exist
  inside game content directories, causing FileNotFoundException during asset
  population.  We make the brfalse that guards the .priority-file block always
  branch by replacing the 5-byte 'call File::Exists' with 'pop; ldc.i4.0; nop×3'.

  IL before (in FileSystemDataSource.PopulateFromDirectory):
      ldloc.s V_7              // push .priority path
      call File::Exists        // 28 XX XX XX XX — pop path, push bool
      brfalse IL_XXXX          // 39 XX XX XX XX — pop bool, branch if false
      ldloc.s V_7
      call File::ReadAllLines  // now unreachable

  IL after:
      ldloc.s V_7
      pop; ldc.i4.0; nop×3    // 26 16 00 00 00 — pop path, push 0 (false)
      brfalse IL_XXXX          // always branches

Patch F — bypass TryGetByValue DLC gate in RegisterContent
  After the DLC content list is built, RegisterContent iterates it and calls
  TryGetByValue on a DLC name map before registering each content directory.
  Because GetDlcAttributes fails for Game.ntl (PKCS7 padding bug, see Patch D),
  "Game" is absent from the map and TryGetByValue returns false, so Game content
  is never registered and the 'gameui' database is never found.

  We replace the brfalse (which would skip unrecognised DLC directories) with
  pop + nop×4, making execution always fall through to the IsDlcOwned check
  (which Patch E makes always return true).

  IL before (in <RegisterContent>d__0.MoveNext):
      ldloca.s 3               // 12 03 — out param for TryGetByValue
      callvirt TryGetByValue   // 6F XX XX XX XX — push bool (and set V_3)
      brfalse → skip           // 39 XX XX XX XX — skip if DLC not in map

  IL after:
      ldloca.s 3
      callvirt TryGetByValue   // unchanged — still sets V_3 if found
      pop; nop×4               // 26 00 00 00 00 — discard bool, fall through
"""

import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "lib"))
from cs2patch import (find_pattern, is_already_patched, backup_dll,
                      apply_patch, write_dll, check_version_warn)

# ---------------------------------------------------------------------------
# Patch C patterns
# ---------------------------------------------------------------------------
# Unpatched: call (28) + 4-byte token, then brfalse (39).
# Context anchors: ldstr .priority nearby backward, ldloc.s + call ReadAllLines forward.
# We match at the 'call File::Exists' position and check surrounding context.
C_EXPECTED = 1

def find_patch_c(data):
    matches = []
    for i in range(len(data) - 15):
        if data[i] != 0x28 or data[i + 5] != 0x39:
            continue
        # brfalse followed by ldloc.s + call
        if data[i + 10] != 0x11 or data[i + 12] != 0x28:
            continue
        # ldstr (.priority string) within 25 bytes before
        has_ldstr = any(data[i - b] == 0x72 for b in range(5, 25) if i - b >= 0)
        # call (Path::Combine or similar) within 10 bytes before
        has_call  = any(data[i - b] == 0x28 for b in range(1, 10)  if i - b >= 0)
        if has_ldstr and has_call:
            matches.append(i)
    return matches

def is_patch_c_applied(data):
    # After patch: pop (26) ldc.i4.0 (16) nop nop nop at original call site
    for i in range(len(data) - 10):
        if data[i:i+2] == b'\x26\x16' and data[i+5] == 0x39:
            return True
    return False

# ---------------------------------------------------------------------------
# Patch F patterns
# ---------------------------------------------------------------------------
# Unpatched: ldloca.s 3 (12 03) + callvirt any-token + 0A + brfalse (39)
# Patched:   same prefix + 26 (pop) 00 00 00 00

F_UNPATCHED = [0x12, 0x03, 0x6F, None, None, None, 0x0A, 0x39]
F_PATCHED   = [0x12, 0x03, 0x6F, None, None, None, 0x0A, 0x26]
F_EXPECTED  = 1
F_REPLACE_OFFSET = 7   # offset of the brfalse within the match
F_REPLACE_BYTES  = bytes([0x26, 0x00, 0x00, 0x00, 0x00])  # pop; nop×4


def patch_dll(dll_path: str) -> bool:
    with open(dll_path, "rb") as f:
        data = bytearray(f.read())

    changed = False

    # --- Patch C ---
    c_applied = is_patch_c_applied(data)
    if c_applied:
        print("  [C] Already patched (File.Exists → pop;ldc.i4.0) — skipping.")
    else:
        c_matches = find_patch_c(data)
        if not c_matches:
            print("  [C][WARN] .priority pattern not found. Game may have updated.")
        elif len(c_matches) != C_EXPECTED:
            print(f"  [C][WARN] Expected {C_EXPECTED} match, found {len(c_matches)}. Patching first.")

        if c_matches:
            pos = c_matches[0]
            print(f"  [C] Patching File.Exists at file 0x{pos:X}")
            backup_dll(dll_path, bytes(data))
            apply_patch(data, pos, bytes([0x26, 0x16, 0x00, 0x00, 0x00]))
            changed = True

    # --- Patch F ---
    f_applied = is_already_patched(data, F_PATCHED)
    if f_applied:
        print("  [F] Already patched (brfalse → pop;nop×4) — skipping.")
    else:
        f_matches = find_pattern(data, F_UNPATCHED)
        if not f_matches:
            print("  [F][WARN] TryGetByValue gate pattern not found. Game may have updated.")
        elif len(f_matches) != F_EXPECTED:
            print(f"  [F][WARN] Expected {F_EXPECTED} match, found {len(f_matches)}. Patching first.")

        if f_matches:
            pos = f_matches[0] + F_REPLACE_OFFSET
            print(f"  [F] Patching brfalse at file 0x{pos:X}")
            backup_dll(dll_path, bytes(data))
            apply_patch(data, pos, F_REPLACE_BYTES)
            changed = True

    if changed:
        write_dll(dll_path, data)
    return changed


def main():
    game_root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    check_version_warn(game_root)

    dll_path = os.path.join(game_root, "Cities2_Data", "Managed",
                            "Colossal.IO.AssetDatabase.dll")
    if not os.path.exists(dll_path):
        sys.exit(f"ERROR: not found: {dll_path}")

    print(f"Patching C+F: {dll_path}")
    if patch_dll(dll_path):
        print("  Done.")
    else:
        print("  No changes.")


if __name__ == "__main__":
    main()
