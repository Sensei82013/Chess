#!/bin/bash
# route_piece_drive.sh [-apply] [router options]: routes the placed drive board in a scratch copy, refills, runs DRC.
# "-apply" copies the result over the project's board.
KP="/c/Program Files/KiCad/9.0/bin/python.exe"; K="/c/Users/15129/Desktop/Projects/KiCad/tools"; N="Piece Drive"
D="$(cd "$(dirname "$0")/../../PCBs/product/$N" && pwd)"; W="$(cygpath -m "$TEMP")/piece_route"; mkdir -p "$W"
AP=0; [ "$1" = "-apply" ] && { AP=1; shift; }
cp "$D/$N.kicad_pcb" "$W/a.kicad_pcb"; for x in a c d; do cp "$D/$N.kicad_pro" "$W/$x.kicad_pro"; cp "$D/$N.kicad_dru" "$W/$x.kicad_dru"; done; cp "$D/fp-lib-table" "$W/"
"$KP" "$K/pathfinder.py" "$W/a.kicad_pcb" "$W/c.kicad_pcb" --skip "GND,VCAP,VMOT,Net-(U2-SW)" "$@" || exit 1
"$KP" "$K/refill.py" "$W/c.kicad_pcb" "$W/d.kicad_pcb" > /dev/null
"/c/Program Files/KiCad/9.0/bin/kicad-cli.exe" pcb drc --severity-all --format json -o "$W/drc.json" "$W/d.kicad_pcb" | grep Found
[ $AP = 1 ] && cp "$W/d.kicad_pcb" "$D/$N.kicad_pcb" && echo applied
python - "$W/drc.json" <<'P'
import json,collections,sys
d=json.load(open(sys.argv[1]))
print(dict(collections.Counter(v['type'] for v in d['violations'])))
for v in d['violations']:
    if v['type'] in ('clearance','shorting_items','hole_clearance','copper_edge_clearance','tracks_crossing','starved_thermal','track_dangling','via_dangling','track_width'): print(v['type'],[(i['description'][:50],round(i['pos']['x']-100,2),round(100-i['pos']['y'],2)) for i in v['items']])
for v in d['unconnected_items']: print("OPEN",[(i['description'][:58],round(i['pos']['x']-100,2),round(100-i['pos']['y'],2)) for i in v['items']])
P
