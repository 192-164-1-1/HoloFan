# Protocol (cylinder model, verified)

The fan runs its own open access point and listens at `192.168.4.1`. Only two TCP ports are open:

| Port | Use |
|---|---|
| 5233 | control and status (ASCII frames) |
| 5499 | file upload |

We also scanned the ports other projects use (80, 4800, 6454, 6666, 8080, 8888, 9000, 9999, 20320): all closed on our unit. There is no live-streaming port; new content has to be uploaded as a `.bin` file and then played.

Every frame ends with the ASCII tail `a4a8c2e3`. In the vendor app this is called the "legacy TCP" protocol, which suggests that newer models may speak something else.

## Control, TCP 5233

| Frame | Meaning |
|---|---|
| `c31c` + CODE + `abc` + `a4a8c2e3` | plain command |
| `c31c` + CODE + `abe` + NN + `a4a8c2e3` | command with a two-digit file index NN |

| Code | Command | Notes |
|---|---|---|
| 32 | playNext | |
| 33 | playPrevious | |
| 34 | playPause | |
| 35 | playPlay | |
| 36 | loopAll | plays all files in order |
| 37 | loopSingle | repeats the current file |
| 38 | heartbeat | the fan replies with its status |
| 39 | deleteFile NN | the indexes of the following files shift down; see the warning below |
| 40 | playIndex NN | |
| 43 / 44 | bleOff / bleOn | untested |
| 45 / 89 | powerOn / powerOff | accepted, but no visible effect on our cylinder (motor and LEDs keep running) |
| 95 / 94 | powerOn / powerOff in another open project's "V3" class | accepted, but no visible effect on our cylinder either |
| 99 | API / version info (from another open project) | untested |
| 88 | **format SD card** | never send this unless you mean it |

Example: `c31c40abe02a4a8c2e3` plays file 2.

> **Warning:** the status sent right after a delete can still show the old list. If you delete by index in a loop, wait about 3 s and send a fresh heartbeat before using the indexes again. Otherwise you can delete the file that has moved into the same index. We lost a file that way.

### Status reply

The fan sends a status frame after a heartbeat:

```
c30c38 + 3 letters + file list + NN (playing index) + H5x + 1|0 (playing|paused) + a4a8c2e3
```

- Each file in the list is written as `17` + NN (index) + NN + `.` + 8.3 file name, for example `170101.CLOCK.bin`.
- The 3 letters seen so far are `adm`, `ack`, `aeo`, `ahc` and `als`. Their meaning is unknown; they do not show the power state or the loop mode.
- A practical regex for the whole reply: `^c30c38...(?<list>.*?)(?<cur>\d\d)H5\d(?<play>[01])a4a8c2e3`

**Tip:** send a heartbeat, then the command, wait about 1.5 s, and send a heartbeat again to read the new state.

**Robustness:** treat a missing or incomplete status reply as an error, not as an empty file list. Otherwise a script can upload a file that is already there (two files with the same name) or think a delete worked when it did not. If the reply is incomplete, send another heartbeat (the tools try 3 extra times). Never resend the command itself: a second `deleteFile` deletes the file that has moved into that index.

## Upload, TCP 5499

1. **Info frame:** `d31d66DF` + one byte `len(name) + 0x3D` + 4 bytes (big endian) padded size + name (GBK/ASCII) + `a4a8c2e3`.
   - The padded size is `ceil(size / 1440) * 1440`.
   - Wait for a reply starting with `d30d66` and ending with `a4a8c2e3`.
2. **Data packets:** `d31d88JMP` + 1440 bytes of data (zero padded at the end of the file) + `000a4a8c2e3`, 1460 bytes per packet.
   - After every 20th packet, and after the last one, wait for a reply starting with `d30d88` (for example `d30d88DEJ0000a4a8c2e3`).
3. **End frame:** `d31d88DEFa4a8c2e3`.

If a file with the same name already exists, delete it first. **Wait a few seconds between two uploads.** A second upload started right after the first one got no `d30d66` ack, and waiting 5 s and retrying fixed it. If an upload fails, delete the file name before trying again: an upload that stopped partway may have left a partial file under that name (not confirmed on hardware, but cheap to guard against). `holofan.py upload` and `holofan.ps1 upload` do this themselves; add `--replace` / `-Replace` to delete an existing copy first. Uploading an 11.5 MB file (8000 packets) takes about 30 s.
