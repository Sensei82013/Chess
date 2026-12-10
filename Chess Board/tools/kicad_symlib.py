"""Read symbols out of KiCad .kicad_sym libraries (plain Python, no pcbnew).

Used by the schematic generators: a schematic must embed a copy of every
library symbol it uses, and pin positions are needed to place labels.
"""
import os, re

STOCK = r"C:\Program Files\KiCad\9.0\share\kicad\symbols"


def _block(text, start):
    """Text of the bracketed block that opens at text[start] == '('. Respects strings."""
    depth, i, in_str = 0, start, False
    while i < len(text):
        ch = text[i]
        if in_str:
            if ch == "\\":
                i += 1
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1
    raise ValueError("unbalanced brackets")


_cache = {}


def _lib_text(path):
    if path not in _cache:
        with open(path, encoding="utf-8") as f:
            _cache[path] = f.read()
    return _cache[path]


def _raw(path, name):
    text = _lib_text(path)
    m = re.search(r'\n\t\(symbol "' + re.escape(name) + r'"\s', text)
    if not m:
        raise KeyError(f"{name} not in {path}")
    return _block(text, m.start() + 2)


def load(lib_id, project_lib=None):
    """Return (block, pins) for 'Lib:Name'.

    block: the symbol definition renamed to 'Lib:Name', ready for lib_symbols.
           Derived symbols ('extends') are flattened onto their parent.
    pins:  {number: (x, y, angle, name)} in library coordinates (y up).
    """
    lib, name = lib_id.split(":")
    path = project_lib if project_lib and lib == "ChessBoard" else os.path.join(STOCK, lib + ".kicad_sym")
    block = _raw(path, name)
    ext = re.search(r'\(extends "([^"]+)"\)', block)
    if ext:
        parent = _raw(path, ext.group(1))
        block = parent.replace(f'(symbol "{ext.group(1)}', f'(symbol "{name}')
    block = block.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)
    pins = {}
    for m in re.finditer(r'\(pin\s+\w+\s+\w+\s*\(at\s+([-\d.]+)\s+([-\d.]+)\s+(\d+)\)', block):
        pin = _block(block, m.start())
        nm = re.search(r'\(name\s+"([^"]*)"', pin).group(1)
        num = re.search(r'\(number\s+"([^"]*)"', pin).group(1)
        pins[num] = (float(m.group(1)), float(m.group(2)), int(m.group(3)), nm)
    return block, pins


if __name__ == "__main__":
    import sys
    for lib_id in sys.argv[1:]:
        _, pins = load(lib_id)
        print(lib_id)
        for num, (x, y, a, nm) in sorted(pins.items(), key=lambda kv: (kv[1][2], -kv[1][1], kv[1][0])):
            print(f"   {num:>4} {nm:<22} at {x:7.2f} {y:7.2f} ang {a}")
