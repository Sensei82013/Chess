#!/bin/bash
# STEP files of the two piece boards for make_robot_pawn.py (origin on the piece's axis; no supercapacitor: the CAD draws it)
cd "$(dirname "$0")/../.."; mkdir -p _build/piece_boards; CLI="/c/Program Files/KiCad/9.0/bin/kicad-cli.exe"
"$CLI" pcb export step --subst-models --user-origin 100x100mm -f -o "_build/piece_boards/Piece Coil.step" "PCBs/product/Piece Coil/Piece Coil.kicad_pcb" | tail -1
"$CLI" pcb export step --subst-models --user-origin 100x100mm --component-filter "U*,C*,R*,L*,Q1,D1,D2,D3" -f -o "_build/piece_boards/Piece Drive.step" "PCBs/product/Piece Drive/Piece Drive.kicad_pcb" | tail -1
