"""Write a colour onto every solid of a STEP file (FreeCAD without its GUI exports none).

    from step_colours import export_coloured
    export_coloured([("body", shape, (r, g, b)), ...], "out.step")

Used by the part-model builders (make_led_model.py, make_speaker_model.py; same
recipe as the SRP4020TA model): FreeCAD exports one solid per object, then each
MANIFOLD_SOLID_BREP gets a STYLED_ITEM, all collected in one
MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION. KiCad's 3D viewer and
renders read these colours.
"""
import re


def export_coloured(parts, out):
    import FreeCAD as App
    import Import
    doc = App.newDocument("model")
    objs = []
    for name, shp, _ in parts:
        o = doc.addObject("Part::Feature", name)
        o.Shape = shp
        objs.append(o)
    doc.recompute()
    Import.export(objs, out)
    s = open(out, encoding="utf-8").read()
    solids = re.findall(r"#(\d+)\s*=\s*MANIFOLD_SOLID_BREP\(", s)
    ctx = re.search(r"#(\d+)\s*=\s*\(\s*GEOMETRIC_REPRESENTATION_CONTEXT", s)
    assert len(solids) == len(parts), (len(solids), len(parts))
    nid = max(int(n) for n in re.findall(r"#(\d+)\s*=", s)) + 1
    lines, styled = [], []
    for sid, (_, _, (r, g, b)) in zip(solids, parts):
        a, f, fa, sf, ss, su, ps, st = range(nid, nid + 8)
        nid += 8
        lines += [f"#{a} = COLOUR_RGB('',{r},{g},{b});",
                  f"#{f} = FILL_AREA_STYLE_COLOUR('',#{a});",
                  f"#{fa} = FILL_AREA_STYLE('',(#{f}));",
                  f"#{sf} = SURFACE_STYLE_FILL_AREA(#{fa});",
                  f"#{ss} = SURFACE_SIDE_STYLE('',(#{sf}));",
                  f"#{su} = SURFACE_STYLE_USAGE(.BOTH.,#{ss});",
                  f"#{ps} = PRESENTATION_STYLE_ASSIGNMENT((#{su}));",
                  f"#{st} = STYLED_ITEM('color',(#{ps}),#{sid});"]
        styled.append(f"#{st}")
    lines.append(f"#{nid} = MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join(styled)}),#{ctx.group(1)});")
    s = re.sub(r"ENDSEC;\s*END-ISO", "\n".join(lines) + "\nENDSEC;\nEND-ISO", s, count=1)
    open(out, "w", encoding="utf-8").write(s)
    return len(solids)
