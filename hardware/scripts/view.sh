#!/bin/bash
# usage: view.sh board.kicad_pcb out.png [layers]
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
L=${3:-F.Cu,B.Cu,F.Silkscreen,Edge.Cuts}
$K pcb export pdf --layers "$L" --black-and-white=false --mode-single -o /private/tmp/claude-501/s/300775024532/scratchpad/v.pdf "$1" >/dev/null 2>&1
sips -s format png -Z 2400 /private/tmp/claude-501/s/300775024532/scratchpad/v.pdf --out "$2" >/dev/null
