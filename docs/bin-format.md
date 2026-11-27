# `.bin` video format

This is the format the vendor's PC tool (5DDisplayer) writes. `python/holofan.py` reproduces it exactly for the cylinder.

```
header | frame 0 (image + 1600 bytes audio) | frame 1 | ... | 100000 zero bytes
```

The fan plays it at 20 frames per second, and the audio bytes are silence (zeros).

## Header

1. Bytes 0–3: `EE`, the ASCII digit of the profile type (profile 5 gives `EE 35`), then two random bytes `r2` and `r3`.
2. Length: `(OFFSET[t ^ r2 ^ r3] + 1) * 4` bytes, where `t` is byte 1. `OFFSET` is a 256-byte table (the low table of the Modbus CRC-16), listed in `holofan.py`.
3. Bytes 4 and up: `h[i] = h[i-1] ^ OFFSET[i % 255]`.

The fan uses this to find where the image data starts, so the random bytes can be anything from 0 to 254.

## Image data (one frame)

### 1. Sampling

The image is sampled into `rows × cols` RGB pixels: `rows` is the number of angle steps per turn, `cols` the number of LEDs per arm.

- **Cylinder (rotate = false):** the input is a 3:1 panorama `W × H`.
  - Row `r` (the angle) samples image column `int(r * W/rows) + 1`.
  - LED `c` samples image row `int(c * (W/3)/cols) + (H - W/3)/2 + 2`.
  - Both are 1-based, so subtract 1 for the pixel.
- **Flat fans (rotate = true):** polar sampling around the centre of a square image.
  - The angle runs from 0° in steps of `360/rows`.
  - The radius starts at `(W-4)/2` (outer LED first) and goes down by `radius/cols` per LED.
  - Pixel = `(int(R*cos + W/2), int(W/2 - R*sin))`.

### 2. Gamma

Every channel goes through a 256-entry gamma table (in `holofan.py`). The byte order per LED is the bitmap's B, G, R.

### 3. Bit planes

Each row (angle) is stored as `bits` bit planes, most significant bit first.

- For the cylinder, the 6 planes use the masks 0x80, 0x40, 0x20, 0x10, 0x08, 0x04.
- A plane is one bit from every byte of the row (B, G, R per LED, LED 0 first), packed MSB first.
- If `cols*3` is not a multiple of 8, the plane is preceded by `8 - (cols*3 % 8)` zero bits.

The size of one frame is `rows * ceil(cols*3/8) * bits`. For the cylinder that is 520 × 30 × 6 = 93,600 bytes.

## Profiles (5DDisplayer "dtype")

| Profile | Rows | LEDs | Bits | Shape | Header | Status |
|---|---|---|---|---|---|---|
| 1 | 520 | 116 | 6 | flat | EE 31 | untested |
| 2 | 520 | 144 | 6 | flat | EE 32 | untested |
| 3 | 520 | 200 | 6 | flat | EE 33 | untested |
| 4 | 360 | 80 | 5 | flat | EE 34 | untested |
| **5** | **520** | **80** | **6** | **cylinder** | **EE 35** | **verified** |
| 6 | 520 | 144 | 6 | cylinder | EE 36 | untested |
| 7 | 300 | 48 | 5 | flat | EE 37 | untested |
| 8 | 520 | 200 | 6 | cylinder | EE 38 | untested |
| 9 | 360 | 96 | 5 | flat | EE 39 | untested |
| 10 | 450 | 171 | 6 | flat | EE 31 | untested |
| 11 | 520 | 133 | 6 | flat | EE 31 | untested |

If you own one of these, encode with `--profile N` and let us know whether it works. Start with a file you can delete again.
