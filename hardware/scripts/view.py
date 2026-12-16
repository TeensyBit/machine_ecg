"""view.py board.kicad_pcb out.png [layers] [x0 y0 x1 y1 in plan mm]  -> cropped PNG of the layout"""
import sys, subprocess, os
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
K = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
SP = '/private/tmp/claude-501/s/300775024532/scratchpad'
pcb, out = sys.argv[1], sys.argv[2]
layers = sys.argv[3] if len(sys.argv) > 3 else 'F.Cu,B.Cu,F.Silkscreen,Edge.Cuts'
subprocess.run([K, 'pcb', 'export', 'pdf', '--layers', layers, '--mode-single', '-o', SP + '/v.pdf', pcb], capture_output=True)
subprocess.run(['sips', '-s', 'format', 'png', '-Z', '9000', SP + '/v.pdf', '--out', SP + '/v_big.png'], capture_output=True)
im = Image.open(SP + '/v_big.png').convert('RGB')
bg = Image.new('RGB', im.size, im.getpixel((0, 0)))
from PIL import ImageChops
bb = ImageChops.difference(im, bg).getbbox()
im = im.crop(bb)
if len(sys.argv) > 7:  # crop window in plan mm (board is 94x64, y up)
    x0, y0, x1, y1 = map(float, sys.argv[4:8])
    W, H = im.size
    sx, sy = W / 94.0, H / 64.0
    im = im.crop((int(x0 * sx), int((64 - y1) * sy), int(x1 * sx), int((64 - y0) * sy)))
im.thumbnail((2400, 2400))
im.save(out)
print(im.size)
