# FX30 hardware work

- Firmware is immutable in this project. Never run a firmware updater, write a firmware image, or modify firmware partitions. If a proposed experiment requires that, stop and explain the conflict to Gustavo.
- The USB helper loader stages `libJit.so` temporarily at `/tmp/jiritsu`, mounted from `/dev/nflasha6` as writable VFAT, and deletes it immediately after execution. `/tmp_wbshd` is `tmpfs`. Do not describe this transport as fully RAM-only. The runner requires explicit `--allow-flash-staging` for live injection.
- Never patch dynamic IPC/heap RAM tables on CP (`0x00fe08a8..0x01171bxx`, `0x01903xxx`). Only patch verified static `.text`/`.rodata`/driver tables checked against `fx30_cp_dump.bin`.
- A power-switch OFF -> ON cycle with battery inserted resets CP to stock (`16:9`) while AP persists in `WBI/LIRO` (`3840x2560`). In that mixed state, recordings letterbox 16:9 inside 3:2 and standby LCD may briefly show a magenta strip at the bottom. Re-run `--opengate-pro` to restore CP (all 4 AP helpers are idempotent), or pull the battery for ~10s to return 100% to stock.
- `scripts/wbi.py` may zero only the first 512 B of `/dev/nflasha5` (the WBI warm-boot header), after a persistent backup and with explicit `--yes`. That node is the snapshot partition, not firmware; never extend the tool to any other `/dev/nflasha*` node or to a firmware image.
