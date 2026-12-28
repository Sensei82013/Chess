#!/bin/bash
# check.sh "Piece Drive": ERC and a PNG of the schematic, netlist (into $TEMP)
CLI="/c/Program Files/KiCad/9.0/bin/kicad-cli.exe"; D="$(cd "$(dirname "$0")/../../PCBs/product/$1" && pwd)"; T="$(cygpath -m "$TEMP")"
"$CLI" sch erc --severity-all --format json -o "$T/erc.json" "$D/$1.kicad_sch" | grep Found
python -c "
import json
d=json.load(open('$T/erc.json'))
for s in d['sheets']:
    for v in s['violations']: print(' ',v['severity'],v['type'],[i['description'] for i in v['items']][:2])"
"$CLI" sch export netlist --format kicadsexpr -o "$T/$1.net" "$D/$1.kicad_sch" | tail -1
"$CLI" sch export pdf -o "$T/$1.pdf" "$D/$1.kicad_sch" | tail -1
