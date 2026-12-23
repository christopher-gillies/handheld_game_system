"""Small helpers for writing KiCad 9 schematics from Python: s-expressions,
symbols from KiCad's libraries, placement, and wiring geometry.
Used by pcb/generate_schematic.py and pcb/sim/generate_sim_schematic.py.
"""
import copy
import re

SYMLIB = "/usr/share/kicad/symbols/"
G = 2.54

# ------------------------------------------------------- s-expressions ---
class Q(str):
    """A quoted string."""


def parse(text):
    toks = re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+', text)
    stack = [[]]
    for t in toks:
        if t == "(":
            stack.append([])
        elif t == ")":
            done = stack.pop()
            stack[-1].append(done)
        elif t.startswith('"'):
            stack[-1].append(Q(re.sub(r'\\(.)', lambda m: "\n" if m.group(1) == "n" else m.group(1), t[1:-1])))
        else:
            stack[-1].append(t)
    return stack[0][0]


def fmt(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def dump(x, depth=0):
    if isinstance(x, Q):
        return '"' + x.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(x, (int, float)):
        return fmt(x)
    if isinstance(x, str):
        return x
    if not any(isinstance(c, list) for c in x):
        return "(" + " ".join(dump(c) for c in x) + ")"
    out = "(" + " ".join(dump(c) for c in x if not isinstance(c, list))
    for c in x:
        if isinstance(c, list):
            out += "\n" + "\t" * (depth + 1) + dump(c, depth + 1)
    return out + "\n" + "\t" * depth + ")"


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


# ------------------------------------------------------------- symbols ---
_libs = {}


def lib_symbol(lib_id):
    """Load a symbol from KiCad's libraries, flattened (no `extends`)."""
    lib, name = lib_id.split(":")
    if lib not in _libs:
        with open(SYMLIB + lib + ".kicad_sym") as f:
            _libs[lib] = parse(f.read())
    sym = copy.deepcopy(next(s for s in find(_libs[lib], "symbol") if s[1] == name))
    ext = find(sym, "extends")
    if ext:
        base = lib_symbol(lib + ":" + ext[0][1])
        props = {p[1]: p for p in find(sym, "property")}
        flat = [c for c in base if not (isinstance(c, list) and c[0] == "property")]
        base_props = [props.pop(p[1], p) for p in find(base, "property")]
        flat = flat[:2] + base_props + list(props.values()) + flat[2:]
        for sub in find(flat, "symbol"):
            sub[1] = Q(name + sub[1][sub[1].index("_", len(ext[0][1])):])
        sym = flat
    sym[1] = Q(lib_id)
    return sym


def pins_of(sym):
    out = []
    for sub in find(sym, "symbol"):
        for p in find(sub, "pin"):
            at = find(p, "at")[0]
            out.append({"x": float(at[1]), "y": float(at[2]),
                        "name": find(p, "name")[0][1], "number": find(p, "number")[0][1]})
    return out


def place(dx, dy, rot, mirror):
    """Library offset (y up) -> sheet offset (y down) for a symbol turned
    `rot` degrees anticlockwise, then mirrored ('x': top-bottom,
    'y': left-right)."""
    x, y = dx, -dy
    for _ in range(rot // 90):
        x, y = y, -x
    if mirror == "y":
        x = -x
    elif mirror == "x":
        y = -y
    return x, y


def key(p):
    return (round(p[0], 2), round(p[1], 2))


def on_segment(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    if abs(x1 - x2) < 1e-6:
        return abs(x - x1) < 1e-6 and min(y1, y2) + 1e-6 < y < max(y1, y2) - 1e-6
    if abs(y1 - y2) < 1e-6:
        return abs(y - y1) < 1e-6 and min(x1, x2) + 1e-6 < x < max(x1, x2) - 1e-6
    raise ValueError(f"wire {a}-{b} is not horizontal or vertical")


def effects(size=1.27, justify=None, hide=False):
    e = ["effects", ["font", ["size", size, size]]]
    if justify and justify != "center":
        e.append(["justify"] + justify.split())
    if hide:
        e.append(["hide", "yes"])
    return e


def stroke(kind="default", width=0):
    return ["stroke", ["width", width], ["type", kind]]
