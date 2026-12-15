---
tags: [grevikt, build-pipeline, pe, windows]
---

# pe_utils.py — PE File Utilities

`backend/codegen/pe_utils.py` provides pure-Python PE parsing and manipulation — no third-party PE library required for core functions. Used during post-compilation to make Windows implants harder to fingerprint.

---

## Constants

### `KNOWN_DLLS`

Set of ~50 well-known Windows system DLL names (lowercase). Used by `analyze_pe_imports` to flag non-system DLLs as sideload candidates.

---

## Functions

### `analyze_pe_imports(pe_path) → list[dict]`

Parses the PE import directory and returns a list of imported DLL entries:

```python
{
    "dll": "example.dll",
    "functions": ["FunctionA", "FunctionB", "Ordinal_1"],
    "sideloadable": True   # True if dll not in KNOWN_DLLS
}
```

Implementation: pure struct parsing (no pefile dependency). Handles both PE32 (`0x10B`) and PE32+ (`0x20B`) magic. Walks IMAGE_IMPORT_DESCRIPTOR entries, resolves name RVAs to file offsets, reads ILT entries for by-name and by-ordinal imports.

Called from build routes when analyzing a donor EXE for DLL sideload opportunities.

---

### `_extract_signature(donor_path) → bytes | None`

Extracts the Authenticode signature (certificate table entry) from a PE file. Returns the raw bytes of the security directory entry, or `None` if not present or on error.

Reads `IMAGE_DIRECTORY_ENTRY_SECURITY` (index 4) from the optional header data directory. Both PE32 and PE32+ layouts are handled.

---

### `_transplant_signature(target_path, sig_data)`

Appends a previously-extracted Authenticode signature to a compiled implant. Steps:

1. Reads target PE into a `bytearray`
2. Pads to 8-byte alignment
3. Appends `sig_data` at end of file
4. Updates `IMAGE_DIRECTORY_ENTRY_SECURITY` RVA + size to point at appended cert
5. Zeroes the checksum field (offset `oh_offset + 64`) since it's now invalid
6. Writes back

The transplanted cert will show as "signed" in Explorer but will fail strict verification — enough to pass basic AV signatures that only check for the presence of a cert.

---

### `_zero_pe_timestamp(pe_path)`

Zeroes the `TimeDateStamp` field in the COFF header (at `pe_offset + 8`). Removes build-time reproducibility fingerprint. Called on every Windows output after compilation.

---

### `_inject_rich_header(pe_path)`

Injects a fake Rich header into the PE's DOS stub area to mimic a VS2022-compiled binary. Steps:

1. Reads existing PE structure to determine where headers end and sections start
2. Builds a fake DOS header + 64-byte DOS stub code
3. Generates random-count comp-id entries using real VS2022 build numbers (`30818`, `31332`, `31937`, `32019`, `32217`, `32502`, `32620`)
4. Computes the XOR checksum per the Rich header spec (DanS magic ^ checksum, rol32 over header bytes + comp-id/count pairs)
5. Writes the Rich block at offset `0x80` and shifts the PE header to follow it

Used to make GCC-compiled implants look like MSVC output to tools that fingerprint Rich headers.

---

### `_strip_buildid_section(pe_path)`

Renames the `.buildid` section to `.rsrc` in the section table. GCC embeds a build ID in `.buildid`; this hides it from tools scanning for GCC-origin binaries.

---

### `_patch_debug_directory(pe_path)`

Zeroes out `IMAGE_DIRECTORY_ENTRY_DEBUG` (RVA + size) in the optional header data directories. Removes any debug directory pointer that could reveal the PDB path or build environment.

---

### `_extract_pe_resources(pe_path, out_dir) → dict`

Extracts resources from a donor PE for the disguise / sideload workflow:

```python
{
    "icon_path": Path | None,
    "version_info": {
        "CompanyName": "...",
        "FileDescription": "...",
        "_file_version_quad": "1,0,0,0",
        ...
    }
}
```

Uses `pefile` library for version info strings (`FileInfo.StringTable`), and `wrestool` + `icotool` CLI tools for icon extraction. Falls back gracefully if either dependency is missing.

---

## See Also

- [[compiler]] — calls `_extract_signature`, `_zero_pe_timestamp`, `_transplant_signature`
- [[crypter]] — calls `_inject_rich_header`, `_strip_buildid_section`, `_patch_debug_directory`
- [[overview]] — post-compilation hardening steps
