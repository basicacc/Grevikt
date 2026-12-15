import os
import shutil
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, StrictUndefined, Undefined

TEMPLATE_DIR = Path(__file__).parent.parent.parent / "templates"
_DEFAULT_OUTPUT_DIR = Path(__file__).parent.parent.parent / "output"
OUTPUT_DIR   = _DEFAULT_OUTPUT_DIR  # kept for backward compat; handlers call get_output_dir()
ICON_DIR     = Path(__file__).parent.parent.parent / "icons"
DONOR_DIR    = Path(__file__).parent.parent.parent / "donors"
TROJAN_DIR   = Path(__file__).parent.parent.parent / "trojans"
APK_DONOR_DIR = Path(__file__).parent.parent.parent / "apk_donors"
OLLVM_DIR    = Path(__file__).parent.parent.parent / "toolchains" / "ollvm-mingw"
COVIRT_DIR   = Path(__file__).parent.parent.parent / "toolchains" / "covirt"
OBFUS_DIR    = Path(__file__).parent.parent.parent / "toolchains" / "llvm-obfus"

def get_output_dir() -> Path:
    """Return the live build output path (reads server_config cache, falls back to default)."""
    try:
        from .. import server_config as _sc
        d = _sc.get("output_dir", "")
        if d:
            p = Path(d)
            p.mkdir(parents=True, exist_ok=True)
            return p
    except Exception:
        pass
    return _DEFAULT_OUTPUT_DIR

ICON_DIR.mkdir(exist_ok=True)
DONOR_DIR.mkdir(exist_ok=True)
TROJAN_DIR.mkdir(exist_ok=True)
APK_DONOR_DIR.mkdir(exist_ok=True)

# StrictUndefined makes a missing template key a loud build error instead of an
# empty string. Without it a template that reads config.c2_port when the key is
# absent renders `.c2_port = ,` and gcc reports a confusing syntax error three
# steps later. Set GREVIKT_ALLOW_UNDEFINED=1 only to debug an old build config.
STRICT_TEMPLATES = os.environ.get("GREVIKT_ALLOW_UNDEFINED") != "1"

jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    undefined=StrictUndefined if STRICT_TEMPLATES else Undefined,
    trim_blocks=True,
    lstrip_blocks=True,
)

# Module templates read per-module option keys (mod.exfil_method, mod.checks,
# mod.wallets, ...). The module catalogue has about 140 of them and older saved
# builds carry only a few, so a missing option must stay falsy here - that is how
# every module has always rendered. The strict env above still guards the core
# templates and the top-level build config, where an empty value breaks the C.
jinja_env_mod = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    undefined=Undefined,
    trim_blocks=True,
    lstrip_blocks=True,
)



def _xorstr(s: str, key: int = 0x5A) -> str:
    """XOR-encode a string at build time and return a C byte-array initialiser.
    Usage in templates:  {{ "some string" | xorstr(build_key) }}
    Produces:  {0xNN, 0xNN, ..., 0x00}  (null terminator included, also XOR'd)
    """
    b = s.encode("ascii") + b"\x00"
    xored = bytes(c ^ (int(key) & 0xFF) for c in b)
    return "{" + ", ".join(f"0x{c:02x}" for c in xored) + "}"


def _xorlen(s: str) -> int:
    """Return byte length including null terminator (for buffer sizing)."""
    return len(s.encode("ascii")) + 1


jinja_env.filters["xorstr"] = _xorstr
jinja_env.filters["xorlen"] = _xorlen
jinja_env_mod.filters["xorstr"] = _xorstr
jinja_env_mod.filters["xorlen"] = _xorlen


_WIN_LIBS = ["-lws2_32", "-lgdi32", "-liphlpapi", "-ladvapi32",
             "-luser32", "-lshell32", "-luuid",
             "-lcrypt32", "-lmpr", "-lbcrypt", "-lwlanapi",
             "-lwininet", "-lwbemuuid"]


def _find_ollvm_clang(arch: str = "x64") -> str | None:
    triple = "x86_64-w64-mingw32" if arch == "x64" else "i686-w64-mingw32"
    candidates = [
        OLLVM_DIR / "bin" / f"{triple}-clang",
        OLLVM_DIR / "bin" / "clang",
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    name = f"{triple}-clang"
    if shutil.which(name):
        return name
    return None


def _find_obfus_plugin() -> str | None:
    p = OBFUS_DIR / "build" / "obf_plugin.so"
    if p.exists():
        return str(p)
    return None


def _find_obfus_runtime(target_os: str = "linux") -> str | None:
    if target_os == "windows":
        p = OBFUS_DIR / "build" / "win64" / "libobf_runtime_win64.a"
    else:
        p = OBFUS_DIR / "build" / "libobf_runtime.a"
    if p.exists():
        return str(p)
    return None


def has_ollvm() -> bool:
    return _find_ollvm_clang("x64") is not None and _find_obfus_plugin() is not None


def get_obfus_plugin() -> str | None:
    return _find_obfus_plugin()


def _find_covirt_bin() -> str | None:
    p = COVIRT_DIR / "build" / "covirt"
    if p.exists():
        return str(p)
    if shutil.which("covirt"):
        return "covirt"
    return None


def has_covirt() -> bool:
    return _find_covirt_bin() is not None


def get_covirt_bin() -> str | None:
    return _find_covirt_bin()

_LINUX_LIBS = ["-lpthread", "-ldl", "-lrt", "-lutil"]

COMPILERS = {
    ("windows", "x64"): {
        "cc": "x86_64-w64-mingw32-gcc",
        "cxx": "x86_64-w64-mingw32-g++",
        "strip": "x86_64-w64-mingw32-strip",
        # _WIN32_WINNT=0x0601 (Win7+) required for STARTUPINFOEXA and other Vista+ types.
        # Ubuntu 22.04 mingw-w64 defaults to 0x502 (XP) which is too old.
        "defines": ["-D_WIN32", "-DWIN32", "-D_WIN64", "-D_WIN32_WINNT=0x0601", "-DWINVER=0x0601"],
        "libs": list(_WIN_LIBS),
        "ext": ".exe",
        "dll_ext": ".dll",
    },
    ("windows", "x86"): {
        "cc": "i686-w64-mingw32-gcc",
        "cxx": "i686-w64-mingw32-g++",
        "strip": "i686-w64-mingw32-strip",
        "defines": ["-D_WIN32", "-DWIN32", "-D_WIN32_WINNT=0x0601", "-DWINVER=0x0601"],
        "libs": list(_WIN_LIBS),
        "ext": ".exe",
        "dll_ext": ".dll",
    },
    ("linux", "x64"): {
        "cc": "gcc",
        "cxx": "g++",
        "strip": "strip",
        "objcopy": "objcopy",
        "defines": ["-D__linux__", "-D_GNU_SOURCE"],
        "libs": list(_LINUX_LIBS),
        "ext": "",
        "dll_ext": ".so",
    },
    ("linux", "x86"): {
        "cc": "gcc",
        "cxx": "g++",
        "strip": "strip",
        "objcopy": "objcopy",
        "defines": ["-D__linux__", "-D_GNU_SOURCE", "-m32"],
        "libs": list(_LINUX_LIBS) + ["-m32"],
        "ext": "",
        "dll_ext": ".so",
    },
    ("linux", "aarch64"): {
        "cc": "aarch64-linux-gnu-gcc",
        "cxx": "aarch64-linux-gnu-g++",
        "strip": "aarch64-linux-gnu-strip",
        "objcopy": "aarch64-linux-gnu-objcopy",
        "defines": ["-D__linux__", "-D_GNU_SOURCE"],
        "libs": list(_LINUX_LIBS),
        "ext": "",
        "dll_ext": ".so",
    },
    ("linux", "armhf"): {
        "cc": "arm-linux-gnueabihf-gcc",
        "cxx": "arm-linux-gnueabihf-g++",
        "strip": "arm-linux-gnueabihf-strip",
        "objcopy": "arm-linux-gnueabihf-objcopy",
        "defines": ["-D__linux__", "-D_GNU_SOURCE"],
        "libs": list(_LINUX_LIBS),
        "ext": "",
        "dll_ext": ".so",
    },
}

# musl-libc cross compilers — static-friendly, no glibc dependency.
# Probe at runtime; fall back to glibc compiler if not installed.
_MUSL_CC = {
    "x64":    "x86_64-linux-musl-gcc",
    "x86":    "i686-linux-musl-gcc",
    "aarch64":"aarch64-linux-musl-gcc",
    "armhf":  "arm-linux-musleabihf-gcc",
}
_MUSL_STRIP = {
    "x64":    "x86_64-linux-musl-strip",
    "x86":    "i686-linux-musl-strip",
    "aarch64":"aarch64-linux-musl-strip",
    "armhf":  "arm-linux-musleabihf-strip",
}
_MUSL_OBJCOPY = {
    "x64":    "x86_64-linux-musl-objcopy",
    "x86":    "i686-linux-musl-objcopy",
    "aarch64":"aarch64-linux-musl-objcopy",
    "armhf":  "arm-linux-musleabihf-objcopy",
}

def has_musl(arch: str = "x64") -> bool:
    return shutil.which(_MUSL_CC.get(arch, "")) is not None


# osxcross — cross-compiler for macOS (Mach-O) targets from Linux.
# Install: https://github.com/tpoechtrager/osxcross  → /opt/osxcross or ~/osxcross
def _find_osxcross_dir() -> Path:
    if "OSXCROSS_DIR" in os.environ:
        return Path(os.environ["OSXCROSS_DIR"])
    for candidate in ["/opt/osxcross", Path.home() / "osxcross"]:
        if (Path(candidate) / "bin").exists():
            return Path(candidate)
    return Path("/opt/osxcross")  # default even if absent

OSXCROSS_DIR = _find_osxcross_dir()

_OSXCROSS_DARWIN = "darwin25.1"  # macOS 26 SDK target triple suffix (from crazymax/osxcross image)

_OSXCROSS_CC = {
    "x64":   f"x86_64-apple-{_OSXCROSS_DARWIN}-clang",
    "arm64": f"aarch64-apple-{_OSXCROSS_DARWIN}-clang",
}
_OSXCROSS_LIPO = f"x86_64-apple-{_OSXCROSS_DARWIN}-lipo"
_OSXCROSS_LD = {
    "x64":   f"x86_64-apple-{_OSXCROSS_DARWIN}-ld",
    "arm64": f"aarch64-apple-{_OSXCROSS_DARWIN}-ld",
}
_OSXCROSS_STRIP = {
    "x64":   f"x86_64-apple-{_OSXCROSS_DARWIN}-strip",
    "arm64": f"aarch64-apple-{_OSXCROSS_DARWIN}-strip",
}
_OSXCROSS_CODESIGN = f"x86_64-apple-{_OSXCROSS_DARWIN}-codesign_allocate"


def has_osxcross(arch: str = "x64") -> bool:
    """True if the osxcross compiler for the given arch is on PATH."""
    # Check both PATH and OSXCROSS_DIR/bin explicitly
    bin_dir = OSXCROSS_DIR / "bin"
    cc = _OSXCROSS_CC.get(arch, _OSXCROSS_CC["x64"])
    return bool(shutil.which(cc) or (bin_dir / cc).exists())


def get_osxcross_compiler(arch: str = "x64") -> dict | None:
    """Return compiler info dict for osxcross, or None if not available."""
    cc_name = _OSXCROSS_CC.get(arch)
    if not cc_name:
        return None
    bin_dir = OSXCROSS_DIR / "bin"
    cc_path = shutil.which(cc_name) or (str(bin_dir / cc_name) if (bin_dir / cc_name).exists() else None)
    if not cc_path:
        return None
    strip_name = _OSXCROSS_STRIP.get(arch, cc_name.replace("clang", "strip"))
    strip_path = shutil.which(strip_name) or str(bin_dir / strip_name)
    lipo_path = shutil.which(_OSXCROSS_LIPO) or str(bin_dir / _OSXCROSS_LIPO)
    ld_name = _OSXCROSS_LD.get(arch, cc_name.replace("clang", "ld"))
    ld_path = shutil.which(ld_name) or str(bin_dir / ld_name)
    return {
        "cc":       cc_path,
        "ld":       ld_path,
        "strip":    strip_path,
        "lipo":     lipo_path,
        "bin_dir":  str(bin_dir),
        "arch":     arch,
    }

def get_musl_compiler(arch: str = "x64") -> dict | None:
    cc = _MUSL_CC.get(arch)
    if not cc or not shutil.which(cc):
        return None
    extra = ["-m32"] if arch == "x86" else []
    # musl-gcc uses -nostdinc, so /usr/include (which has linux/ kernel headers)
    # is not on the path. Use -idirafter so musl's own headers take priority
    # (plain -I would put glibc's stdio.h before musl's, causing type conflicts).
    kernel_inc = []
    for candidate in ["/usr/include"]:
        if Path(candidate).is_dir():
            kernel_inc = ["-idirafter", candidate]
            break
    return {
        "cc":      cc,
        "strip":   _MUSL_STRIP.get(arch, "strip"),
        "objcopy": _MUSL_OBJCOPY.get(arch, "objcopy"),
        "defines": ["-D__linux__", "-D_GNU_SOURCE"] + extra + kernel_inc,
        "libs":    list(_LINUX_LIBS) + extra,
        "ext":     "",
        "dll_ext": ".so",
    }

def _ollvm_sysroot_flags(arch: str = "x64") -> list[str]:
    """Return flags to use system clang with ollvm-mingw sysroot."""
    triple = "x86_64-w64-mingw32" if arch == "x64" else "i686-w64-mingw32"
    lld = OLLVM_DIR / "bin" / "ld.lld"
    resource_dir = OLLVM_DIR / "lib" / "clang" / "22"
    sysroot = OLLVM_DIR / triple
    mingw_lib = OLLVM_DIR / triple / "lib"
    mingw_lib2 = OLLVM_DIR / triple / "mingw" / "lib"
    rt_lib = resource_dir / "lib" / "windows"
    flags = [
        f"--target={triple}",
        f"--sysroot={sysroot}",
        f"-isystem", str(sysroot / "include"),
        f"-L{mingw_lib}",
        f"-L{mingw_lib2}",
        f"-L{rt_lib}",
        f"-fuse-ld={lld}",
        "-rtlib=compiler-rt",
        f"-resource-dir", str(resource_dir),
        # Disable AMX intrinsic feature macros so clang 22's amxtf32intrin.h
        # (which has a _tile1024i type-mismatch bug) never compiles its body.
        # Using -U flags instead of -mno-amx-* because the host clang may be a
        # custom build that doesn't recognise the target-specific -mno-amx flags.
        "-U__AMX_TF32__", "-U__AMX_INT8__", "-U__AMX_BF16__", "-U__AMX_FP16__",
    ]
    return flags

OLLVM_COMPILERS = {
    ("windows", "x64"): {
        "cc": "clang",
        "cxx": "clang++",
        "strip": "x86_64-w64-mingw32-strip",
        "sysroot_flags": _ollvm_sysroot_flags("x64"),
        "defines": ["-D_WIN32", "-DWIN32", "-D_WIN64"],
        "libs": list(_WIN_LIBS),
        "ext": ".exe",
        "dll_ext": ".dll",
    },
    ("windows", "x86"): {
        "cc": "clang",
        "cxx": "clang++",
        "strip": "i686-w64-mingw32-strip",
        "sysroot_flags": _ollvm_sysroot_flags("x86"),
        "defines": ["-D_WIN32", "-DWIN32"],
        "libs": list(_WIN_LIBS),
        "ext": ".exe",
        "dll_ext": ".dll",
    },
}
