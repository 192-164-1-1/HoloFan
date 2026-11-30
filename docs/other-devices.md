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

## Related open projects

Read in November 2026; only the cylinder column is tested by us.

| Project | What it does | On our cylinder |
|---|---|---|
| [buzzibaer/FanPlugin.Wrapper](https://github.com/buzzibaer/FanPlugin.Wrapper) (C#) | Plays files by index. A "V2" class uses the frames `c0eeb7c9baa3020000000014cc` … `bfb5d2a2`, a "V3" class the `c31c` … `a4a8c2e3` frames of this repo (with power codes 94/95), and a third class speaks a binary protocol on port 20320 (`C0EEB7C9BAA3` … `C0EEBDF9E5B7`). | V3 frames match. 94/95 had no visible effect, port 20320 is closed. |
| [carusooo/5d-fan-display](https://github.com/carusooo/5d-fan-display) (Python) | Same 5233/5499 protocol; `turn_off` sends code 89 ("stop the motor"). | Same protocol; code 89 had no visible effect. It may work on other firmware. |
| [Natrinicle/remote_codes](https://github.com/Natrinicle/remote_codes) (5D HOLO F1) | HTTP on port 80 and a WebSocket on port 9000, SSID `5D_…`, 116 LEDs. | Different model (ports closed). |
| [fswolf/luna-local-agent](https://github.com/fswolf/luna-local-agent) | Live streaming to Holoscope fans (UDP 8988, TCP 6666). | Different family (ports closed). |
| [GroundCtrlHQ/ai-hologram-projector](https://github.com/GroundCtrlHQ/ai-hologram-projector) | Experimental live screen streaming; its HTTP 8080 endpoint is a guess. | Ports 8080 and 9999 closed. |
| [Oblokos/holo-fan-toolkit](https://github.com/Oblokos/holo-fan-toolkit), [leogreal/holofan](https://github.com/leogreal/holofan) | Image/video to `.bin` converters for 48-LED, 300-line fans. | Different profile; use profile 5 for the cylinder. |

None of them streams live over 5233/5499.

## If you have a different fan

1. Join its WiFi and scan the fan's IP for open TCP ports.
   - The cylinder only has 5233 and 5499 open.
   - If you see 20320, 6666 or 80, it is probably a different family.
2. If 5233 is open, run `holofan.py status`. A reply that starts with `c30c38` means this protocol most likely applies.
3. Look at the first two bytes of a `.bin` from the fan's SD card (`EE 3x`). They tell you which profile to encode with.

Please open an issue with your findings, including the model, the open ports and the first bytes of a `.bin`.
