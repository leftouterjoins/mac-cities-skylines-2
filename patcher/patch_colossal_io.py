#!/usr/bin/env python3
"""
Patch B — Colossal.IO.dll: remove FindNextFile Win32 error-check crash.

Under Wine on macOS, Marshal.GetLastWin32Error() returns junk values after
FindNextFile, causing the game to throw an exception on startup.

Pattern patched (two occurrences, one per iterator method):
    call Marshal::GetLastWin32Error()   // 28 ?? ?? ?? ??
    stloc / stloc.s <var>
    ldloc / ldloc.s <var>
    ldc.i4.s 18                         // 1F 12
    beq.s   <target>                    // 2E XX  ← target offset kept
    ldloc / ldloc.s <var>
    ldnull                              // 14
    ldstr   "path"                      // 72 ?? ?? ?? ??
    call GetExceptionFromWin32Error     // 28 ?? ?? ?? ??
    throw                               // 7A

Replaced with:
    br.s <same target>                  // 2B XX
    nop  × remaining bytes              // 00 00 … 00
"""

import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "lib"))
from cs2patch import (find_pattern, backup_dll, apply_patch,
                      write_dll, check_version_warn)

EXPECTED_MATCHES = 2


def find_error_check_patterns(data: bytes | bytearray) -> list[dict]:
    """Find all call+throw error-check blocks to patch."""
    matches = []
    for i in range(len(data) - 3):
        # Anchor: ldc.i4.s 18 followed immediately by beq.s
        if data[i] != 0x1F or data[i + 1] != 0x12 or data[i + 2] != 0x2E:
            continue

        # Scan backwards for the 'call' that starts the block
        call_start = None
        for back in range(1, 20):
            if i - back >= 0 and data[i - back] == 0x28:
                call_start = i - back
                break
        if call_start is None:
            continue

        # Scan forward for 'throw'
        throw_pos = None
        for fwd in range(3, 35):
            if i + fwd < len(data) and data[i + fwd] == 0x7A:
                throw_pos = i + fwd
                break
        if throw_pos is None:
            continue

        beq_pos    = i + 2
        beq_offset = data[beq_pos + 1]                          # unsigned byte
        beq_target = beq_pos + 2 + struct.unpack("b", bytes([beq_offset]))[0]
        br_s_offset = beq_target - (call_start + 2)

        if not (0 <= br_s_offset <= 127):
            continue

        matches.append({
            "call_start":   call_start,
            "throw_pos":    throw_pos,
            "br_s_offset":  br_s_offset,
            "original":     bytes(data[call_start: throw_pos + 1]),
        })

    return matches


def is_patched(data: bytes | bytearray) -> bool:
    return find_error_check_patterns(data) == []


def patch_dll(dll_path: str) -> bool:
    with open(dll_path, "rb") as f:
        data = bytearray(f.read())

    if is_patched(data):
        print("  Already patched — skipping.")
        return False

    matches = find_error_check_patterns(data)
    if not matches:
        print("  [WARN] No error-check patterns found. Game may have updated.")
        return False
    if len(matches) != EXPECTED_MATCHES:
        print(f"  [WARN] Expected {EXPECTED_MATCHES} patterns, found {len(matches)}. Continuing.")

    backup_dll(dll_path, bytes(data))

    for idx, m in enumerate(matches):
        start = m["call_start"]
        end   = m["throw_pos"] + 1
        patch = bytes([0x2B, m["br_s_offset"]]) + b"\x00" * (end - start - 2)
        print(f"  Pattern {idx + 1}: patching {end - start} bytes at file 0x{start:X}")
        apply_patch(data, start, patch)

    write_dll(dll_path, data)
    return True


def main():
    game_root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    check_version_warn(game_root)

    dll_path = os.path.join(game_root, "Cities2_Data", "Managed", "Colossal.IO.dll")
    if not os.path.exists(dll_path):
        sys.exit(f"ERROR: not found: {dll_path}")

    print(f"Patching B: {dll_path}")
    if patch_dll(dll_path):
        print("  Done.")
    else:
        print("  No changes.")


if __name__ == "__main__":
    main()
