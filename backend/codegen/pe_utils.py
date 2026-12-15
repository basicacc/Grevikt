import shutil
import struct
import subprocess
from pathlib import Path


KNOWN_DLLS = {
    "kernel32.dll", "kernelbase.dll", "ntdll.dll",
    "user32.dll", "gdi32.dll", "advapi32.dll", "shell32.dll",
    "ole32.dll", "oleaut32.dll", "combase.dll", "comctl32.dll",
    "msvcrt.dll", "ucrtbase.dll", "rpcrt4.dll", "sechost.dll",
    "bcrypt.dll", "ws2_32.dll", "crypt32.dll",
    "setupapi.dll", "cfgmgr32.dll", "powrprof.dll", "shlwapi.dll",
    "msctf.dll", "imm32.dll", "clbcatq.dll", "nsi.dll",
    "comdlg32.dll", "normaliz.dll", "psapi.dll", "wldap32.dll",
    "imagehlp.dll", "difxapi.dll", "msasn1.dll", "netapi32.dll",
    "winhttp.dll", "wintrust.dll", "wtsapi32.dll", "version.dll",
    "msvcp_win.dll", "win32u.dll", "gdi32full.dll",
    "api-ms-win-crt-runtime-l1-1-0.dll", "vcruntime140.dll",
    "msvcp140.dll", "vcruntime140_1.dll", "concrt140.dll",
    "ucrtbased.dll", "vcruntime140d.dll",
    "iphlpapi.dll", "mpr.dll", "winmm.dll", "urlmon.dll",
    "dbghelp.dll", "dbgcore.dll", "profapi.dll", "uxtheme.dll",
    "propsys.dll", "dwmapi.dll", "dnsapi.dll", "netutils.dll",
}


def analyze_pe_imports(pe_path: Path) -> list[dict]:
    try:
        data = pe_path.read_bytes()
    except Exception:
        return []

    if len(data) < 0x40 or data[:2] != b"MZ":
        return []
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]

    if len(data) < pe_offset + 4 or data[pe_offset:pe_offset + 4] != b"PE\0\0":
        return []

    coff_offset = pe_offset + 4
    num_sections = struct.unpack_from("<H", data, coff_offset + 2)[0]
    oh_size = struct.unpack_from("<H", data, coff_offset + 16)[0]
    oh_offset = coff_offset + 20

    if len(data) < oh_offset + 2:
        return []
    magic = struct.unpack_from("<H", data, oh_offset)[0]

    if magic == 0x20B:  # PE32+
        num_rva_offset = oh_offset + 108
        import_dir_offset = oh_offset + 120
    elif magic == 0x10B:  # PE32
        num_rva_offset = oh_offset + 92
        import_dir_offset = oh_offset + 104
    else:
        return []

    if len(data) < num_rva_offset + 4:
        return []
    num_rva = struct.unpack_from("<I", data, num_rva_offset)[0]
    if num_rva < 2:
        return []

    if len(data) < import_dir_offset + 8:
        return []
    import_rva = struct.unpack_from("<I", data, import_dir_offset)[0]
    import_size = struct.unpack_from("<I", data, import_dir_offset + 4)[0]
    if import_rva == 0 or import_size == 0:
        return []

    sections_offset = oh_offset + oh_size
    sections = []
    for i in range(num_sections):
        sec_off = sections_offset + i * 40
        if len(data) < sec_off + 40:
            break
        vsize = struct.unpack_from("<I", data, sec_off + 8)[0]
        vrva = struct.unpack_from("<I", data, sec_off + 12)[0]
        raw_size = struct.unpack_from("<I", data, sec_off + 16)[0]
        raw_ptr = struct.unpack_from("<I", data, sec_off + 20)[0]
        sections.append((vrva, vsize, raw_ptr, raw_size))

    def rva_to_offset(rva):
        for vrva, vsize, raw_ptr, raw_size in sections:
            if vrva <= rva < vrva + max(vsize, raw_size):
                return rva - vrva + raw_ptr
        return None

    import_file_offset = rva_to_offset(import_rva)
    if import_file_offset is None:
        return []

    is_pe64 = (magic == 0x20B)
    results = []
    idx = 0

    while True:
        desc_off = import_file_offset + idx * 20
        if len(data) < desc_off + 20:
            break

        ilt_rva = struct.unpack_from("<I", data, desc_off)[0]
        iat_rva = struct.unpack_from("<I", data, desc_off + 16)[0]
        name_rva = struct.unpack_from("<I", data, desc_off + 12)[0]
        if name_rva == 0 and ilt_rva == 0 and iat_rva == 0:
            break

        idx += 1

        name_off = rva_to_offset(name_rva)
        if name_off is None:
            continue
        dll_name = b""
        pos = name_off
        while pos < len(data) and data[pos] != 0 and len(dll_name) < 256:
            dll_name += bytes([data[pos]])
            pos += 1
        dll_name = dll_name.decode("ascii", errors="replace")

        functions = []
        lookup_rva = ilt_rva if ilt_rva else iat_rva
        if lookup_rva == 0:
            continue
        ilt_off = rva_to_offset(lookup_rva)
        if ilt_off is None:
            continue

        entry_size = 8 if is_pe64 else 4
        ordinal_flag = (1 << 63) if is_pe64 else (1 << 31)
        func_idx = 0

        while True:
            entry_off = ilt_off + func_idx * entry_size
            if len(data) < entry_off + entry_size:
                break

            if is_pe64:
                entry_val = struct.unpack_from("<Q", data, entry_off)[0]
            else:
                entry_val = struct.unpack_from("<I", data, entry_off)[0]

            if entry_val == 0:
                break
            func_idx += 1

            if entry_val & ordinal_flag:
                ordinal = entry_val & 0xFFFF
                functions.append(f"Ordinal_{ordinal}")
                continue

            hint_rva = entry_val & 0x7FFFFFFF
            hint_off = rva_to_offset(hint_rva)
            if hint_off is None:
                continue
            fname_off = hint_off + 2
            fname = b""
            pos = fname_off
            while pos < len(data) and data[pos] != 0 and len(fname) < 512:
                fname += bytes([data[pos]])
                pos += 1
            fname_str = fname.decode("ascii", errors="replace")
            if fname_str:
                functions.append(fname_str)

        sideloadable = dll_name.lower() not in KNOWN_DLLS
        results.append({
            "dll": dll_name,
            "functions": functions,
            "sideloadable": sideloadable,
        })

    return results


def _extract_signature(donor_path: Path) -> bytes | None:
    try:
        data = donor_path.read_bytes()
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_offset:pe_offset+4] != b"PE\0\0":
            return None
        oh_offset = pe_offset + 24
        magic = struct.unpack_from("<H", data, oh_offset)[0]
        if magic == 0x20B:
            cert_dir_offset = oh_offset + 144
        elif magic == 0x10B:
            cert_dir_offset = oh_offset + 128
        else:
            return None
        cert_rva = struct.unpack_from("<I", data, cert_dir_offset)[0]
        cert_size = struct.unpack_from("<I", data, cert_dir_offset + 4)[0]
        if cert_rva == 0 or cert_size == 0:
            return None
        return bytes(data[cert_rva:cert_rva + cert_size])
    except Exception:
        return None


def _transplant_signature(target_path: Path, sig_data: bytes):
    try:
        data = bytearray(target_path.read_bytes())
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        oh_offset = pe_offset + 24
        magic = struct.unpack_from("<H", data, oh_offset)[0]
        if magic == 0x20B:
            cert_dir_offset = oh_offset + 144
        elif magic == 0x10B:
            cert_dir_offset = oh_offset + 128
        else:
            return
        while len(data) % 8 != 0:
            data.append(0)
        cert_offset = len(data)
        data.extend(sig_data)
        struct.pack_into("<I", data, cert_dir_offset, cert_offset)
        struct.pack_into("<I", data, cert_dir_offset + 4, len(sig_data))
        struct.pack_into("<I", data, oh_offset + 64, 0)
        target_path.write_bytes(bytes(data))
    except Exception:
        pass


def _zero_pe_timestamp(pe_path: Path):
    try:
        data = bytearray(pe_path.read_bytes())
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        struct.pack_into("<I", data, pe_offset + 8, 0)
        pe_path.write_bytes(bytes(data))
    except Exception:
        pass


def _rol32(val, bits):
    bits = bits % 32
    return ((val << bits) | (val >> (32 - bits))) & 0xFFFFFFFF


def _inject_rich_header(pe_path: Path):
    try:
        data = bytearray(pe_path.read_bytes())
    except Exception:
        return
    if len(data) < 0x80 or data[:2] != b"MZ":
        return

    old_pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if old_pe_offset + 24 > len(data):
        return

    num_sec = struct.unpack_from("<H", data, old_pe_offset + 6)[0]
    oh_size = struct.unpack_from("<H", data, old_pe_offset + 20)[0]
    sec_table_start = old_pe_offset + 24 + oh_size
    pe_headers_end = sec_table_start + num_sec * 40

    first_raw = None
    for i in range(num_sec):
        ptr_raw = struct.unpack_from("<I", data, sec_table_start + i * 40 + 20)[0]
        if ptr_raw > 0 and (first_raw is None or ptr_raw < first_raw):
            first_raw = ptr_raw
    if first_raw is None or first_raw < pe_headers_end:
        return

    import random as _rng

    _VS2022_BUILDS = [30818, 31332, 31937, 32019, 32217, 32502, 32620]
    build = _rng.choice(_VS2022_BUILDS)

    entries = [
        ((1 << 16) | 0, _rng.randint(120, 220)),
        ((260 << 16) | build, _rng.randint(20, 60)),
        ((259 << 16) | build, _rng.randint(1, 5)),
        ((261 << 16) | build, _rng.randint(5, 20)),
        ((258 << 16) | build, 1),
        ((262 << 16) | build, _rng.randint(3, 12)),
    ]

    dos_stub_code = (
        b"\x0e\x1f\xba\x0e\x00\xb4\x09\xcd\x21\xb8\x01\x4c\xcd\x21"
        b"This program cannot be run in DOS mode.\r\r\n$"
    )
    rich_start = 0x80
    dans_magic = 0x536E6144
    rich_data_size = 16 + len(entries) * 8 + 8
    new_pe_offset = (rich_start + rich_data_size + 15) & ~15
    pe_headers = bytes(data[old_pe_offset:pe_headers_end])

    if new_pe_offset + len(pe_headers) > first_raw:
        return

    dos_hdr = bytearray(0x40)
    dos_hdr[0:2] = b"MZ"
    dos_hdr[2:4] = struct.pack("<H", 0x0090)
    dos_hdr[4:6] = struct.pack("<H", 3)
    dos_hdr[8:10] = struct.pack("<H", 4)
    dos_hdr[0x0A:0x0C] = struct.pack("<H", 0xFFFF)
    dos_hdr[0x10:0x14] = struct.pack("<I", 0xB8)
    dos_hdr[0x18:0x1C] = struct.pack("<I", 0x40)
    struct.pack_into("<I", dos_hdr, 0x3C, new_pe_offset)

    header_area = bytearray(first_raw)
    header_area[0:0x40] = dos_hdr
    header_area[0x40:0x40 + len(dos_stub_code)] = dos_stub_code

    checksum = rich_start
    for i in range(rich_start):
        if 0x3C <= i < 0x40:
            continue
        checksum = (checksum + _rol32(header_area[i], i)) & 0xFFFFFFFF
    for comp_id, count in entries:
        checksum = (checksum + _rol32(comp_id, count % 32)) & 0xFFFFFFFF

    rich_block = bytearray()
    rich_block += struct.pack("<I", dans_magic ^ checksum)
    rich_block += struct.pack("<I", checksum) * 3
    for comp_id, count in entries:
        rich_block += struct.pack("<I", comp_id ^ checksum)
        rich_block += struct.pack("<I", count ^ checksum)
    rich_block += b"Rich"
    rich_block += struct.pack("<I", checksum)

    header_area[rich_start:rich_start + len(rich_block)] = rich_block
    header_area[new_pe_offset:new_pe_offset + len(pe_headers)] = pe_headers

    new_data = bytes(header_area) + bytes(data[first_raw:])
    pe_path.write_bytes(new_data)


def _strip_buildid_section(pe_path: Path):
    try:
        data = bytearray(pe_path.read_bytes())
    except Exception:
        return
    if len(data) < 0x80 or data[:2] != b"MZ":
        return

    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if pe_offset + 6 > len(data):
        return

    num_sec = struct.unpack_from("<H", data, pe_offset + 6)[0]
    oh_size = struct.unpack_from("<H", data, pe_offset + 20)[0]
    sec_start = pe_offset + 24 + oh_size

    for i in range(num_sec):
        off = sec_start + i * 40
        if off + 40 > len(data):
            break
        name = data[off:off + 8]
        if name.rstrip(b"\x00") == b".buildid":
            data[off:off + 8] = b".rsrc\x00\x00\x00"
            break

    pe_path.write_bytes(bytes(data))


def _patch_debug_directory(pe_path: Path):
    try:
        data = bytearray(pe_path.read_bytes())
    except Exception:
        return
    if len(data) < 0x80 or data[:2] != b"MZ":
        return

    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    magic = struct.unpack_from("<H", data, pe_offset + 24)[0]
    if magic == 0x20B:
        debug_dir_off = pe_offset + 24 + 160
    elif magic == 0x10B:
        debug_dir_off = pe_offset + 24 + 144
    else:
        return

    if debug_dir_off + 8 > len(data):
        return

    struct.pack_into("<I", data, debug_dir_off, 0)
    struct.pack_into("<I", data, debug_dir_off + 4, 0)

    pe_path.write_bytes(bytes(data))


def _extract_pe_resources(pe_path: Path, out_dir: Path) -> dict:
    result = {"icon_path": None, "version_info": {}}

    try:
        import pefile
        pe = pefile.PE(str(pe_path), fast_load=True)
        pe.parse_data_directories(directories=[
            pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_RESOURCE']
        ])
        if hasattr(pe, 'FileInfo'):
            for fi_list in pe.FileInfo:
                for fi in fi_list:
                    if hasattr(fi, 'StringTable'):
                        for st in fi.StringTable:
                            for key, val in st.entries.items():
                                k = key.decode('utf-8', errors='replace') if isinstance(key, bytes) else str(key)
                                v = val.decode('utf-8', errors='replace') if isinstance(val, bytes) else str(val)
                                result["version_info"][k] = v
        if hasattr(pe, 'VS_FIXEDFILEINFO') and pe.VS_FIXEDFILEINFO:
            ffi = pe.VS_FIXEDFILEINFO[0]
            result["version_info"].setdefault("_file_version_quad",
                f"{ffi.FileVersionMS >> 16},{ffi.FileVersionMS & 0xFFFF},"
                f"{ffi.FileVersionLS >> 16},{ffi.FileVersionLS & 0xFFFF}")
            result["version_info"].setdefault("_product_version_quad",
                f"{ffi.ProductVersionMS >> 16},{ffi.ProductVersionMS & 0xFFFF},"
                f"{ffi.ProductVersionLS >> 16},{ffi.ProductVersionLS & 0xFFFF}")
        pe.close()
    except Exception:
        pass

    ico_path = out_dir / "extracted.ico"
    try:
        r = subprocess.run(
            ["wrestool", "-x", "-t", "14", str(pe_path)],
            capture_output=True, timeout=30)
        if r.returncode == 0 and r.stdout:
            raw_icon = out_dir / "raw_icon.ico"
            raw_icon.write_bytes(r.stdout)
            subprocess.run(
                ["icotool", "-x", "-o", str(out_dir), str(raw_icon)],
                capture_output=True, timeout=30)
            if raw_icon.stat().st_size > 0:
                shutil.copy2(raw_icon, ico_path)
                result["icon_path"] = ico_path
    except Exception:
        pass

    if not result["icon_path"]:
        try:
            r = subprocess.run(
                ["wrestool", "-x", "--type=group_icon", "-n", "1", str(pe_path)],
                capture_output=True, timeout=30)
            if r.returncode == 0 and r.stdout and len(r.stdout) > 10:
                ico_path.write_bytes(r.stdout)
                result["icon_path"] = ico_path
        except Exception:
            pass

    return result
