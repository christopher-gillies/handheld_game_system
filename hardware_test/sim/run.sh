#!/bin/sh
# Checks the hardware test's logic and draws its screens to screens.png, without a board.
# Run "pio run" once first: it downloads the graphics library this uses.
set -e
cd "$(dirname "$0")"
GFX="../.pio/libdeps/freenove/Adafruit GFX Library"
OUT=$(mktemp -d); trap 'rm -rf "$OUT"' EXIT
g++ -O1 -DARDUINO=200 -Istubs -I"$GFX" sim.cpp "$GFX/Adafruit_GFX.cpp" -o "$OUT/sim"
(cd "$OUT" && ./sim)
python3 - "$OUT" <<'PY'
import os, sys
from PIL import Image
im = [Image.open(os.path.join(sys.argv[1], n + '.ppm')).resize((640, 480), Image.NEAREST) for n in ('start', 'partway', 'passed')]
o = Image.new('RGB', (640 * 3 + 40, 480), 'white')
for i, p in enumerate(im): o.paste(p, (660 * i, 0))
o.save('../screens.png')
PY
