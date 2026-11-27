"""Compare holofan's encoder with vendor output written by tools/verify_against_5ddisplayer.ps1."""
import glob, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import holofan

folder = sys.argv[1] if len(sys.argv) > 1 else '.'
ok = True
for raw in sorted(glob.glob(os.path.join(folder, 'verify_p*.bgr'))):
    p, w, h = map(int, re.search(r'verify_p(\d+)_(\d+)x(\d+)', raw).groups())
    vendor = open(raw[:-4] + '.vendor', 'rb').read()
    mine = holofan.Encoder(w, h, p).frame(open(raw, 'rb').read())
    diff = sum(a != b for a, b in zip(mine, vendor)) + abs(len(mine) - len(vendor))
    print(f'profile {p:2d} {w}x{h}: {len(mine)} bytes, {diff} differing bytes')
    ok &= diff == 0
sys.exit(0 if ok else 1)
