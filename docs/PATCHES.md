# Patch Reference

Technical detail for each patch applied by this patcher.  See also the root
cause analysis in [README.md](../README.md).

---

## Patch A — cohtml_Unity3DPlugin.dll: UI render crash

**DLL:** `Cities2_Data/Plugins/x86_64/cohtml_Unity3DPlugin.dll`  
**Type:** Native x86-64 binary (not managed .NET)  
**Fix:** Flip one conditional jump byte: `0x84` (je) → `0x85` (jne)

### Root cause

Cohtml's IAllocator initialisation contains a branch that selects between two
memory allocation strategies.  Under Wine on macOS, the CPU feature detection
returns a different result than on Windows, causing the wrong branch to be
taken, which leads to a crash before the main menu renders.

### Byte pattern

```
CC 40 ?? 48 ?? ?? ?? 80 ?? ?? ?? 48 ?? ?? 0F [84→85]
                                              ^^^
                              byte +15: je (0x84) → jne (0x85)
```

`??` = wildcard.  Credit: [manolz1/cities2-gptk-fix](https://github.com/manolz1/cities2-gptk-fix).

---

## Patch B — Colossal.IO.dll: FindNextFile Win32 error crash

**DLL:** `Cities2_Data/Managed/Colossal.IO.dll`  
**Type:** Managed .NET (CIL)  
**Fix:** Replace `call Marshal::GetLastWin32Error … throw` with `br.s <same target> + nop`

### Root cause

`EnumerateFileSystemIterator` and `EnumerateFileSystemIteratorRecursive` call
`FindNextFile` to scan directories, then call `Marshal.GetLastWin32Error()` to
check whether the iteration ended cleanly.  Under Wine, `GetLastWin32Error()`
returns unpredictable values after `FindNextFile`, causing the code to mistake
a normal end-of-directory for an error and throw, crashing on startup.

### Pattern (occurs twice, one per iterator method)

```il
call  Marshal::GetLastWin32Error  // 28 ?? ?? ?? ??
stloc / stloc.s <var>
ldloc / ldloc.s <var>
ldc.i4.s 18                       // 1F 12
beq.s   <target>                  // 2E XX  ← target kept
ldloc / ldloc.s <var>
ldnull                            // 14
ldstr   "path"                    // 72 ?? ?? ?? ??
call    GetExceptionFromWin32Error // 28 ?? ?? ?? ??
throw                             // 7A
```

Replaced with `br.s <target>` + `nop` padding.

---

## Patch C — Colossal.IO.AssetDatabase.dll: .priority FileNotFound

**DLL:** `Cities2_Data/Managed/Colossal.IO.AssetDatabase.dll`  
**Type:** Managed .NET (CIL) — method `FileSystemDataSource.PopulateFromDirectory`  
**Fix:** Replace `call File::Exists` (5 bytes) with `pop; ldc.i4.0; nop; nop; nop`

### Root cause

`PopulateFromDirectory` calls `File.Exists(path + "/.priority")` to check
whether a `.priority` file exists before reading it.  Under Wine, `File.Exists`
returns `true` for paths that do not actually exist, so the game then opens the
file and gets `FileNotFoundException`.

Replacing the call with `pop` (discard the path) + `ldc.i4.0` (push false)
causes the subsequent `brfalse` to always skip the `.priority` block.

### Pattern (1 match expected)

```il
ldloc.s V_7          // path argument already on stack
call File::Exists    // 28 ?? ?? ?? ?? ← replaced
brfalse IL_skip      // 39 ?? ?? ?? ??  (unchanged)
ldloc.s V_7
call File::ReadAllLines  // now unreachable
```

After patch: `call File::Exists` → `26 16 00 00 00` (pop; ldc.i4.0; nop×3).

---

## Patch D — Colossal.PSI.Common.dll: GetDlcAttributes non-fatal

**DLL:** `Cities2_Data/Managed/Colossal.PSI.Common.dll`  
**Type:** Managed .NET (CIL) — caller of `DlcHelper.GetDlcAttributes`  
**Fix:** `brfalse.s` (0x2C) → `br.s` (0x2B) at the error-check branch

### Root cause

`Game.ntl` is AES-128-CBC encrypted and its plaintext ends with the PKCS7
padding byte `0x00`.  Mono/Wine's `AesCryptoServiceProvider` rejects `0x00` as
an invalid PKCS7 padding byte ("Invalid length 0"), throwing
`CryptographicException`.  The caller catches this but re-throws if a boolean
success flag is false.  Changing `brfalse.s` to `br.s` makes the caller always
take the "continue" path, logging the error but not propagating it.

This means the "Game" DLC attributes cannot be read, which is why the game
shows a "Corrupted Content: Game" warning dialog.  Patches E and F compensate
for the downstream consequences.

### Pattern (1 match expected)

```il
call DecryptFile    // 28 ?? ?? ?? 0A  ← call MemberRef (wildcard token)
brfalse.s +0x1D    // 2C 1D           ← changed: 2C → 2B
ldsfld ...         // 7E ...
```

Full pattern: `[0x28, ?, ?, ?, 0x0A, 0x2C, 0x1D, 0x7E]`.  Fallback offset for
buildid 23468665: `0x10C7` in `Colossal.PSI.Common.dll`.

---

## Patch E — Colossal.PSI.Steamworks.dll: IsDlcOwned always true

**DLL:** `Cities2_Data/Managed/Colossal.PSI.Steamworks.dll`  
**Type:** Managed .NET (CIL) — method `SteamworksPlatform.IsDlcOwned`  
**Fix:** Replace the entire 40-byte method body with `ldc.i4.1` (0x17) + `ret` (0x2A) + nop×38

### Root cause

`SteamworksPlatform.RemapDLCs` calls `GetDlcAttributes` for each DLC during
initialisation.  Because Patch D makes the Game.ntl failure non-fatal, the
function returns `null` for the "Game" DLC, and "Game" is never added to the
internal ownership dictionary.

When `RegisterContent` later calls `IsDlcOwned("Game")`, it performs a
dictionary lookup that fails (Game not in dict) and returns `false`, so the
Game content directory is skipped and the `gameui` database is never registered.

Making `IsDlcOwned` unconditionally return `true` restores content registration.

### Pattern (40 bytes, token bytes wildcarded with `?`)

```
16 0A 02 28 ?? ?? ?? 06 2C 1C 02 7B ?? ?? ?? 04
03 12 01 6F ?? ?? ?? 0A 2C 0C 07 6F ?? ?? ?? 06
28 ?? ?? ?? 0A 0A 06 2A
```

Overwritten with: `17 2A` + 38 × `00`.  Fallback offset for buildid 23468665:
`0x1690` in `Colossal.PSI.Steamworks.dll`.

---

## Patch F — Colossal.IO.AssetDatabase.dll: TryGetByValue DLC gate bypass

**DLL:** `Cities2_Data/Managed/Colossal.IO.AssetDatabase.dll`  
**Type:** Managed .NET (CIL) — method `<RegisterContent>d__0.MoveNext`  
**Fix:** `brfalse` (0x39 + 4-byte offset) → `pop; nop×4` (0x26 + 4 × 0x00)

### Root cause

`RegisterContent`'s async state machine iterates the content directory list
from `ContentHelper.ListContent`.  For each entry it calls
`TryGetByValue(directoryId)` on a DLC-names map built during `RemapDLCs`.
Because "Game" was excluded from that map (Patch D side-effect), the lookup
returns `false` and the subsequent `brfalse` skips the `IsDlcOwned` call and
the `RegisterDatabase` call — so Game content is never registered regardless of
Patch E.

Replacing `brfalse` with `pop` discards the lookup result and falls through to
the `IsDlcOwned` check (which Patch E makes always return `true`), so
`RegisterDatabase` is called for every content directory.

### Pattern (1 match expected)

```il
ldloca.s 3              // 12 03  — out param for TryGetByValue
callvirt TryGetByValue  // 6F ?? ?? ?? 0A  — any MemberRef token
brfalse → skip          // 39 ?? ?? ?? ??  ← replaced
```

Pattern: `[0x12, 0x03, 0x6F, ?, ?, ?, 0x0A, 0x39]`.  Patch replaces the 5
bytes starting at offset +7 with `26 00 00 00 00`.

---

## Minimum patch set

> **Status: under investigation.** The table below reflects our current
> analysis.  Empirical testing (reverting patches individually and retesting)
> is in progress.

| Patch | Likely essential? | Notes |
|-------|-------------------|-------|
| A (cohtml) | **Unknown** | May be required on some CrossOver/GPTK versions to prevent a pre-menu crash. Test first. |
| B (FindNextFile) | **Yes** | Game crashes on startup directory scan without this. |
| C (.priority) | **Yes** | `FileNotFoundException` inside `PopulateFromDirectory` without this. |
| D (GetDlcAttributes) | **Yes** | Required for E/F to matter; Game.ntl decryption always fails. |
| E (IsDlcOwned) | **Yes** | Required together with F — `IsDlcOwned("Game")` returns false without it. |
| F (TryGetByValue gate) | **Yes** | Required together with E — gate is hit before `IsDlcOwned`. |

Patches D, E, and F form a chain: each is individually insufficient; all three
are required together to get the Game content directory registered and the
`gameui` database loaded.

*Update this table once empirical minimum-set testing is complete.*
