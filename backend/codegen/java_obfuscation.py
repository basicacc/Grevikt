import random
import re
import secrets


def _rv():
    return f"_{secrets.token_hex(4)}"


# ---------------------------------------------------------------------------
# Java string encryption
# ---------------------------------------------------------------------------

def _java_encrypt_byte(b, key, str_id, pos):
    b ^= ((str_id * 31 + 17) ^ (str_id >> 3)) & 0xFF
    b = (b + str_id + pos) & 0xFF
    b ^= key[pos % len(key)]
    return b


def encrypt_java_string(plaintext: str, key: bytes, str_id: int) -> bytes:
    plain_bytes = plaintext.encode("utf-8")
    return bytes(
        _java_encrypt_byte(b, key, str_id, i) for i, b in enumerate(plain_bytes)
    )


def _java_byte_array(data: bytes) -> str:
    elems = ", ".join(f"(byte)0x{b:02x}" for b in data)
    return f"new byte[]{{{elems}}}"


def _java_unescape(s: str) -> str:
    out = []
    i = 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            c = s[i + 1]
            if c == "n":
                out.append("\n"); i += 2
            elif c == "r":
                out.append("\r"); i += 2
            elif c == "t":
                out.append("\t"); i += 2
            elif c == "\\":
                out.append("\\"); i += 2
            elif c == '"':
                out.append('"'); i += 2
            elif c == "'":
                out.append("'"); i += 2
            elif c == "0":
                out.append("\0"); i += 2
            elif c == "b":
                out.append("\b"); i += 2
            elif c == "f":
                out.append("\f"); i += 2
            elif c == "u" and i + 5 < len(s):
                try:
                    cp = int(s[i + 2 : i + 6], 16)
                    out.append(chr(cp)); i += 6
                except ValueError:
                    out.append("\\"); i += 1
            else:
                out.append("\\"); i += 1
        else:
            out.append(s[i]); i += 1
    return "".join(out)


_JAVA_STR_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')


def _skip_java_line(line: str) -> bool:
    s = line.strip()
    if s.startswith("package "):
        return True
    if s.startswith("import "):
        return True
    if s.startswith("@"):
        return True
    if s.startswith("//"):
        return True
    if s.startswith("/*") or s.startswith("* ") or s.startswith("*/"):
        return True
    if re.match(r'\s*case\s+"', line):
        return True
    return False


def generate_decryptor_class(package: str, class_name: str, key: bytes) -> str:
    key_elems = ", ".join(f"(byte)0x{b:02x}" for b in key)
    key_mask = secrets.token_bytes(len(key))
    key_masked = bytes(a ^ b for a, b in zip(key_mask, key))
    ka = ", ".join(f"(byte)0x{b:02x}" for b in key_mask)
    kb = ", ".join(f"(byte)0x{b:02x}" for b in key_masked)

    return f"""package {package};

public class {class_name} {{
    private static final byte[] a = new byte[]{{{ka}}};
    private static final byte[] b = new byte[]{{{kb}}};

    public static String d(byte[] e, int id) {{
        byte[] k = new byte[a.length];
        for (int i = 0; i < a.length; i++) k[i] = (byte)(a[i] ^ b[i]);
        byte[] o = new byte[e.length];
        for (int i = 0; i < e.length; i++) {{
            int v = e[i] & 0xFF;
            v ^= k[i % k.length] & 0xFF;
            v = (v - id - i) & 0xFF;
            v ^= ((id * 31 + 17) ^ (id >> 3)) & 0xFF;
            o[i] = (byte) v;
        }}
        return new String(o, java.nio.charset.StandardCharsets.UTF_8);
    }}
}}
"""


def encrypt_java_source(source: str, key: bytes, decryptor: str,
                        start_id: int = 0,
                        import_fqcn: str = "") -> tuple[str, int]:
    lines = source.split("\n")
    str_id = start_id
    replacements = []

    in_block_comment = False
    for line_idx, line in enumerate(lines):
        stripped = line.strip()
        if in_block_comment:
            if "*/" in stripped:
                in_block_comment = False
            continue
        if "/*" in stripped and "*/" not in stripped:
            in_block_comment = True
            continue

        if _skip_java_line(line):
            continue

        for m in _JAVA_STR_RE.finditer(line):
            literal = m.group(1)
            if len(literal) < 2:
                continue
            plain = _java_unescape(literal)
            if not plain:
                continue
            enc = encrypt_java_string(plain, key, str_id)
            replacements.append((line_idx, m.start(), m.end(), str_id, enc))
            str_id += 1

    if not replacements:
        return source, str_id

    by_line: dict[int, list] = {}
    for line_idx, cs, ce, sid, enc in replacements:
        by_line.setdefault(line_idx, []).append((cs, ce, sid, enc))

    new_lines = list(lines)
    for line_idx in sorted(by_line.keys()):
        items = sorted(by_line[line_idx], key=lambda x: x[0], reverse=True)
        line = new_lines[line_idx]
        for cs, ce, sid, enc in items:
            arr = _java_byte_array(enc)
            line = line[:cs] + f"{decryptor}.d({arr},{sid})" + line[ce:]
        new_lines[line_idx] = line

    if import_fqcn and f"import {import_fqcn};" not in source:
        import_line = f"import {import_fqcn};"
        last_import = -1
        for idx, ln in enumerate(new_lines):
            if ln.strip().startswith("import "):
                last_import = idx
        if last_import >= 0:
            new_lines.insert(last_import + 1, import_line)

    return "\n".join(new_lines), str_id


# ---------------------------------------------------------------------------
# Java junk code
# ---------------------------------------------------------------------------

def _junk_opaque_method() -> tuple[str, str]:
    name = _rv()
    a = random.randint(10, 200)
    b = random.randint(1, 50)
    imp = random.randint(90000, 9999999)
    lim = random.randint(50, 300)
    mul = random.randint(2, 7)
    sub = random.randint(1, 5)

    method = (
        f"    private static int {name}(int p) {{\n"
        f"        int v = p * p - (p - {b}) * (p + {b});\n"
        f"        if (v == {imp}) return -1;\n"
        f"        int acc = 0;\n"
        f"        for (int i = 0; i < {lim}; i++) acc += i * {mul} - {sub};\n"
        f"        return acc ^ v;\n"
        f"    }}"
    )
    return name, method


def _junk_hash_method() -> tuple[str, str]:
    name = _rv()
    seed = random.randint(1000, 99999)
    shift1 = random.randint(3, 7)
    shift2 = random.randint(11, 17)
    shift3 = random.randint(5, 9)

    method = (
        f"    private static long {name}(long x) {{\n"
        f"        x = ((x >> {shift1}) ^ x) * 0x{random.randint(0x100000, 0xFFFFFF):06x}L;\n"
        f"        x = ((x >> {shift2}) ^ x) * 0x{random.randint(0x100000, 0xFFFFFF):06x}L;\n"
        f"        x = (x >> {shift3}) ^ x;\n"
        f"        return x ^ {seed}L;\n"
        f"    }}"
    )
    return name, method


def _junk_bitwise_method() -> tuple[str, str]:
    name = _rv()
    k1 = random.randint(0x1000, 0xFFFF)
    k2 = random.randint(0x1000, 0xFFFF)
    rounds = random.randint(3, 8)

    method = (
        f"    private static int {name}(int a, int b) {{\n"
        f"        int r = a ^ 0x{k1:04x};\n"
        f"        for (int i = 0; i < {rounds}; i++) {{\n"
        f"            r = (r << 1) | (r >>> 31);\n"
        f"            r ^= b + i * 0x{k2:04x};\n"
        f"        }}\n"
        f"        return r;\n"
        f"    }}"
    )
    return name, method


def _junk_array_method() -> tuple[str, str]:
    name = _rv()
    size = random.randint(8, 32)
    fill = random.randint(0, 255)
    imp = random.randint(900000, 9999999)

    method = (
        f"    private static int {name}(int seed) {{\n"
        f"        byte[] buf = new byte[{size}];\n"
        f"        for (int i = 0; i < buf.length; i++) buf[i] = (byte)((seed + i) ^ 0x{fill:02x});\n"
        f"        int h = 0;\n"
        f"        for (byte b : buf) h = h * 31 + (b & 0xFF);\n"
        f"        if (h == {imp}) return -1;\n"
        f"        return h;\n"
        f"    }}"
    )
    return name, method


def _junk_fields() -> str:
    fields = []
    for _ in range(random.randint(2, 5)):
        name = _rv()
        val = random.randint(0, 0x7FFFFFFF)
        fields.append(f"    private static int {name} = 0x{val:08x};")
    return "\n".join(fields)


def generate_java_junk(count: int = 5) -> dict:
    generators = [_junk_opaque_method, _junk_hash_method,
                  _junk_bitwise_method, _junk_array_method]
    _PARAM_COUNTS = {_junk_bitwise_method: 2}
    methods = []
    entries = []
    for _ in range(count):
        gen = random.choice(generators)
        name, method = gen()
        methods.append(method)
        entries.append((name, _PARAM_COUNTS.get(gen, 1)))

    dead_calls = []
    for name, nparams in entries:
        args = ", ".join(["0"] * nparams)
        dead_calls.append(f"        if (System.nanoTime() < 0) {name}({args});")

    return {
        "fields": _junk_fields(),
        "methods": "\n\n".join(methods),
        "dead_calls": dead_calls,
    }


def insert_junk_into_java(source: str, junk: dict) -> str:
    lines = source.split("\n")
    new_lines = []
    class_opened = False
    fields_inserted = False
    calls_inserted = False
    brace_depth = 0

    for line in lines:
        new_lines.append(line)
        stripped = line.strip()

        if not class_opened and re.match(r"public\s+class\s+", stripped):
            class_opened = True

        if class_opened and "{" in stripped and not fields_inserted:
            new_lines.append(junk["fields"])
            fields_inserted = True

        brace_depth += stripped.count("{") - stripped.count("}")

        if (class_opened and not calls_inserted
                and re.match(r"(public|private|protected|static).*\(.*\)\s*\{", stripped)
                and "class " not in stripped
                and stripped.count("{") > stripped.count("}")):
            for dc in junk["dead_calls"]:
                new_lines.append(dc)
            calls_inserted = True

    last_brace = None
    for i in range(len(new_lines) - 1, -1, -1):
        if new_lines[i].strip() == "}":
            last_brace = i
            break

    if last_brace is not None:
        new_lines.insert(last_brace, "\n" + junk["methods"] + "\n")

    return "\n".join(new_lines)


# ---------------------------------------------------------------------------
# CmdDispatch switch → if-else conversion
# ---------------------------------------------------------------------------

_SWITCH_BLOCK_RE = re.compile(
    r'(\s*)switch\s*\(\s*(\w+)\s*\)\s*\{', re.MULTILINE
)


def convert_switch_to_ifelse(source: str, key: bytes, decryptor: str,
                              start_id: int) -> tuple[str, int]:
    str_id = start_id
    lines = source.split("\n")
    result = []
    i = 0

    while i < len(lines):
        line = lines[i]
        m = re.match(r'(\s*)switch\s*\(\s*(\w+)\s*\)\s*\{', line)
        if not m:
            result.append(line)
            i += 1
            continue

        indent = m.group(1)
        var = m.group(2)

        i += 1
        # Each entry: (case_str, body_lines, had_outer_brace)
        cases = []
        current_case = None
        current_body = []
        current_had_brace = False
        depth = 1

        while i < len(lines) and depth > 0:
            cline = lines[i].strip()
            depth += cline.count("{") - cline.count("}")

            if depth <= 0:
                if current_case is not None:
                    cases.append((current_case, list(current_body), current_had_brace))
                    current_case = None
                i += 1
                break

            case_m = re.match(r'case\s+"([^"]+)":', cline)
            case_m2 = re.match(r'case\s+"([^"]+)":\s*case\s+"([^"]+)":', cline)

            if case_m2:
                if current_case is not None:
                    cases.append((current_case, list(current_body), current_had_brace))
                cases.append((case_m2.group(1), [], False))
                current_case = case_m2.group(2)
                rest = cline[cline.index(":", cline.index(":", ) + 1) + 1:].strip()
                current_had_brace = (rest == "{")
                current_body = [rest] if rest and not current_had_brace else []
            elif case_m:
                if current_case is not None:
                    cases.append((current_case, list(current_body), current_had_brace))
                current_case = case_m.group(1)
                rest = cline[cline.index(":") + 1:].strip()
                current_had_brace = (rest == "{")
                current_body = [rest] if rest and not current_had_brace else []
            elif cline.startswith("default:"):
                if current_case is not None:
                    cases.append((current_case, list(current_body), current_had_brace))
                current_case = "__default__"
                rest = cline[cline.index(":") + 1:].strip()
                current_had_brace = (rest == "{")
                current_body = [rest] if rest and not current_had_brace else []
            else:
                if cline and cline != "break;":
                    current_body.append(lines[i])

            i += 1

        if current_case is not None:
            cases.append((current_case, list(current_body), current_had_brace))

        first = True
        for case_str, body, had_brace in cases:
            # Remove the case block's own wrapping } if case used `case "x": { }` form.
            # Only the LAST standalone } in the body is the wrapper — all others are
            # from nested if/try/etc blocks and must be kept.
            if had_brace:
                last_brace = next(
                    (k for k in range(len(body) - 1, -1, -1) if body[k].strip() == "}"),
                    None,
                )
                body_clean = [b for k, b in enumerate(body) if b.strip() and k != last_brace]
            else:
                body_clean = [b for b in body if b.strip()]

            if case_str == "__default__":
                if body_clean:
                    result.append(f"{indent}}} else {{")
                    for bl in body_clean:
                        result.append(bl)
                    result.append(f"{indent}}}")
            else:
                enc = encrypt_java_string(case_str, key, str_id)
                arr = _java_byte_array(enc)
                cond = f'{var}.equals({decryptor}.d({arr},{str_id}))'
                str_id += 1

                kw = "if" if first else "} else if"
                result.append(f"{indent}{kw} ({cond}) {{")
                for bl in body_clean:
                    result.append(bl)
                first = False

        if cases:
            if not any(c[0] == "__default__" for c in cases):
                result.append(f"{indent}}}")

    return "\n".join(result), str_id


# ---------------------------------------------------------------------------
# Control flow obfuscation
# ---------------------------------------------------------------------------

def _opaque_true() -> str:
    a = random.randint(2, 20)
    return f"(({a} * {a} - {a*a}) == 0)"


def _opaque_false() -> str:
    a = random.randint(2, 20)
    b = a * a + random.randint(1, 10)
    return f"(({a} * {a}) == {b})"


def insert_opaque_predicates(source: str) -> str:
    lines = source.split("\n")
    new_lines = []
    in_method = False
    brace_depth = 0
    paren_depth = 0
    insertions = 0
    prev_stripped = ""

    for idx, line in enumerate(lines):
        stripped = line.strip()

        if re.match(r"(public|private|protected|static).*\(.*\)\s*\{", stripped) \
                and "class " not in stripped:
            in_method = True
            brace_depth = 0
            paren_depth = 0

        if in_method:
            brace_depth += stripped.count("{") - stripped.count("}")
            if brace_depth <= 0:
                in_method = False
                paren_depth = 0

        # Track unmatched parens to detect continuation lines
        paren_before = paren_depth
        paren_depth += stripped.count("(") - stripped.count(")")
        if paren_depth < 0:
            paren_depth = 0

        new_lines.append(line)

        # Skip if this line is a continuation (paren open from prior line),
        # starts with . (method-chain), a binary/logical operator prefix,
        # or the previous line ended with , (array/arg list continuation)
        _CONT_OPS = (".", "||", "&&", "==", "!=", ">=", "<=", "+ ", "- ", "? ", ": ")
        _PREV_TRAIL = (",", "+", "-", "||", "&&", "?", ":", "|", "&", "->")
        is_continuation = (paren_before > 0
                           or any(stripped.startswith(p) for p in _CONT_OPS)
                           or any(prev_stripped.endswith(t) for t in _PREV_TRAIL))
        prev_stripped = stripped
        next_stripped = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
        if in_method and brace_depth > 0 and stripped.endswith(";") \
                and not is_continuation \
                and not next_stripped.startswith("else") \
                and not stripped.startswith("//") \
                and not stripped.startswith("return") \
                and not stripped.startswith("break") \
                and not stripped.startswith("continue") \
                and not stripped.startswith("throw") \
                and not stripped.startswith("case ") \
                and random.random() < 0.15 \
                and insertions < 12:
            indent = line[:len(line) - len(line.lstrip())]
            v = _rv()
            new_lines.append(f"{indent}if ({_opaque_false()}) {{ int {v} = 1 / 0; }}")
            insertions += 1

    return "\n".join(new_lines)


def insert_exception_flow(source: str) -> str:
    lines = source.split("\n")
    new_lines = []
    in_method = False
    brace_depth = 0
    paren_depth = 0
    wrapped = False
    prev_stripped = ""

    for line in lines:
        stripped = line.strip()

        if re.match(r"(public|private|protected|static).*\(.*\)\s*\{", stripped) \
                and "class " not in stripped \
                and "interface " not in stripped:
            in_method = True
            brace_depth = 0
            paren_depth = 0
            wrapped = False

        if in_method:
            brace_depth += stripped.count("{") - stripped.count("}")
            if brace_depth <= 0:
                in_method = False
                paren_depth = 0

        paren_before = paren_depth
        paren_depth += stripped.count("(") - stripped.count(")")
        if paren_depth < 0:
            paren_depth = 0

        # Skip continuation lines (open paren from previous line), method-chain lines,
        # lines starting with a binary/logical operator, or prev line ended with ,
        _CONT_OPS = (".", "||", "&&", "==", "!=", ">=", "<=", "+ ", "- ", "? ", ": ")
        _PREV_TRAIL = (",", "+", "-", "||", "&&", "?", ":", "|", "&", "->")
        is_continuation = (paren_before > 0
                           or any(stripped.startswith(p) for p in _CONT_OPS)
                           or any(prev_stripped.endswith(t) for t in _PREV_TRAIL))
        prev_stripped = stripped
        is_var_decl = bool(re.match(r'(?:final\s+)?\w[\w<>\[\].]*\s+\w+\s*[=;]', stripped))
        if in_method and brace_depth == 1 and not wrapped \
                and stripped.endswith(";") \
                and not is_continuation \
                and not is_var_decl \
                and not stripped.startswith("}") \
                and not stripped.startswith("if ") \
                and not stripped.startswith("return") \
                and not stripped.startswith("super") \
                and random.random() < 0.2:
            indent = line[:len(line) - len(line.lstrip())]
            ex_name = _rv()
            new_lines.append(f"{indent}try {{")
            new_lines.append(line)
            new_lines.append(f"{indent}}} catch (RuntimeException {ex_name}) {{ throw {ex_name}; }}")
            wrapped = True
            continue

        new_lines.append(line)

    return "\n".join(new_lines)


def obfuscate_control_flow(source: str) -> str:
    source = insert_opaque_predicates(source)
    source = insert_exception_flow(source)
    return source
