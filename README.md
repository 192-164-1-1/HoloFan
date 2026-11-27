# holofan

Open documentation and tools for **WiFi 3D hologram LED fans** of the "5D HoLo" family. The tools work without the vendor's app: you can upload your own animations, switch files, loop or pause from any PC.

Verified on the **cylinder model**: a transparent tube with two spinning LED bars, 520 angular steps × 80 LEDs per bar. It shows up as an open WiFi network named like `3D-xxxx-xxxx`, and the fan itself is at `192.168.4.1`.

| What | Status on the cylinder model |
|---|---|
| Control: play, pause, next, previous, play by index, loop modes, delete (TCP 5233) | ✅ verified |
| File list and current status | ✅ verified |
| Upload of `.bin` files (TCP 5499), about 0.4–0.6 MB/s | ✅ verified (files up to 23 MB) |
| `.bin` encoder for the cylinder (profile 5) | ✅ output is byte identical to the vendor's PC tool, and plays on the fan |
| `holofan.py status` / `upload`, `holofan.ps1 status` | ✅ tested on the fan |
| Automatic retry with a pause, partial-file cleanup, `--replace`, `delete NAME` | ⚠️ new, tested against a fake fan and with `status` on the real one, not yet with a real upload |
| `holofan.py encode` from PNG/GIF (needs Pillow) | ⚠️ not tested yet, `encode-raw` (raw BGR frames on stdin) is tested |
| `.bin` encoder for the other profiles (flat fans) | ⚠️ implemented, nearly identical to the vendor tool, **not tested on hardware** |
| Power on/off and Bluetooth on/off codes | ⚠️ found in the app, not tested |

Other fan types (flat discs, other apps) may use the same or a different protocol. See [docs/other-devices.md](docs/other-devices.md), and reports are very welcome.

## Why this exists

These fans are sold under many names ("3D hologram fan", "5D 360° holographic air display", "hologram cylinder"...), usually with very little documentation. For the cylinder model there is no usable software for a PC:

- **iPhone only:** the official way to upload content over WiFi is the **5D HoLo** app, which is only on the App Store.
- **Android:** there is no version on Google Play. An APK of the same app circulates online, but its origin is unknown, and the other Android apps for similar fans (3D Circle, 3D LED FAN, HoloBall) do not talk to this model.
- **Windows:** the old **5DDisplayer** tool can make `.bin` files, but cannot send them to this model over WiFi. The "5D HoLo" Windows program uses another protocol that the cylinder does not answer.
- **The included "dongle"** is just a USB microSD card reader. Without a phone, the only option is to take out the SD card and copy files by hand.
- **No API, no automation:** there is no way to show live data (a clock, follower counts, a dashboard, notifications) without sitting at a phone.

This repo makes the fan a normal network device. Any PC, Raspberry Pi or home server on the fan's WiFi can upload new content, switch between files and run it on a schedule. We use it to show company statistics that refresh every hour, plus a short animation when there are new followers.

## Quick start

1. Join the fan's WiFi. Tip: a PC with cable internet can stay on the fan's WiFi at the same time.
2. Use Python 3 (only the standard library; [Pillow](https://pypi.org/project/pillow/) is needed for `encode`) or Windows PowerShell:

```sh
python python/holofan.py status                      # files on the SD card and what is playing
python python/holofan.py cmd playIndex:2 loopSingle  # play file 2 and repeat it
python python/holofan.py encode panorama.png HELLO.bin --spin 8   # 3:1 image, one turn per 8 s
python python/holofan.py upload HELLO.bin --replace  # deletes an old HELLO.bin first
python python/holofan.py delete HELLO.bin            # delete by name (looks the index up first)
```

```powershell
.\powershell\holofan.ps1 status
.\powershell\holofan.ps1 cmd playNext
.\powershell\holofan.ps1 upload .\HELLO.bin -Replace
.\powershell\holofan.ps1 delete HELLO.bin
```

Uploads wait a few seconds first and retry up to 3 times (`--tries` / `-Tries`), because the fan ignores an upload that starts right after the previous one.

> Example timings: a 9.6 MB file (100 frames, 5 s of animation) uploads in about 15 s, and a 23 MB file (240 frames) in about 57 s. Please open an issue if something does not work on your fan.

Commands: `playNext`, `playPrevious`, `playPause`, `playPlay`, `playIndex:N`, `loopAll`, `loopSingle`, `deleteFile:N`, `powerOn`, `powerOff`, `bleOn`, `bleOff`.

## Things worth knowing

- **Images for the cylinder** are panoramas with a 3:1 ratio, 1560×520 by default. The left edge and the right edge meet behind the cylinder. One frame covers the whole circumference, and the fan plays 20 frames per second.
- **File names:** use short DOS-style names like `CLOCK.bin`. The fan lists the files sorted by name, and the index numbers change when you add or delete files, so look a file up by name before playing it.
- **Code `88` formats the SD card.** It is intentionally not included in the tools.
- **File size:** one frame is about 95 KB, so 12 s of animation is about 23 MB. Uploads of that size work fine. Uploading does not interrupt playback, and the new file shows up in the list right away.
- **Black is transparent.** Darker colours also look calmer in a room; around 80 % brightness worked well for us.

## Documentation

- [docs/protocol.md](docs/protocol.md): the control and upload protocol
- [docs/bin-format.md](docs/bin-format.md): the `.bin` video format
- [docs/other-devices.md](docs/other-devices.md): other profiles, apps and ports we found but could not test
- `tools/verify_against_5ddisplayer.ps1` and `python/verify.py`: compare this encoder with the vendor tool, if you have it installed

## How this was found

The protocol was worked out from the vendor's own apps for interoperability. Their binaries are **not** included here. This repository only contains a description of the protocol and independently written code.

## Disclaimer

This project is not affiliated with the manufacturer. Use it at your own risk: a wrong command could, for example, delete files on the fan.

License: MIT

---

**Keywords:** 3D hologram fan, holographic LED fan, 5D HoLo, 5D 360 holographic air display, hologram cylinder, 3D-xxxx WiFi, 192.168.4.1, LED POV display, persistence of vision, 5DDisplayer, .bin format, reverse engineering, upload without app, PC software, Windows, Linux, Python, PowerShell, Raspberry Pi, Home Assistant
