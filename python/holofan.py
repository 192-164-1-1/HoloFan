#!/usr/bin/env python3
"""holofan - control, upload and encode for WiFi 3D hologram LED fans ("5D HoLo" family).

Verified on the cylinder model (two spinning LED bars inside a transparent tube, 520 angles x 80 LEDs).
Pure standard library. Pillow is only needed to encode PNG/JPG/GIF files (pip install pillow).

  python holofan.py status
  python holofan.py cmd playNext
  python holofan.py cmd playIndex:2 loopSingle
  python holofan.py encode panorama.png out.bin            (still image, 1 s)
  python holofan.py encode anim.gif out.bin --spin 6       (GIF, plus a full turn every 6 s)
  python holofan.py upload out.bin --name MYFILE.bin [--replace]
  python holofan.py delete MYFILE.bin
"""
import argparse, os, random, re, socket, sys, time

HOST = '192.168.4.1'
CONTROL_PORT = 5233
UPLOAD_PORT = 5499
TAIL = b'a4a8c2e3'

# ---------------------------------------------------------------- control (TCP 5233)
CODES = {
    'playNext': '32', 'playPrevious': '33', 'playPause': '34', 'playPlay': '35',
    'loopAll': '36', 'loopSingle': '37', 'heartbeat': '38', 'deleteFile': '39',
    'playIndex': '40', 'bleOff': '43', 'bleOn': '44', 'powerOn': '45', 'powerOff': '89',
    # '88' formats the SD card. Deliberately not exposed.
}
INDEXED = {'deleteFile', 'playIndex'}


def frame(name, index=None):
    code = CODES[name]
    if index is None:
        return f'c31c{code}abc'.encode() + TAIL
    return f'c31c{code}abe{index:02d}'.encode() + TAIL


def _read_for(sock, seconds):
    sock.settimeout(0.1)
    data, end = b'', time.time() + seconds
    while time.time() < end:
        try:
            chunk = sock.recv(8192)
            if not chunk:
                break
            data += chunk
        except socket.timeout:
            pass
    return data


def parse_status(raw):
    """'c30c38' + 3 letters + file list + NN(playing) + 'H5x' + 1/0 + 'a4a8c2e3'"""
    t = raw.decode('latin-1')
    i = t.rfind('c30c38')
    if i < 0:
        return None
    m = re.match(r'^c30c38...(?P<list>.*?)(?P<cur>\d\d)H5\d(?P<play>[01])a4a8c2e3', t[i:])
    if not m:
        return None
    files = [{'index': int(f.group('i')), 'name': f.group('n')}
             for f in re.finditer(r'\d\d(?P<i>\d\d)\d\d\.(?P<n>.+?\.(?i:bin))', m.group('list'))]
    return {'files': files, 'playing': int(m.group('cur')), 'is_playing': m.group('play') == '1'}


def control(commands=(), host=HOST, gap=1.5, status_tries=3):
    """Send [(name, index|None), ...] and return the parsed status.

    If no complete status arrives, only extra heartbeats are sent (never the commands again:
    a repeated deleteFile would delete the file that moved into the same index).
    Raises IOError when the fan still gives no valid status, so callers never mistake
    a missing reply for an empty file list.
    """
    with socket.create_connection((host, CONTROL_PORT), timeout=5) as s:
        s.sendall(frame('heartbeat'))
        last = _read_for(s, 1.2)
        for name, index in commands:
            s.sendall(frame(name, index))
            time.sleep(gap)
            s.sendall(frame('heartbeat'))
            r = _read_for(s, 1.2)
            if r:
                last = r
        st = parse_status(last)
        for _ in range(status_tries):
            if st:
                break
            s.sendall(frame('heartbeat'))
            r = _read_for(s, 1.5)
            if r:
                st = parse_status(r)
        if not st:
            raise IOError('no valid status from the fan (port %d)' % CONTROL_PORT)
        return st


def find(status, name):
    """Index of the first file called `name` (case-insensitive), or None."""
    for f in status['files']:
        if f['name'].lower() == name.lower():
            return f['index']
    return None


def delete_by_name(name, host=HOST):
    """Delete one file by name, safely: index from a fresh status, one delete, wait, fresh status.

    Never deletes twice on the same status: the list right after a delete can be stale.
    Returns the new status (unchanged if the file was not there).
    """
    idx = find(control(host=host), name)
    if idx is None:
        return control(host=host)
    control([('deleteFile', idx)], host=host)
    time.sleep(3)
    return control(host=host)


# ---------------------------------------------------------------- upload (TCP 5499)
CHUNK = 1440


def _wait_ack(sock, prefix, timeout=5.0):
    sock.settimeout(timeout)
    buf, end = b'', time.time() + timeout
    while time.time() < end:
        try:
            chunk = sock.recv(128)
        except socket.timeout:
            break
        if not chunk:
            break
        buf += chunk
        if len(buf) >= 14 and buf.startswith(prefix) and buf.endswith(TAIL):
            return buf
        if len(buf) >= 120:
            buf = b''
    raise IOError(f'no {prefix!r} ack (got {buf!r})')


def upload(path, name=None, host=HOST, progress=None):
    data = open(path, 'rb').read()
    name = name or os.path.basename(path)
    packets = -(-len(data) // CHUNK)
    name_b = name.encode('gbk')
    with socket.create_connection((host, UPLOAD_PORT), timeout=10) as s:
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        info = b'd31d66DF' + bytes([len(name_b) + 0x3D]) + (packets * CHUNK).to_bytes(4, 'big') + name_b + TAIL
        s.sendall(info)
        _wait_ack(s, b'd30d66')
        for i in range(packets):
            body = data[i * CHUNK:(i + 1) * CHUNK].ljust(CHUNK, b'\0')
            s.sendall(b'd31d88JMP' + body + b'000' + TAIL)
            k = i + 1
            if k == packets or k % 20 == 0:
                _wait_ack(s, b'd30d88')
                if progress:
                    progress(k, packets)
        s.sendall(b'd31d88DEF' + TAIL)
        time.sleep(0.5)
    return packets


def upload_safe(path, name=None, host=HOST, progress=None, tries=3, replace=False):
    """upload() with the lessons from real use:

    - the fan needs a pause between two uploads (a second upload started right away got no
      'd30d66' ack), so it waits 5, 10, 15 s before the attempts;
    - before a retry, a partial file left by an attempt that died mid-transfer is deleted,
      so the fan does not end up with two files of the same name;
    - replace=True deletes an existing file with the same name first.
    """
    name = name or os.path.basename(path)
    if replace:
        delete_by_name(name, host)
    for k in range(1, tries + 1):
        time.sleep(5 * k)
        try:
            return upload(path, name, host, progress)
        except (IOError, OSError):
            if k == tries:
                raise
            try:
                time.sleep(3)
                delete_by_name(name, host)
            except (IOError, OSError):
                pass


# ---------------------------------------------------------------- .bin encoder
# Profiles from the 5DDisplayer PC tool. Only 5 ("360 A", the cylinder) is verified on hardware.
#   rows = angular steps per turn, cols = LEDs per arm, bits = bit planes per colour,
#   rotate = True: flat fan (image mapped in polar coordinates), False: cylinder (panorama wraps around)
PROFILES = {
    1: (520, 116, 6, True), 2: (520, 144, 6, True), 3: (520, 200, 6, True), 4: (360, 80, 5, True),
    5: (520, 80, 6, False), 6: (520, 144, 6, False), 7: (300, 48, 5, True), 8: (520, 200, 6, False),
    9: (360, 96, 5, True), 10: (450, 171, 6, True), 11: (520, 133, 6, True),
}
AUDIO_BYTES = 1600     # per frame, silence
TAIL_BYTES = 100000    # zero padding at the end of the file
FPS = 20

GAMMA = bytes.fromhex(
    '0000000000000000000000000000000000000000000000000000000000000001'
    '0101010101010101010101020202020202020203030303030304040404040405'
    '05050606060707080809090a0a0b0c0c0d0d0e0e0f1011111213141516171819'
    '1a1b1c1d1d1e1f2021222324252628292b2c2d2f31333537383a3b3d3e3f4042'
    '4446484a4d4f515355585a5d606265676a6c6f7275787b7e8285888c8f92969a'
    '9da0a4a7aaadb0b4b7babcbec0c2c4c6c8caccced0d2d3d5d7d8d9dadbdcdee0'
    'e1e2e3e4e5e6e7e8e9eaebecedeeefeff0f0f1f2f2f3f4f4f5f6f6f7f8f8f9f9'
    'f9fafafafbfbfbfbfcfcfcfcfdfdfdfdfdfdfefefefefefeffffffffffffffff')
# CRC-16 style table used to build the (self-describing, random length) file header
OFFSET = bytes.fromhex(
    '00c0c101c30302c2c60607c705c5c404cc0c0dcd0fcfce0e0acacb0bc90908c8'
    'd81819d91bdbda1a1ededf1fdd1d1cdc14d4d515d71716d6d21213d311d1d010'
    'f03031f133f3f23236f6f737f53534f43cfcfd3dff3f3efefa3a3bfb39f9f838'
    '28e8e929eb2b2aeaee2e2fef2dedec2ce42425e527e7e62622e2e323e12120e0'
    'a06061a163a3a26266a6a767a56564a46cacad6daf6f6eaeaa6a6bab69a9a868'
    '78b8b979bb7b7ababe7e7fbf7dbdbc7cb47475b577b7b67672b2b373b17170b0'
    '509091519353529296565797559594549c5c5d9d5f9f9e5e5a9a9b5b99595898'
    '884849894b8b8a4a4e8e8f4f8d4d4c8c44848545874746868242438341818040')


def header(profile=5, r2=None, r3=None):
    """EE + ascii(type) + 2 random bytes, then a XOR chain whose length is derived from those bytes."""
    t = str(profile).encode()[0]
    r2 = random.randrange(255) if r2 is None else r2
    r3 = random.randrange(255) if r3 is None else r3
    n = (OFFSET[t ^ r2 ^ r3] + 1) * 4
    h = bytearray(n)
    h[0:4] = bytes([0xEE, t, r2, r3])
    for i in range(4, n):
        h[i] = h[i - 1] ^ OFFSET[i % 255]
    return bytes(h)


class Encoder:
    """Turns BGR pixel buffers (width*height*3, no row padding) into .bin frames."""

    def __init__(self, width, height, profile=5):
        self.rows, self.cols, self.bits, self.rotate = PROFILES[profile]
        self.width, self.height, self.profile = width, height, profile
        self.pad = (8 - (self.cols * 3) % 8) % 8
        self.planes = [bytes.maketrans(bytes(range(256)), bytes(ord('1') if b & m else ord('0') for b in range(256)))
                       for m in (0x80 >> p for p in range(self.bits))]
        self.map = self._pixel_map()

    def _pixel_map(self):
        """Source pixel offset for every (angle, led), or -1 when outside the image. Mirrors 5DDisplayer."""
        import math
        W, H, out = self.width, self.height, []
        if not self.rotate:                      # cylinder: x = angle, y = LED, image is a 3:1 panorama
            h = W // 3
            x0, y0 = 1, (H - h) // 2 + 1
            sr, sc = W / self.rows, h / self.cols
            for r in range(self.rows):
                px = int(r * sr) + x0
                for c in range(self.cols):
                    py = int(c * sc) + y0 + 1
                    ok = 0 < px < W and 0 < py < W and py - 1 < H
                    out.append(((py - 1) * W + px - 1) * 3 if ok else -1)
        else:                                    # flat fan: polar, centre of the image, outer LED first
            cx = cy = W // 2
            step = 360.0 / self.rows
            r0 = (W - 4) / 2.0
            dr = r0 / self.cols
            ang = 0.0
            for r in range(self.rows):
                co, si = math.cos(ang * 3.14159265358979 / 180), math.sin(ang * 3.14159265358979 / 180)
                rad = r0
                for c in range(self.cols):
                    px, py = int(rad * co + cx), int(cy - rad * si)
                    rad -= dr
                    ok = 0 < px < W and 0 < py < H
                    out.append(((py - 1) * W + px - 1) * 3 if ok else -1)
                ang += step
        return out

    def frame(self, bgr):
        model = bytearray(self.rows * self.cols * 3)
        for i, o in enumerate(self.map):
            if o >= 0:
                model[i * 3:i * 3 + 3] = bgr[o:o + 3]
        model = bytes(model).translate(GAMMA)
        out, rl, lead = bytearray(), self.cols * 3, '0' * self.pad
        nbytes = (self.pad + rl) // 8
        for r in range(self.rows):
            row = model[r * rl:(r + 1) * rl]
            for tab in self.planes:
                out += int(lead + row.translate(tab).decode(), 2).to_bytes(nbytes, 'big')
        return bytes(out)


def write_bin(path, frames_bgr, width, height, profile=5):
    enc = Encoder(width, height, profile)
    with open(path, 'wb') as f:
        f.write(header(profile))
        n = 0
        for bgr in frames_bgr:
            f.write(enc.frame(bgr))
            f.write(bytes(AUDIO_BYTES))
            n += 1
        f.write(bytes(TAIL_BYTES))
    return n


def image_frames(path, profile=5, spin=0.0, seconds=1.0):
    """Yield (width, height, bgr) frames from an image/GIF with Pillow. spin = seconds per full turn (cylinder)."""
    from PIL import Image, ImageSequence
    rows, cols, _, rotate = PROFILES[profile]
    W, H = (rows * 3, rows) if not rotate else (1000, 1000)
    im = Image.open(path)
    src = [f.convert('RGB').resize((W, H)) for f in ImageSequence.Iterator(im)]
    durs = [max(f.info.get('duration', 50), 10) / 1000 for f in ImageSequence.Iterator(im)]
    total = max(seconds, sum(durs) if len(src) > 1 else 0, spin)
    n = max(1, round(total * FPS))
    for i in range(n):
        t = i / FPS
        k, acc = 0, 0.0
        if len(src) > 1:
            tt = t % sum(durs)
            while k < len(src) - 1 and acc + durs[k] <= tt:
                acc += durs[k]
                k += 1
        img = src[k]
        if spin and not rotate:
            shift = int(W * (t % spin) / spin)
            img = _roll(img, shift)
        r, g, b = img.split()
        yield W, H, Image.merge('RGB', (b, g, r)).tobytes()


def _roll(img, shift):
    from PIL import Image
    out = Image.new('RGB', img.size)
    out.paste(img.crop((shift, 0, img.width, img.height)), (0, 0))
    out.paste(img.crop((0, 0, shift, img.height)), (img.width - shift, 0))
    return out


# ---------------------------------------------------------------- CLI
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--host', default=HOST)
    sub = p.add_subparsers(dest='op', required=True)
    sub.add_parser('status', help='list files and what is playing')
    c = sub.add_parser('cmd', help='send commands: ' + ', '.join(CODES) + ' (name:index for indexed ones)')
    c.add_argument('commands', nargs='+')
    u = sub.add_parser('upload', help='upload a .bin (8.3 names work best, e.g. MYFILE.bin)')
    u.add_argument('file')
    u.add_argument('--name')
    u.add_argument('--replace', action='store_true', help='delete a file with the same name first')
    u.add_argument('--tries', type=int, default=3, help='attempts, with a pause before each (default 3)')
    d = sub.add_parser('delete', help='delete one file by name (safe: fresh index, one delete)')
    d.add_argument('name')
    e = sub.add_parser('encode', help='image/GIF -> .bin (needs Pillow)')
    e.add_argument('image')
    e.add_argument('out')
    e.add_argument('--profile', type=int, default=5, help='5DDisplayer profile, 5 = cylinder (default)')
    e.add_argument('--spin', type=float, default=0, help='seconds per full rotation of the panorama (0 = still)')
    e.add_argument('--seconds', type=float, default=1, help='minimum length for still images')
    r = sub.add_parser('encode-raw', help='raw BGR frames (width*height*3 bytes each) on stdin -> .bin')
    r.add_argument('out')
    r.add_argument('--width', type=int, required=True)
    r.add_argument('--height', type=int, required=True)
    r.add_argument('--profile', type=int, default=5)
    a = p.parse_args(argv)

    if a.op == 'status':
        print(control(host=a.host))
    elif a.op == 'cmd':
        cmds = []
        for spec in a.commands:
            name, _, idx = spec.partition(':')
            if name not in CODES:
                sys.exit(f'unknown command {name}')
            cmds.append((name, int(idx) if idx else None))
        print(control(cmds, host=a.host))
    elif a.op == 'upload':
        t = time.time()
        n = upload_safe(a.file, a.name, a.host, lambda k, n: print(f'\r{k}/{n}', end='', flush=True),
                        tries=max(1, a.tries), replace=a.replace)
        print(f'\nuploaded {n} packets in {time.time() - t:.1f} s')
    elif a.op == 'delete':
        print(delete_by_name(a.name, a.host))
    elif a.op == 'encode':
        frames = list(image_frames(a.image, a.profile, a.spin, a.seconds))
        W, H = frames[0][0], frames[0][1]
        n = write_bin(a.out, (f[2] for f in frames), W, H, a.profile)
        print(f'{a.out}: {n} frames, {os.path.getsize(a.out):,} bytes')
    elif a.op == 'encode-raw':
        size, inp = a.width * a.height * 3, sys.stdin.buffer

        def frames():
            while True:
                buf = inp.read(size)
                if len(buf) < size:
                    return
                yield buf
        n = write_bin(a.out, frames(), a.width, a.height, a.profile)
        print(f'{a.out}: {n} frames, {os.path.getsize(a.out):,} bytes')


if __name__ == '__main__':
    main()
