#!/usr/bin/env python3
"""
Patches two PSI (Platform SDK Integration) DLLs — two fixes in one script.

Patch D — Colossal.PSI.Common.dll: make GetDlcAttributes failure non-fatal
  Game.ntl (the "Game" DLC attribute file) is AES-128-CBC encrypted and ends
  with a PKCS7 padding byte of 0x00.  Mono/Wine rejects this as invalid padding,
  throwing CryptographicException inside GetDlcAttributes.  The exception handler
  in the caller checks a boolean result and re-throws if false.  Changing a
  brfalse.s (0x2C) to br.s (0x2B) makes the handler always take the "continue"
  path, so the failure is logged but not propagated.

  IL before (in GetDlcAttributes caller, error-handler block):
      call DecryptFile    // 28 XX XX XX 0A
      brfalse.s +0x1D    // 2C 1D — jump to re-throw if decryption returned false
      ldsfld ...         // 7E ...

  IL after:
      call DecryptFile    // unchanged
      br.s +0x1D         // 2B 1D — always continue past re-throw

Patch E — Colossal.PSI.Steamworks.dll: IsDlcOwned always returns true
  Because GetDlcAttributes fails for Game.ntl, the "Game" DLC is never added
  to the ownership dictionary inside SteamworksPlatform.RemapDLCs.  So when
  RegisterContent calls IsDlcOwned("Game") to decide whether to register the
  Game content directory, it gets false → Game directory skipped → gameui
  database never registered → black screen.

  We replace the entire 40-byte IsDlcOwned method body with ldc.i4.1 (0x17)
  + ret (0x2A) + nop×38, making it unconditionally return true.

  Original method body (40 bytes, with token bytes wildcarded in pattern):
      ldc.i4.0           // 16  — default result = false
      stloc.0            // 0A
      ldarg.0            // 02
      call IsInitialized // 28 XX XX XX 06
      brfalse.s          // 2C 1C — if not initialised, return false
      ldarg.0            // 02
      ldfld dlcDict      // 7B XX XX XX 04
      ldarg.1            // 03  — dlcName
      ldloca.s 1         // 12 01
      callvirt TryGetVal // 6F XX XX XX 0A
      brfalse.s          // 2C 0C — if not in dict, return false
      ldloc.1            // 07  — the DLC's Steam AppId
      callvirt AppId     // 6F XX XX XX 06
      call IsDlcInstall  // 28 XX XX XX 0A
      stloc.0            // 0A
      ldloc.0            // 06
      ret                // 2A
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "lib"))
from cs2patch import (find_pattern, is_already_patched, backup_dll,
                      apply_patch, write_dll, check_version_warn, TESTED_BUILDID)

# ---------------------------------------------------------------------------
# Patch D — PSI.Common.dll  GetDlcAttributes brfalse.s → br.s
# ---------------------------------------------------------------------------
# Pattern anchors on: call (28) + MemberRef token (ends 0x0A) + brfalse.s (2C) + offset 1D + ldsfld (7E)
# Wildcards cover the 3 token bytes that change between game versions.
D_UNPATCHED = [0x28, None, None, None, 0x0A, 0x2C, 0x1D, 0x7E]
D_PATCHED   = [0x28, None, None, None, 0x0A, 0x2B, 0x1D, 0x7E]
D_PATCH_OFFSET = 5   # byte within the pattern to flip
D_EXPECTED  = 1

# Known-good file offset for buildid 23468665 — used only if pattern fails
D_FALLBACK_OFFSET  = 0x10C7
D_FALLBACK_BUILDID = TESTED_BUILDID

# ---------------------------------------------------------------------------
# Patch E — PSI.Steamworks.dll  IsDlcOwned → always true
# ---------------------------------------------------------------------------
# Full 40-byte method body with token bytes (3 bytes before table tag) wildcarded.
# Table tag bytes (last byte of token): 06=MethodDef, 04=Field, 0A=MemberRef
E_UNPATCHED = [
    0x16, 0x0A,                          # ldc.i4.0; stloc.0
    0x02, 0x28, None, None, None, 0x06,  # ldarg.0; call MethodDef[?]
    0x2C, 0x1C,                          # brfalse.s +28
    0x02, 0x7B, None, None, None, 0x04,  # ldarg.0; ldfld Field[?]
    0x03, 0x12, 0x01,                    # ldarg.1; ldloca.s 1
    0x6F, None, None, None, 0x0A,        # callvirt MemberRef[?] (TryGetValue)
    0x2C, 0x0C,                          # brfalse.s +12
    0x07, 0x6F, None, None, None, 0x06,  # ldloc.1; callvirt MethodDef[?] (AppId)
    0x28, None, None, None, 0x0A,        # call MemberRef[?] (BIsDlcInstalled)
    0x0A, 0x06, 0x2A,                    # stloc.0; ldloc.0; ret
]
E_PATCHED = [0x17, 0x2A]  # ldc.i4.1; ret — just check the first two bytes
E_PATCH_BYTES = bytes([0x17, 0x2A]) + b"\x00" * 38  # ldc.i4.1; ret; nop×38
E_EXPECTED = 1

E_FALLBACK_OFFSET  = 0x1690
E_FALLBACK_BUILDID = TESTED_BUILDID


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _do_fallback(dll_path: str, data: bytearray, offset: int,
                 patch_bytes: bytes, label: str, buildid: str | None) -> bool:
    if buildid != TESTED_BUILDID:
        print(f"  [{label}][ERROR] Pattern not found AND buildid {buildid!r} ≠ tested "
              f"{TESTED_BUILDID!r} — cannot safely use offset fallback. Skipping.")
        return False
    print(f"  [{label}][WARN] Pattern not found; using known offset 0x{offset:X} for "
          f"buildid {TESTED_BUILDID}.")
    backup_dll(dll_path, bytes(data))
    apply_patch(data, offset, patch_bytes)
    return True


# ---------------------------------------------------------------------------
# Patch D
# ---------------------------------------------------------------------------

def patch_d(dll_path: str, buildid: str | None) -> bool:
    with open(dll_path, "rb") as f:
        data = bytearray(f.read())

    if is_already_patched(data, D_PATCHED):
        print("  [D] Already patched (brfalse.s → br.s) — skipping.")
        return False

    matches = find_pattern(data, D_UNPATCHED)
    changed = False

    if not matches:
        changed = _do_fallback(dll_path, data, D_FALLBACK_OFFSET,
                               bytes([0x2B]), "D", buildid)
    else:
        if len(matches) != D_EXPECTED:
            print(f"  [D][WARN] Expected {D_EXPECTED} match, found {len(matches)}. Patching first.")
        pos = matches[0] + D_PATCH_OFFSET
        print(f"  [D] Pattern found at 0x{matches[0]:X}; patching 0x{pos:X}: 0x2C → 0x2B")
        backup_dll(dll_path, bytes(data))
        apply_patch(data, pos, bytes([0x2B]))
        changed = True

    if changed:
        write_dll(dll_path, data)
    return changed


# ---------------------------------------------------------------------------
# Patch E
# ---------------------------------------------------------------------------

def patch_e(dll_path: str, buildid: str | None) -> bool:
    with open(dll_path, "rb") as f:
        data = bytearray(f.read())

    # Detection: first two bytes of method body = 17 2A (ldc.i4.1; ret)
    # We look for E_PATCHED immediately after any fat method header nearby.
    # Simple: look for the 40-byte window with E_PATCHED at start.
    if is_already_patched(data, E_PATCHED):
        # Could have false positives — verify E_UNPATCHED is gone
        if not find_pattern(data, E_UNPATCHED):
            print("  [E] Already patched (IsDlcOwned → true) — skipping.")
            return False

    matches = find_pattern(data, E_UNPATCHED)
    changed = False

    if not matches:
        changed = _do_fallback(dll_path, data, E_FALLBACK_OFFSET,
                               E_PATCH_BYTES, "E", buildid)
    else:
        if len(matches) != E_EXPECTED:
            print(f"  [E][WARN] Expected {E_EXPECTED} match, found {len(matches)}. Patching first.")
        pos = matches[0]
        print(f"  [E] Pattern found at file 0x{pos:X}; overwriting IsDlcOwned with ldc.i4.1;ret")
        backup_dll(dll_path, bytes(data))
        apply_patch(data, pos, E_PATCH_BYTES)
        changed = True

    if changed:
        write_dll(dll_path, data)
    return changed


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    game_root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    buildid = check_version_warn(game_root)

    managed = os.path.join(game_root, "Cities2_Data", "Managed")

    psi_common    = os.path.join(managed, "Colossal.PSI.Common.dll")
    psi_steamworks = os.path.join(managed, "Colossal.PSI.Steamworks.dll")

    for path in (psi_common, psi_steamworks):
        if not os.path.exists(path):
            sys.exit(f"ERROR: not found: {path}")

    print(f"Patching D: {psi_common}")
    if patch_d(psi_common, buildid):
        print("  Done.")
    else:
        print("  No changes.")

    print(f"\nPatching E: {psi_steamworks}")
    if patch_e(psi_steamworks, buildid):
        print("  Done.")
    else:
        print("  No changes.")


if __name__ == "__main__":
    main()
