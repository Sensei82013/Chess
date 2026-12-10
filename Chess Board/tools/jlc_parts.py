"""LCSC numbers for BOM lines whose footprints carry no LCSC field (table: jlc_parts.json, next to this file).

    import jlc_parts
    lcsc, info = jlc_parts.lookup("10n", "C_0402_1005Metric")    # ("C15195", {...}) or ("", None)

Used by fab_tiles.py and fab_nfc_test.py. A footprint's own LCSC field always wins; this only fills blanks.
Add a line to the JSON when a new value/footprint pair turns up blank (see its "_about" for the rules).
"""
import json, os

_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jlc_parts.json")
_TABLE = None


def table():
    global _TABLE
    if _TABLE is None:
        d = json.load(open(_PATH, encoding="utf-8"))
        _TABLE = {(p["value"], p["footprint"]): p for p in d["parts"]}
        _TABLE["_checked"] = d.get("checked", "")
    return _TABLE


def lookup(value, footprint):
    p = table().get((value, footprint))
    return (p["lcsc"], p) if p else ("", None)


def checked():
    return table()["_checked"]
