#!/bin/bash
# shot.sh "Piece Drive" [x y w h in mm] : PNG of the schematic (or a part of it) through headless Chrome, into $TEMP
CLI="/c/Program Files/KiCad/9.0/bin/kicad-cli.exe"; D="$(cd "$(dirname "$0")/../../PCBs/product/$1" && pwd)"; T="$(cygpath -m "$TEMP")"
"$CLI" sch export svg -o "$T/schsvg" "$D/$1.kicad_sch" > /dev/null
CH="/c/Program Files/Google/Chrome/Application/chrome.exe"; [ -x "$CH" ] || CH="/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
X=${2:-0}; Y=${3:-0}; W=${4:-420}; H=${5:-297}; Z=${6:-5}
PW=$(python -c "print(int($W*$Z))"); PH=$(python -c "print(int($H*$Z))")
python - "$T/schsvg/$1.svg" "$T/sch.html" $X $Y $W $H $Z <<'P'
import sys,re
s=open(sys.argv[1],encoding="utf-8").read(); x,y,w,h,z=map(float,sys.argv[3:])
s=s[s.index("<svg"):]; s=re.sub(r'width="[^"]*" height="[^"]*" viewBox="[^"]*"','width="%g" height="%g" viewBox="%g %g %g %g"'%(w*z,h*z,x,y,w,h),s,count=1)
open(sys.argv[2],"w",encoding="utf-8").write("<body style='margin:0;background:#fff'>"+s)
P
"$CH" --headless --disable-gpu --hide-scrollbars --window-size=$PW,$PH --screenshot="$(cygpath -w "$TEMP")\\sch.png" "file:///$T/sch.html" 2>&1 | grep -i "written"
