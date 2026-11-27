# Other devices and apps (unverified notes)

While working out the cylinder model we also looked at several other apps for similar fans. None of the following is tested on hardware, so it is meant as a starting point only.

| App / tool | What we saw | Relevant for the cylinder? |
|---|---|---|
| **5D HoLo** (iOS and Android) | Talks to the fan through a module called "legacy TCP" (ports 5233/5499, described in this repo). The name suggests that newer firmware uses another protocol. | yes, this is the source of this repo |
| **5DDisplayer** (Windows PC tool) | Writes the `.bin` files described in [bin-format.md](bin-format.md). It has 11 profiles for different fan sizes. | only the file format |
| **5D HoLo for Windows** | Uses HTTP/WebSocket. The cylinder does not answer on those ports. | no |
| **3D Circle** (Android) | TCP to `192.168.4.1:20320`, with the fan acting as access point. | no (port closed) |
| **3D LED FAN / HoloBall** apps | Cloud and FTP based. | no |
| Other open projects (e.g. "Holoscope") | UDP 8988 / TCP 6666 for some other brands. | no |

## If you have a different fan

1. Join its WiFi and scan the fan's IP for open TCP ports.
   - The cylinder only has 5233 and 5499 open.
   - If you see 20320, 6666 or 80, it is probably a different family.
2. If 5233 is open, run `holofan.py status`. A reply that starts with `c30c38` means this protocol most likely applies.
3. Look at the first two bytes of a `.bin` from the fan's SD card (`EE 3x`). They tell you which profile to encode with.

Please open an issue with your findings, including the model, the open ports and the first bytes of a `.bin`.
