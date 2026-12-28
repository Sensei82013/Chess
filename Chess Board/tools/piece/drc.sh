#!/bin/bash
# drc.sh "Piece Coil": DRC with schematic parity, summary by type, renders into $TEMP
CLI="/c/Program Files/KiCad/9.0/bin/kicad-cli.exe"; D="$(cd "$(dirname "$0")/../../PCBs/product/$1" && pwd)"; T="$(cygpath -m "$TEMP")"
"$CLI" pcb drc --schematic-parity --severity-all --format json -o "$T/drc.json" "$D/$1.kicad_pcb" | grep Found
python -c "
import json,collections
d=json.load(open('$T/drc.json'))
for k in ('violations','unconnected_items','schematic_parity'):
    c=collections.Counter((v['severity'],v['type']) for v in d[k]); print(k,dict(c))
    for v in [v for v in d[k] if v['severity']=='error' or k!='violations'][:${2:-14}]: print('   ',v['type'],v['description'][:90],[ (i['description'][:60],round(i['pos']['x']-100,2),round(100-i['pos']['y'],2)) for i in v['items']])"
"$CLI" pcb render --side top --background opaque -w 1400 -h 1400 --zoom 1 -o "$T/top.png" "$D/$1.kicad_pcb" > /dev/null
"$CLI" pcb render --side bottom --background opaque -w 1400 -h 1400 --zoom 1 -o "$T/bottom.png" "$D/$1.kicad_pcb" > /dev/null
