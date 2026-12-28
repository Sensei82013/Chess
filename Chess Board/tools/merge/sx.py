"""Minimal KiCad S-expression reader/writer (text-preserving enough for .kicad_pcb / .kicad_sch merges).

Node = list; first element is the head symbol (str); atoms are str (unquoted) or Q(str) (quoted).
"""
import re

class Q(str):
    """A quoted string atom."""
    __slots__ = ()

_TOK = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))')

def parse(text):
    stack, cur = [], []
    pos, n = 0, len(text)
    m = _TOK.match
    while True:
        mo = m(text, pos)
        if not mo:
            break
        pos = mo.end()
        o, c, qs, atom = mo.groups()
        if o:
            stack.append(cur)
            cur = []
        elif c:
            node = cur
            cur = stack.pop()
            cur.append(node)
        elif qs is not None:
            cur.append(Q(qs))
        else:
            cur.append(atom)
        if pos >= n:
            break
    assert not stack, "unbalanced"
    return cur[0] if len(cur) == 1 else cur

def fmt_atom(a):
    if isinstance(a, Q):
        return '"' + a + '"'
    return a

def dump(node, indent=0, out=None, inline_depth=None):
    """Pretty print in KiCad's style: tab-indented, a node on one line if it has no list children
    (or is short), else one child per line."""
    if out is None:
        out = []
        top = True
    else:
        top = False
    tab = "\t" * indent
    if isinstance(node, str):
        out.append(fmt_atom(node)); return out
    has_list = any(isinstance(c, list) for c in node)
    if not has_list:
        out.append("(" + " ".join(fmt_atom(c) for c in node) + ")")
        return out
    # head atoms on first line, children each on a line
    out.append("(")
    i = 0
    first = []
    while i < len(node) and not isinstance(node[i], list):
        first.append(fmt_atom(node[i])); i += 1
    out.append(" ".join(first))
    for c in node[i:]:
        out.append("\n" + tab + "\t")
        if isinstance(c, list):
            dump(c, indent + 1, out)
        else:
            out.append(fmt_atom(c))
    out.append("\n" + tab + ")")
    return out

def to_text(node):
    return "".join(dump(node)) + "\n"

def find(node, head):
    return [c for c in node if isinstance(c, list) and c and c[0] == head]

def find1(node, head):
    r = find(node, head)
    return r[0] if r else None
