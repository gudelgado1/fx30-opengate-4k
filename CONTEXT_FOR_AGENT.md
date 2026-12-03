# Sony ILME-FX30 (FW 6.01 / IMX684) — 4K Open Gate 3:2 Pro (`3840×2560`) — Agent Technical Handoff

> Read this document first before making any changes or starting follow-up work on Gustavo's FX30 Open Gate release.

## 1. Executive Summary & Current Status
This standalone folder (`fx30-opengate-4k-pro`) contains the **production, hardware-verified 4K Open Gate 3:2 (`3840×2560`)** release for **Sony ILME-FX30 (FW 6.01, BIONZ XR, IMX684 APS-C 6K sensor)**.

Every target feature is **hardware-verified with 0 dropped frames** on Gustavo's FX30 + Atomos external monitor:
- **Recording (`3840×2560`, 3:2, 0 drops, invisible dual-core seam at row 1280)** — clips actually recorded, not table coverage:
  - **XAVC HS 4K** (`23.98p`) — in PAL the HS menu offers only `50p`/`100p`; in NTSC `23.98p`/`59.94p`/`119.88p`. There is no HS `25p` or HS `29.97p`
  - **XAVC S 4K** (`23.98p`, `25p`, `29.97p`) — `25p` requires the `NTSC/PAL Selector` on PAL
  - **XAVC S-I 4K All-Intra** (`23.98p`, `25p`, `29.97p`, dual-core `r1=1280`, AVC Level `60`)
  - **XAVC S-I DCI 4K** (`4096×2160`, `24.00p`) — not supported: never validated, does not work
- **Monitoring & UI**:
  - **Camera 4:3 LCD**: true 3:2 letterbox (`640×428` at `(0, 26)`), zero artifacts, retains 3:2 across HDMI plug/unplug.
  - **Clean HDMI (`HDMI Info. Display = Off`)**: true 3:2 pillarbox (`1620×1080` in 1080p, `3240×2160` in 4K).
  - **Cinema Line HDMI (`HDMI Info. Display = On`)**: true 3:2 pillarbox inside the Cinema OSD bars (`1216×810` in 1080p, `2428×1620` in 4K, pixel-symmetric left/right margins, zero overlap with top/bottom status bars).
  - **AF & Tracking on HDMI**: `Spot`, `Center Fix`, `Expand Spot`, `Zone`, `Wide`, and Real-time Tracking all display immediately on first HDMI plug and track cleanly.
  - **DMM pool**: expanded `0x57f` pool (`23.53 MB` → `28.50 MB`) removes the STBY bottom black strip + purple/white line in `XAVC S-I 4K 23.98p`.

---

## 2. Hard Safety Rules & Constraints
1. **Never modify NAND firmware partitions.** Never run a firmware updater or flash image.
2. **Flash staging disclosure**: USB injection stages `libJit.so` temporarily at `/tmp/jiritsu` (writable VFAT on `/dev/nflasha6`) and deletes it right after execution. `/tmp_wbshd` is `tmpfs`. The runner requires `--allow-flash-staging` explicitly.
3. **Never patch dynamic CP IPC/heap RAM tables**:
   - `0x00fe08a8..0x00fe0ea8`, `0x011638xx`, `0x0116a8xx`, `0x011719xx` are **live double-buffered IPC receive buffers** overwritten by AP GUI messages (`0x0065a1e6`) whenever `HDMI Info. Display` toggles (`(80,60,480,360)` when On vs `(0,0,640,480)` when Off). Patching them causes pre-check mismatches and LCD regressions.
   - `0x019039f4` is RTOS heap (`0xa5a5a5a5` poison). Never touch it.
4. **Power-switch / Warmboot (`WBI/LIRO`, `warm.mode=2`) behavior (hardware-proven)**:
   - Turning the camera **OFF → ON** via the power switch with battery inserted **resets CP to stock (`H=3348`, `outsz=3840×2160`, LCD `16:9`)** while **AP (`libmpr.so`/`libav.so`) persists in RAM (`3840×2560`)**.
   - Recording in that mixed state produces a `3840×2560` file with top/bottom 200 px black bars (16:9 letterboxed inside 3:2).
   - **To restore Open Gate after OFF → ON**: simply re-run `--opengate-pro` (all 4 AP helpers are idempotent and report `NOTHING TO DO` if already applied, then re-apply CP `v7` + `dmmwb`).
   - **To return 100% to stock**: remove the battery for **~10 seconds** to clear both AP WBI and CP.
5. **5.7K (`5760×3840`) was intentionally retired**:
   - Hardware tests proved BIONZ XR Long-GOP encoder drops ~20% frames (`19.1 fps` effective across 260M 4:2:2, 260M 4:2:0, and 50M 4:2:2), `XAVC S-I` hits a DMM pool conflict, and 5.7K is only a 2nd-stage scaler upscale of the ~4.3K front-end image (no extra optical detail over `3840×2560`).

---

## 3. Folder Inventory & Binary Manifest

| File | Role | Size | SHA-256 |
|---|---|---:|---|
| `bins/libJit_level19_fx30og_v5.so` | AP helper: `23.98p` & `25p` XAVC HS/S + 5-row dual-core `libmpr.so` (`T2`) + `0x3926E8` two-core order | 25,960 B | `f693d89abca68ffae1d64d159d12c1230e23a0413ddb3502621b6786c3316305` |
| `bins/libJit_level19_fx30_30p_v2.so` | AP helper: `29.97p` XAVC HS/S (identical `T2` & `0x3926E8` order for idempotent composition) | 25,960 B | `4c1f4dbc26257b32c3da5a0178ca2b73707c1db6e912563d0d41aa0221f4e66f` |
| `bins/libJit_level19_fx30_si_2560_v1.so` | AP helper: `23.98p`/`25p`/`29.97p` XAVC S-I 4K All-Intra (`T1=94/132`, all 15 S-I keys `105204..105209, 105217..105219, 205204..205209`, `r1=1280`, AVC level `60`, full 19-slot `T2`) | 25,960 B | `959839a1ad645e2073e5444247df64b643453b052d5e2112ca523431ab0fb5e6` |
| `bins/libJit_level19_fx30_24p_4k_v1.so` | AP helper: gap-fill for the 18 four-K XAVC HS/S `23.98p`/`25p` mode records `fx30og_v5` never patched (`T1=76/132`: 4 fixed + 4 sites × 18 keys) | 25,960 B | `64478fdecce32dacba8069489064477eabfcdca9c7903a2c46653ec168f3dfa7` |
| `bins/fx30_cp_30p_v7.so` | CP helper: IMX684 `5952×3968` readout, `M2/M4` native `div=2` (`29.97p`), `outsz=3840×2560`, LCD 3:2, Clean HDMI 3:2, Cinema OSD HDMI 3:2, HDMI AF/Tracking visibility (561 entries across 15 static CP 4KB pages) | 12,896 B | `ce6a593020a4d369b2ae67840e2bbb9575ba9db62c725c243cee757947618dad` |
| `bins/fx30_dmmwb_safe_v2.so` | CP helper: expands 2× `0x57f` DMM units `23.53 MB → 28.50 MB` and steers 3rd unit to `0x8fe` (`1.00 MB`, total `58 MB ≤ 71 MB` parent `0x6fa`) | 4,744 B | `454941d7d03073212d3972b70c7363ed2d0cca484689038cdb5123cd671d0f3b` |
| `bins/fx30_read_probe_v2.so` | CP read-only probe (`--probe` in Movie mode, dumps `1024 B` active imager/P2S/outsz/LCD state) | 5,832 B | `43c0ec9d8b976b70863859d8c7f4ede0f6324cdd536b66904cad35603d4f1cb7` |

- `run_fx30_opengate.py` / `RUN_FX30_OPENGATE.command` — single-session USB injector & interactive macOS launcher.
- WBI tool binaries (separate from the 7 Open Gate helpers): `bins/fx30_wbi_hdr_v1.so` (read-only header dump), `bins/fx30_wbi_hdrp_v1.so` (same + persistent backup), `bins/fx30_wbi_qa_v1.so` (pre-clear gate: header + partition + `appFw.so` digest), `bins/fx30_wbi_clear_v1.so` (persistent backup + clear), `bins/fx30_wbi_restore_v1.so` (restore); SHAs in `bins/WBI_SHA256SUMS.txt`.
- `sources/` — exact `.c` sources for all 3 CP helpers (`fx30_cp_30p_v7.c`, `fx30_dmmwb_safe_v2.c`, `fx30_read_probe_v2.c`) plus `fx30_wbi_v1.c` (freestanding WBI header tool).
- `builders/` — Python generator/compiler scripts (`build_cp_30p_v6.py`, `build_cp_30p_v7.py`, `build_fx30_si_2560.py`, `build_fx30_24p_4k_v1.py`, `build_wbi_v1.py`). Note: rebuilding CP binaries requires the reference FX30 FW 6.01 CP dump at `logs/fx30_cp_dump.bin` (`BASE = 0x000C0000`, not committed to git) plus `clang` and `zig`. The AP helpers are pure byte-splices of a prebuilt `libJit` base and only need the live `av-cam.bin` probe (`FX30_PROBE=<path>` to override the default search).
- `scripts/` — `verify_ap_composition.py` (offline AP-helper composition gate), `compare_probes.py` (compares AVWN tables across two probe dumps), `qa_verify_clip.py` (verifies MP4 resolution, timestamps, drops, dual-core seam), `fix_mp4_2560.py`, `wbi.py` (WBI header read/backup/clear/restore; see §5.4), `dump_diff.py` (§5.7), `diag_fx30.py` (firmware + WBI + `/setting` bundle; see §5.8) and `body_id.py` (AP2/E38 identity from `/setting/Backup.bin`; see [`studies/body-id.md`](studies/body-id.md)).
- `studies/` — index and write-ups for the side investigations (WBI header, body fingerprint, `cpdump`, dump diff, firmware-vs-state diagnosis, `defdet`, grid probe, `av-cam` tables). The code stays in `scripts/`, `sources/`, `bins/` and `builders/` so the distribution bundles keep working.
- `kit/` & `.venv/` — PMCA-RE USB service transport and isolated Python virtualenv with `pyusb`.

---

## 4. Architecture & Exact Patch Map

### 4.1 AP Helpers (Linux `aarch64` — `libmpr.so` & `libav.so`)
All 4 AP helpers (`fx30og_v5`, `fx30_24p_4k_v1`, `fx30_30p_v2`, `fx30_si_2560_v1`) run sequentially inside **1 USB service session** and share:
- **Dual-core `A0-unit` ordering (`0x3926E8`)**: `[0x477, 0x486, 0x474, 0x47a]` — critical to prevent red-screen crashes in `XAVC S-I 4K` All-Intra.
- **Full 5-row `T2` (`libmpr.so`)**: covers `comb[0,2,5,7,9]` (`0x2CB216` etc.) and `wtr[0,2,5,7,9]` (`0x2E0BB6..0x2E0CB2`). Missing `comb[9]`/`wtr[9]` caused `XAVC S-I` REC crashes in earlier builds.
- **`XAVC S-I 4K` (`fx30_si_2560_v1`)**: `r1=1280` (half of 2560 for 2-core tile split) and AVC Level `60` (required for `3840×2560` macroblock/bitrate compliance).
- **`XAVC HS/S 23.98p` coverage (`fx30_24p_4k_v1`)**: `av-cam.bin` keys carry the real frame rate at `+0x78`. At `24` there are **30** four-K S/HS mode records; at `30` there are **14**. `fx30og_v5` only ever patched **12** of the 24 fps ones while `fx30_30p_v2` patched **14/14** of the 30 fps ones — the only structural asymmetry between "29.97p never breaks" and "23.98p can come back 16:9-in-3:2 after a codec-family switch". The 24 fps records come in twins that are byte-identical apart from the key id and three variant fields — `-0x18` (u8), `+0x36` (u16) and `+0x3f` (u8), all key-relative; `+0xe8` is the next record's `+0x08`, not a field of this record — and `fx30og_v5` covers only one twin of each pair: e.g. `101607` is patched while its duplicate `101613` is not. `fx30_24p_4k_v1` patches the missing **18** with the identical four-site template (`ds+0x58` u16, `pf-0x1a` u16, `pf+0x18` u32, `pf+0x6c` u16, all `2160 → 2560`), so `12 + 18 = 30/30`. The full 30 + 14 export with the variant bytes is in `docs/av-cam-fps-sets.md`. The key sets are disjoint and no site is written twice with a different target, so composition stays idempotent in any queue order.

### 4.2 CP Helper (`fx30_cp_30p_v7.so` — ARM Thumb-2 RTOS, `BASE = 0x000C0000`)
All **561 entries** live in **15 static 4KB CP pages** (limit 64) with strict dump pre-check and readback verification:
1. **Sensor & ISP geometry (`5952×3968`, 3:2 full height)**:
   - `Mode2_L` (`0x00c79446..0x00c79fec`) & `Mode2_R` (`0x00c79ffe..0x00c7aba4`): height `3348 → 3968`, `cropV 406 → 96`, scaler ratios (`+0x784: 5625 → 6667`, `+0x78c: 5727 → 3726`).
   - Imager driver tables `M2, M4, M5, M6, M7` (`0x00e027f0..`, `0x020d9664..0x020d9e9e`): `height=3968`, `S3=2020`, `S10=82`, `vratio=27/32`.
   - `TG_Node` P2S Col1 registers (`0x01038d5d..0x01038de9`): `VBLANK=177`, `Active=1990 (3968 lines)`, `PDAF_start=2`, `PDAF_len=41`, `reg19=48`.
   - Native `30p` (`29.97003 Hz`) via `div=2` on `M2/M4` (`0x00d11090`, `0x00d110c8`, `DrvM2/DrvM4` `VMAXh=3528`, `e8=8542`).
   - ISP `outsz` (`0x0155d43c`, `0x0155d444`): `3840×2160 → 3840×2560` (`0x0a000f00`).
2. **LCD 3:2 & Clean HDMI 3:2 pillarbox (VDF `0x001e2ce8` & `0x001e3024`)**:
   - `0x001e2cec`: `0x2000d101 → 0x2000e001` (`bne → b`, lets `(HDMI 16:9, Movie)` consult fit table).
   - `0x001e2d40`: `0 → 2` (HDMI 16:9 + Movie 3:2: `fill → pillarbox` = `1620×1080` / `3240×2160`).
   - `0x001e303c`: `TBB 0x07 → 0x03`, `0x001e3048/4c`: `16:9 → 3:2` (`mov.w lr,#2`, `movs r0,#3`) for 4:3 LCD true 3:2 letterbox (`640×428`).
3. **Cinema Line HDMI (`HDMI Info. Display = On`) 3:2 pillarbox (42-byte static Thumb-2 patch in VDF `0x001e3114` at `0x001e322a..0x001e3255`)**:
   - Triggers **only** when `r10 == 4` (HDMI) **and** `[sp, #0x2c] == 0x016801e0` (`sub.w == 480 && sub.h == 360`, Movie Cinema OSD).
   - Computes `out.w = (out.h * 3) >> 1` and `out.x = (disp_W - out.w) >> 1` right before the stock alignment/black-bar stage (`0x001e3256`):
     - In 1080p: `(352, 135, 1216, 810)` — exact 3:2 (`1.501:1`), `352 px` symmetric bars, zero overlap with top/bottom Cinema OSD text.
     - In 4K: `(706, 270, 2428, 1620)` — exact 3:2 (`1.499:1`), `706 px` symmetric bars.
   - Leaves LCD, EVF, Clean HDMI, Stills, Menu, Fn, and Playback 100% untouched.
4. **AF & Tracking box visibility on LCD and HDMI**:
   - LCD 4:3 tables (`0x00de78f4..0x00de7a38`): `16:9 (0,60,640,360) → 3:2 (0,26,640,428)`.
   - HDMI AF/Tracking guard bypass (3× 2-byte static `.text` patches when `display == HDMI`, `r0 == 2`):
     - `0x001284e6` (`cpActAfWindow`): `0xd002 (beq 0x1284ee) → 0xd07e (beq 0x1285e6 = return 1)`
     - `0x00128c9c` (`cpActAfWindowRemoteSend`): `0xd002 (beq 0x128ca4) → 0xd07d (beq 0x128d9a = return 1)`
     - `0x00129462` (`cpActTrackingFrame`): `0xd002 (beq 0x12946a) → 0xd07e (beq 0x129562 = return 1)`
   - Because `0x00128708` maps sensor AF coordinates dynamically via `0x005dd42e` (live display rect), all focus modes (`Spot`, `Center Fix`, `Expand Spot`, `Zone`, `Wide`, `Tracking`) align automatically with both Clean HDMI (`1620×1080`) and Cinema OSD HDMI (`1216×810`). Menu/Playback hiding (`0x005dd5ea` inside `0x005d9052`) runs before `0x00128438` and remains untouched.

### 4.3 DMM Helper (`fx30_dmmwb_safe_v2.so`)
- `0x02080860` & `0x02080874`: `0x01788700 (23.53 MB) → 0x01c80000 (28.50 MB)`
- `0x02080884` & `0x02080974`: key `0x57f → 0x8fe`, `0x02080888 → 0x00100000 (1.00 MB)` (total `58.0 MB ≤ 71.0 MB` parent `0x6fa`).
- Zero byte overlap with `fx30_cp_30p_v7.so`.

---

## 5. Hardware Verification Evidence Summary

Clip numbers on the card are recycled between sessions: `C1357` was a 5.7K HEVC
experiment in one session and a different clip later. Key evidence to the file's
own `ffprobe` output and mtime, never to the number alone.

The side studies that are not part of the patch itself (WBI header, body
fingerprint, body identity, `/cp` copies, dump diff, firmware-vs-state
diagnosis, `defdet` table, grid probe, `av-cam` table export) are indexed in
[`studies/README.md`](studies/README.md); each page links back to the sections
below.

### 5.1 Recording integrity — verified on hardware 2026-11-29

Build: `fx30_24p_4k_v1` SHA-256 `64478fde…`, loaded via `--opengate-pro`
(`ap_queue = fx30og_v5, fx30_24p_4k_v1, fx30_30p_v2, fx30_si_2560_v1`;
`cp_queue = fx30_cp_30p_v7, fx30_dmmwb_safe_v2`).

Method: decode one frame with `ffmpeg -ss 1 -frames:v 1 -pix_fmt gray`, take the
mean of each row. A healthy `3840×2560` Open Gate frame has image content down to
row `2559`. A broken one ends near row `2154`, followed by black and a pink band
at rows `2166..2219`.

| clip | codec | fps | measurement |
|---|---|---|---|
| `C1382` | XAVC S-I | 29.97p | `last_img=2559`, `0` dark rows |
| `C1383` | XAVC S-I | 23.98p | `last_img=2559`, `0` dark rows |
| `C1384` | XAVC S-I | 29.97p | `last_img=2559`, `0` dark rows |
| `C1385` | XAVC S-I | 23.98p | `last_img=2559`, `0` dark rows |
| `C1386` | XAVC S-I | 29.97p | `last_img=2559`, `0` dark rows |
| `C1387`–`C1397` | XAVC S-I | 23.98p | `last_img=2559`, `0` dark rows |
| `C1398`–`C1400` | XAVC S | 23.98p | `last_img=2559`, `0` dark rows |
| `C1401`–`C1402` | XAVC HS | 23.98p | `last_img=2559`, `0` dark rows |
| `C1378`, `C1379` | XAVC S | 29.97p | `last_img=2559`, `0` dark rows |

`C1385` → `C1386` → `C1387` is the `23.98p → 29.97p → 23.98p` round trip that
used to leave the tail of the frame unfilled, and `C1398`–`C1402` cover the
S-I ↔ S/HS codec-family switch. All three codec families record full
`3840×2560` at `23.98p`, so the switch trigger is gone: `0` broken clips among
the `23` in-scope clips on the card.

The table above is the NTSC session. The `25p` clips are on the card
(`/Volumes/Untitled/M4ROOT/CLIP/C1412`–`C1415`) and were measured, not inferred:
all four are `3840×2560` with `r_frame_rate=25/1`. They cover `XAVC S 4K`
4:2:2 10-bit 140M, 4:2:0 8-bit 100M and 60M, and `XAVC S-I 4K` 4:2:2 10-bit
250M. `25p` requires the `NTSC/PAL Selector` on PAL; `23.98p` requires NTSC.

What cannot be recorded at all is `XAVC HS 4K` at `25p` or `29.97p`. In PAL the
HS menu offers only `50p` and `100p`; in NTSC only `23.98p`, `59.94p` and
`119.88p` (Sony Movie Settings). The `30/30` and `14/14` figures below are
`av-cam`/`libmpr` table coverage, not clips: covering a mode record is not the
same as having recorded that mode.

`24.00p` is not supported. It exists only in `XAVC S-I DCI 4K` (`4096×2160`),
it was never validated, and it does not work with this patch. The `+0x78 == 24`
table set is `23.98p`, not `24.00p`.

#### Measured codec matrix (`ffprobe`, all `3840×2560`)

| clip | codec | `r_frame_rate` | `pix_fmt` | profile / level | stream bitrate | nominal |
|---|---|---|---|---|---|---|
| `C1401`, `C1402` | XAVC HS 4K | `24000/1001` | `yuv422p10le` | HEVC Rext L150 | 97, 99 Mbps | 100M 4:2:2 10-bit |
| `C1398`–`C1400` | XAVC S 4K | `24000/1001` | `yuv422p10le` | H.264 High 4:2:2 L51 | 97–99 Mbps | 100M 4:2:2 10-bit |
| `C1383`, `C1385`, `C1387`–`C1397` | XAVC S-I 4K | `24000/1001` | `yuv422p10le` | H.264 High 4:2:2 Intra L60 | 227–228 Mbps | 240M 4:2:2 10-bit |
| `C1378`, `C1379` | XAVC S 4K | `30000/1001` | `yuv422p10le` | H.264 High 4:2:2 L51 | 140 Mbps | 140M 4:2:2 10-bit |
| `C1382`, `C1384`, `C1386` | XAVC S-I 4K | `30000/1001` | `yuv422p10le` | H.264 High 4:2:2 Intra L60 | 285 Mbps | 300M 4:2:2 10-bit |
| `C1412` | XAVC S 4K | `25/1` | `yuv422p10le` | H.264 High 4:2:2 L51 | 140 Mbps | 140M 4:2:2 10-bit |
| `C1413` | XAVC S 4K | `25/1` | `yuvj420p` | H.264 High L51 | 97 Mbps | 100M 4:2:0 8-bit |
| `C1414` | XAVC S 4K | `25/1` | `yuvj420p` | H.264 High L51 | 57 Mbps | 60M 4:2:0 8-bit |
| `C1415` | XAVC S-I 4K | `25/1` | `yuv422p10le` | H.264 High 4:2:2 Intra L60 | 236 Mbps | 250M 4:2:2 10-bit |

Stream bitrate is `ffprobe`'s `bit_rate`; nominal is the camera's
`Record Setting`. Two measured facts worth keeping:

- `23.98p` measures `24000/1001`, not `24.00`; the `+0x78 == 24` set is the
  table set shared by `23.98p` and `25p`.
- the HS open-gate stream declares HEVC level `5.0` (`L150`), while
  `3840×2560` exceeds the level-5.1 `MaxLumaPs` (`8,912,896`); level `5.2`
  (`9,830,400`) is the first that fits. The S-I path needed the analogous AVC
  bump (`51 → 60`) because `38,400` MBs exceed the level-5.1 limit of
  `36,864`. The HEVC level record is therefore a candidate for the 50p 4:2:2
  restart, not a proven cause.

The same dumps prove the mechanism, not just the symptom. `scripts/compare_probes.py`
compares the `AVWN` table (base `0x380000`, `0x60000` bytes) of the `29.97p` dump
against the `23.98p` dump:

- all `30` keys of the `23.98p`/`25p` table hold `2560` in every patched site,
  `0` hold `2160`, `0` are mixed;
- all `14` keys of the `29.97p` table hold `2560`, none `2160`;
- **`0` raw bytes differ** between the two states.

So the gap-fill is not re-derived on a switch: it is static table data that is
identical in both states, which is why switching fps cannot undo it.

(`C1354`–`C1370` are HEVC `3840×2160` 60p clips from a different experiment and
are out of scope; the software decoder rejects their Rext profile, which is not a
recording defect.)

### 5.2 LCD strip after a mode switch — stale CP state, not a build defect

Observed **once**, in the session of `2026-11-29` that produced `IMG_2006.HEIC`:
right after a mode change the LCD showed, for about `0.5 s`, a bright magenta
strip inside the live view, then converged to a clean frame. It is absent during
REC and never reaches the recorded file.

It is **not** a per-switch event. `IMG_2015.MOV` (portrait `1080×1920` at `120 fps`,
`5023` frames = `41.9 s`) records several format switches — `File Format` across
XAVC HS 4K / S 4K / S-I 4K and `Rec Frame Rate` between `23.98p` and `29.97p`,
with Open Gate active (live view measured `~1.44` in the tilted frame, i.e. `3:2`
under perspective) — and the strip appears in **zero** frames. The same scan on
`IMG_2013.MOV` is also empty. The detector was validated on the two known
positives it must find: it fires on the strip in `IMG_2006.HEIC` and on the
magenta `AF/MF` sidebar icon in the camera menu (the only magenta in `IMG_2015`,
`7.58..8.74 s`, `24 px` run at the left edge of the panel — a menu icon, not the
artifact).

Measured from that photo of the panel (`IMG_2006.HEIC`, `23.98p` STBY), in the
photo's own pixel coordinates (portrait `3024×4032`, then reduced to `620` wide
for the scan) — not from a rescaled render, which was the first, wrong attempt:

- the live-view rectangle spans rows `258..548` (`290` rows) and columns
  `115..488`;
- the strip is rows `492..498` (`7` rows, `2.4%` of the height) at `81%` down;
- horizontally it spans roughly columns `123..292` of `115..488`, the left half
  only, with the saturated core at `135..266`.

Compare with the broken recorded files: the pink band is rows `2166..2219` of
`2560` = `54` rows, `2.11%` of the height, at `84.6%`. The strip's height ratio
(`2.4%` vs `2.11%`, i.e. `7` rows of `290` vs `6.1`) matches within one pixel,
and `84.6%` reading as `81%` is explained by the perspective of a hand-held photo
of a tilted panel, which compresses the bottom of the frame more than the top.
Left-half-only matches `C1380`; `C1381` had it full width, and that difference is
the dual-core split — one encoder core lagging.

Interpretation (hypothesis, not proven): the panel was showing a `2560`-row
surface while it was being written. Rows above the strip are the new frame, the
strip is the unwritten gap at the old `2160` boundary (uninitialised chroma reads
as magenta), and the rows below still hold the *previous* frame. Because the scene
is static in the photo, the stale rows below look like ordinary image, which is
why the defect read as a thin line and not as a black tail.

Why no table patch removes it — checked, not assumed. Comparing the probe dumps
of the `29.97p` state and the `23.98p` state
(`fx30_57k_probe_20261129T180737.bin` vs `…T180950.bin`):

- `0x0155d43c` and `0x0155d444` (ISP `outsz`) hold `0x0a000f00` = `3840×2560` in
  **both** states, so the patched value survives a mode switch;
- no packed `3840×2160` record (`0x08700f00`) exists anywhere in the `34` CP
  pages in either state, and the three packed `3840×2560` records are identical
  in both (`0x0155d43c`, `0x0155d444`, `0x015ceb0e`).

The steady-state configuration is therefore correct on the CP side whenever the
patched stack is fully applied, so a table patch has nothing to correct here.

Status: resolved operationally, no patch involved. The strip appeared in a session
whose stack state was mixed — the AP producing `3840×2560` while the CP display
path was not in the patched state. A stock reset (which returns the CP to `16:9`
and leaves the AP patched) followed by a full re-apply of the current script
produces a consistent stack, and the strip does not reproduce: `IMG_2015.MOV`
shows several format switches with zero occurrences.

Operational rule, therefore: if the LCD shows a magenta strip at the bottom of
standby, the CP state is stale — re-run `--opengate-pro`; do not record in that
state. This is the same rule already documented for the power-cycle case.

If it comes back with a demonstrably consistent stack, the cheap discriminating
test is HDMI vs LCD at the same instant after a switch: if the strip also appears
on a clean-HDMI feed, the race is upstream of the display (ISP/encoder writer) and
no display patch can help; if HDMI stays clean while the LCD tears, the lag is in
the LCD path, whose geometry the CP helper already patches (`0x001e2d3c` LCD fit,
VDF rects), and a table fix there becomes plausible.

### 5.3 Verified in earlier sessions (re-check if the CP helper changes)

- HDMI Clean 3:2 (`1620×1080`), HDMI Cinema OSD 3:2 (`1216×810`), LCD 3:2 across
  HDMI plug/unplug, and HDMI AF (`Spot`/`Center Fix`/`Expand Spot`/`Zone`/`Wide`/
  Tracking) + REC with HDMI connected: hardware-verified on FX30 + Atomos with
  `fx30_cp_30p_v7.so`.
- STBY bottom artifact in `XAVC S-I 4K 23.98p`: eliminated with
  `fx30_dmmwb_safe_v2.so`.

### 5.4 WBI header tool (separate from Open Gate)

`scripts/wbi.py` reads/backs up/clears/restores **only** `/dev/nflasha5[0..511]`.
It exists because a reverted `appFw.so` can still be shadowed by the WBI
snapshot; `clear` invalidates the snapshot so the next cold boot reads NAND.
`hdr` is read-only; `clear`/`restore` require `--yes` plus
`--allow-flash-staging`.

Provenance:
- Header layout (88 B: magic at 0, then u64 fields at 8/16/24/32/40/48/56/64/72/80)
  and clear/restore semantics: `Himpq/FireHydrant` `wbi/native/wbi_{hdr,clear,restore}_block.c`,
  same Jiritsu/libJit channel (A6700).
- FX30 partition `nflasha5` = `/wbi`, 314,572,800 B, magic `WBI2`
  (fx30-senser-map `docs/13-flash-layout.md`, `docs/19`, `docs/37`).
- Local payload reuses the proven constructor + `-Wl,-soname,libJit.so` +
  `.init_array` pattern; `builders/build_wbi_v1.py` verifies ELF64/AArch64,
  `.init_array`, SONAME and no `PT_GNU_RELRO`.

**Measured on a stock FX30, 2026-11-30** (`hdr` only, no writes to nflasha5;
512 B dump `logs/wbi_hdr_20261130T130100Z_99dd864e.bin`,
sha256 `99dd864e6176571de4ef81a789e0ff55d0ae878ba9e6936705273c34ba7861ad`):

```
00000000: 5742 4932 0000 0000 8105 0000 0000 0000  WBI2............
00000010: 0000 0000 0000 0000 f067 4a00 0400 0000  .........gJ.....
00000020: 2402 0620 0000 0000 0002 0000 0000 0000  $.. ............
00000030: 00f0 870c 0000 0000 0000 0000 0000 0000  ................
00000040: 0000 0000 0000 0000 0f0f 0f0f 0000 0000  ................
00000050: 00b0 280e 0000 0000                      ..(.....
```

| Field | FX30 measured | A6700 reference |
|---|---|---|
| `magic` | `WBI2` | `WBI2` |
| `sections` | **1409** (`0x581`) | 1314 |
| `flag` | 0 | 0 |
| `resume` | `0x04004a67f0` | — |
| `dver` | `0x20060224` | — |
| `sector` | 512 (`0x200`) | 512 |
| `rdata` | `0x0c87f000` | — |
| `kstart` / `ksize` | 0 / 0 | — |
| `kcksum` | `0x0f0f0f0f` | — |
| `odata` | `0x0e28b000` | — |
| bytes 88..511 | all zero | all zero |

Conclusions from the measurement:
- The 88 B layout and `sector_size=512` hold on the FX30, so both `clear`
  guards (magic, sector) pass on this body.
- `sections` is per-build, not constant (1409 vs 1314). A header from another
  body is therefore **not** a valid restore source, even for another FX30.
- `rdata` + `odata` = 447,783,912 B exceeds the 314,572,800 B partition, so at
  least one is an offset, not a size. Open question; do not treat the published
  `r_data_size`/`o_data_size` naming as verified.
- `kcksum=0x0f0f0f0f` with `kstart=ksize=0` looks like erased-flash fill, i.e.
  the kernel-section semantics described for the A6700 may be unused here.
  Inference only.

**Write path proven on the same body, 2026-11-30.** `restore --from-camera`
wrote the identical 512 B back to `nflasha5[0..511]` and verified it:

```
backup_read=512 magic=57424932
write=512
fsync=0
read2=512
match=1 diff=0
RESULT=OK
```

The content was bit-identical to what was already there, so the snapshot
semantics did not change and the bootloader sees the same header. This rules
out "block device is read-only for this process" and "fsync is rejected" on the
FX30. By itself it does not test the bootloader's reaction to an actually-zeroed
header; the cold-boot test below does.

**Pre-clear gate (`scripts/wbi.py qa`).** Read-only. One payload run checks:
`nflasha5` magic and `sector_size`, the `nflasha5` byte size (expects
314,572,800), that `/usr/lib/appFw.so` is an ELF64 AArch64 file, and its
SHA-256. The host re-verifies that the camera-side backup equals the freshly
read header. Verdict is **GO** only when the digest is listed in
`bins/APPFW_SHA256.txt`, i.e. the exact file the next cold boot would read is a
recorded stock file. Anything else is NO-GO.

After the cold-boot proof below, the payload also reports `header=cleared` when
the first 512 B are all zero, and the host treats that as a healthy end state
(`GO`, "nothing to clear") instead of failing on the missing `WBI2`. A header
that is neither `WBI2` nor all zero (`header=unknown` or `bad_sector`) is still
NO-GO, because the tool cannot reason about it.

The digest is computed in the payload by `sources/sha256_freestanding.h`, which
is verified against `shasum -a 256` on the host (`builders/test_sha256.c`) for
0/3/55/56/63/64/65/512/1e6-byte inputs before any build. The verdict logic is a
pure function (`evaluate_qa`) with its own offline asserts.

Measured on the stock FX30, 2026-11-30 (read-only):
`/usr/lib/appFw.so` = 79,032,104 B,
sha256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`.
That matches `fx30map/README.md:127` (79,032,104 B / `72d9136f…b24883`),
extracted independently from the official firmware package, so the reference in
`bins/APPFW_SHA256.txt` has two independent sources.

**Gate result on the stock body, 2026-11-30: GO.** All eleven checks passed in a
single run: `nflasha5` = 314,572,800 B, `WBI2` / `sector=512`, header SHA-256
`99dd864e…7861ad` (unchanged across five reads), `/usr/lib/appFw.so` = ELF64
AArch64, 79,032,104 B, stock digest, and the camera-side backup identical to the
fresh header. On this body the `clear` can only drop a warm-boot snapshot; the
file content the next boot reads is the stock `appFw.so`.

**Clear executed on the stock body, 2026-11-30 13:21 UTC.** The payload backed
up, verified the backup by re-reading it, wrote 512 zero bytes at offset 0,
`fsync` returned 0, and the readback was all zero:

```
backup=ok backup_read=512 backup_verify=1
write=512 fsync=0 read2=512 zero=1
RESULT=OK
```

Host and camera copies of the original header both hash to
`99dd864e…7861ad` (`logs/wbi_backup_20261130T132139Z_99dd864e.bin`). The
cold-boot result was not yet known when this was written.

**Cold boot with a zeroed header, proven on the FX30, 2026-11-30.** After the
clear, the camera was powered off, the USB-C cable disconnected, the battery
removed for at least 30 s, then booted with the battery. It reached the normal
shooting screen. A read-only `hdr` on that boot returned:

```
magic=00000000
RESULT=NOT_WBI2
```

and the host decoded every field (`sections`, `flag`, `resume`, `dver`,
`sector`, `rdata`, `kstart`, `ksize`, `kcksum`, `odata`) as 0, with
`nonzero_after88=0`. The 512 B hash
`076a27c79e5ace2a3d47f9dd2e83e4ff6ea8872b3c2218f66c92b89b55f36560` is the
SHA-256 of 512 zero bytes, i.e. the clear survived the boot and the bootloader
did not rebuild the snapshot.

What this establishes on hardware: the FX30 bootloader does not require `WBI2`,
does not reject an erased header, and does not restore the old snapshot at boot
— it reads the file layout from NAND. The first boot after the clear took
noticeably longer than usual; a plausible cause is rebuilding/validating the
layout without the cache, but that is an inference, not a measurement.

**`qa` on the cleared body, same day.** With `header=cleared`, `persist=skipped`
and the header still all zero, the gate returned GO with "nothing to clear";
`/usr/lib/appFw.so` was still 79,032,104 B with the stock digest
`72d9136f…b24883`, and the 512 B dump hashed to `076a27c7…f36560` again. So
`qa` is now exercised on hardware in both header states.

First hardware QA run failed with `appfw_read=0` and the SHA-256 of the empty
string: `lseek(SEEK_END)` left the file position at EOF and the hash loop used
`read()`. Fixed to `pread` with explicit offsets; the host now also rejects the
empty-input digest and checks `appfw_read == appfw_size`.

Two host-side bugs surfaced in this run and are fixed:
- `parse_kv` split on the first `=` only, so `match=1 diff=0` became
  `match="1 diff=0"` and a successful restore was reported as failed. There is
  now a regression assert using the exact hardware output.
- `restore` used to upload the header through `SET_FILE2`; that path is no
  longer used by default (`hdr --persist` + `restore --from-camera`).

Do not run `clear` on a body whose `appFw.so` state is unknown without a
recovery plan. A cold boot after clear takes the file layout from NAND; a
broken file can prevent boot.

**Distribution bundle.** `builders/build_dist.py` produces
`dist/FX30-WBI-Tool-<date>-macos.zip` (~43 MB): CPython 3.13 for arm64 and
x86_64 (python-build-standalone), pyusb / libusb-package / pycryptodomex /
importlib_resources installed into each interpreter's site-packages, and
`app/` with `scripts/wbi.py`, `run_fx30_opengate.py`, `kit/` and `bins/`.
The menu offers QA, clear, open-reports and exit; clear runs QA first, refuses
to continue on NO-GO, and also aborts when the header is already cleared.
hdr/restore stay reachable on the command line for the operator, not in the
friend-facing menu. Every session is mirrored to
`app/logs/relatorio_<timestamp>.txt`, which is the file the friend sends back.
The launcher and its two text files live in `builders/dist_files/`, so they can
be edited and shell-checked without touching the builder. Both interpreters run
`self-test` and `--verify-offline` before the zip is written, and the builder
writes a `.sha256` sidecar next to the zip. `--flavor cpdump` builds
`FX30-CP-Dump-<date>-macos.zip` instead: the launcher runs
`cpdump --out app/logs/cp_<timestamp>`, then zips that directory next to the
launcher as `cp_dump_<timestamp>.zip` and writes its own `.sha256`. It has no
menu and no QA gate, because copying /cp is read-only. `--flavor diag` builds
`FX30-Diag-<date>-macos.zip`: the launcher runs `diag_fx30.py collect` (see
§5.8), which reads appFw, the WBI header and /setting into one bundle, and
leaves `fx30_diag_<timestamp>.zip` next to the launcher. It also has no menu
and no QA gate; every layer it reads is read-only. The zip is not committed
(`dist/` is ignored).

### 5.5 Body fingerprint (`scripts/wbi.py fp`, read-only)

`fp` answers "is this body the same as the one I measured before?" without a
22 MB file dump: one payload run hashes the identity pieces and writes two small
text manifests, which the host stores under `logs/fp_<ts>_<digest8>.txt`.

Identity (part of the tree digest):
- `/usr/lib/appFw.so` size + SHA-256.
- The static CP pages already proven by the Open Gate patch
  (`sources/fx30_cp_30p_v7.c`, 561 patch entries → 14 candidate pages), read
  with `dmm_alloc` + `sen_dma_transfer`.
- Every file under `/cp` and `/lens`, size + SHA-256.

Not part of the tree digest (informational):
- Raw `/dev/nflasha8` and `/dev/nflasha18` SHA-256. They cover vfat free space
  and timestamps, which differ between two healthy bodies.
- `/proc/mounts` and a directory probe, dumped for context.

Two pages are excluded from the whole-page hash because their contents move on a
live camera, and the manifest declares each exclusion explicitly instead of
silently dropping it:

```
skip 020d9000 reason=runtime_dynamic
skip 0155d000 reason=isp_registers
```

`0x0155d000` was found the hard way: two runs on the same untouched body gave 13
identical pages out of 14, with only `0x0155d000` different. That address is the
ISP output-register window the patch writes (`0x0155d43c`/`0x0155d444`,
`0x08700f00 → 0x0a000f00`), so live register state leaks into a "static" page.
It is now excluded and the payload hashes 13 pages with 2 skips
(build prints `pages=13 entries=561`).

Measured on the stock FX30, 2026-11-30 (`logs/fp_20261130T223124Z_278b9893.txt`,
produced before the `0x0155d000` reclassification, so it lists 14 `p` lines):

```
appfw_size=79032104
appfw_sha=72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
cp_pages=14/14
skip 020d9000 reason=runtime_dynamic
raw /dev/nflasha8  67108864 e21da461e457ff4938069a13af0a4f3cd47799970d9802e0f6366eb223f9d117
raw /dev/nflasha18 20971520 3ca73a0b5ece32b2dbabbc3e96900064996a655589d6b468f6a83cd7f2d33859
dir_end /cp files=12 bytes=19891556
dir_end /lens files=1 bytes=262592
```

| Path | Bytes | SHA-256 |
|---|---|---|
| `/cp/cpapp-b.bin` | 17,220,776 | `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247` |
| `/cp/cpImg.dat` | 1,772,736 | `76af47a5f97470c396c9d0edc576e2bd31b808e8242d742f7722c6f9e90d91c9` |
| `/cp/nor_ldr.img` | 417,792 | `6bf9477993bf0d400e893e459b39c4de53d80a83b15fbdff43af8fa6ecb6c00d` |
| `/cp/OldAmtCL.bin` | 161,766 | `40d17dbba34f0a31d281db4b487ece12b9d518838faa26afca5f7fdb83d3062e` |
| `/cp/MIS.bin` | 119,296 | `4cd3e9bc3a0a4aec4793bff77e7ca4dccdba8637212cd632cdc5ecbe550daf98` |
| `/cp/DmmCfg.bin` | 43,904 | `7f89a964a49ce58eafea7059b2e70bf5864987fa58f526a7849db47789d2d9dc` |
| `/cp/mini_ldr.bin` | 40,752 | `3e774b77605b2ca392e30b5b2d103700426f8e72df54bece2162e629cc8dd05c` |
| `/cp/loader_spi.bin` | 39,184 | `314d372d0d2b9883c3b9dc04b40389edb3100e6d5ef529633cc427c3d0cab72e` |
| `/cp/SysSound.bin` | 33,920 | `10e6e39db9807828f6dfcc0dd879e9250a6626b4b1efd5f5e23621b6652b2b72` |
| `/cp/DGU.bin` | 24,336 | `39eeb6d572a060149194463507800ed66b866a20dceb8ed49b01a04eb6fb2ba7` |
| `/cp/pcie_phy_fw.bin` | 16,384 | `963669fdc92d57141fa41095ecd7c5a1b972162d2e699a702ebfc8b6c1ef64dc` |
| `/cp/tomco.txt` | 710 | `42f1785422bce152dbb21c4e82f42dd4b053a1729c7694e54b7cc9f118592722` |
| `/lens/lensfile.bin` | 262,592 | `49a08398bd47b917bc54497f247ef19fcb77df593610aea15e4ae0c466e24824` |

The largest file is 17.2 MB and the whole `/cp` tree is 19.9 MB, which is why
the copy tool below cannot read a file per `GET_FILE2` call.

`fp-diff` compares only the pages both manifests captured and reports the rest
as a coverage note, so a manifest from an older payload never turns into a fake
difference. Panel: identical → rc 0, one altered digest → rc 1, raw-only
changes → printed as informational, rc 0.

**Stability proven on the same body, 2026-11-30 22:49 UTC.** Two consecutive
runs, same payload build (`tool=48dd9db1d419719c…`), produced the same manifest
digest:

```
A: appFw=72d9136ff0ace1a1... pages=13 files=13 digest=d644ffe3bfc53e08... tool=48dd9db1...
B: appFw=72d9136ff0ace1a1... pages=13 files=13 digest=d644ffe3bfc53e08... tool=48dd9db1...
VERDICT: IDENTICAL on every page captured — appFw and all /cp + /lens file digests match
```

That is the evidence the two excluded pages were the only source of run-to-run
drift: with 13 of 14 pages hashed, back-to-back runs agree exactly, including
both raw partition digests.

`/cp` has no `cpapp-a.bin` on this body; the A6700 reference and the synthetic
test fixture both mention one, but the FX30 lists 12 files and `cpapp-b.bin` is
the only `cpapp`.

### 5.6 Copying a NAND vfat tree to the host (`cpdump`, read-only)

`sudo .venv/bin/python -I -B scripts/wbi.py cpdump --allow-flash-staging`
copies `/cp` to `logs/cp_<ts>/` without writing to NAND; another `--root`
lands in `logs/<root>_<ts>/` (`/setting` -> `logs/setting_<ts>/`). The source tree is
opened read-only and streamed into parts on `/tmp_wbshd` (tmpfs), so the only
flash write is the usual `libJit.so` staging on `nflasha6`.

Two measurements made the design:

- `GET_FILE2` returns a whole file per call and destroys the path afterwards, so
  a 19.9 MB tree needs several calls; but nobody has measured how large a file
  that call can return. The largest file read so far is ~13 KB.
- `O_DIRECTORY` (0x10000) is rejected by this kernel (`EINVAL 22`), so `/cp` is
  opened without the flag (`probe /cp o_directory=-22 plain=126 getdents=448`).

So the copy is two-phase. `mode=probe` writes `cp_probe.bin` of a requested size
with a known byte pattern; the host reads it back and compares byte for byte,
then repeats at 64 KiB → 256 KiB → 1 MiB → 4 MiB and keeps the largest size that
came back intact. `mode=copy` then splits the tree into parts of exactly that
size. A wrong guess therefore costs one probe, never a mangled copy.

Request, written by the host to `/tmp/jiritsu/cp_req.txt`:

```
mode=probe|copy
probe=<bytes>     probe size, clamped to 4096..16777216
part=<bytes>      part size, clamped to 4096..16777216
root=<path>       tree to copy, default /cp
```

Output, read back through the same file service:

```
/tmp_wbshd/cp_probe.bin    probe pattern
/tmp_wbshd/cp_part_<i>     the tree as one byte stream, split in order
/tmp_wbshd/cp_bundle.txt   part size/count, stream digest, per-file digest
/tmp_wbshd/cp_done         "D\n" once the manifest (or probe) is closed
```

Manifest:

```
FX30CPB1
root=/cp
part_size=1048576
parts=19
F /cp/DGU.bin 24336 <sha256> 0
...
F /cp/nor_ldr.img 417792 <sha256> 19401236
files=12
total=19891556
stream_sha=<sha256 of the concatenated files, in walk order>
RESULT=OK
end=1
```

The host slices the stream with the `F` offsets, checks every per-file digest,
recomputes `stream_sha`, and writes `MANIFEST.txt` + `SHA256SUMS.txt` next to the
files. `--fp logs/fp_....txt` cross-checks the copy against a measured
fingerprint, which is the way to prove the copy is byte-identical to the body.

Payload-side failure paths are explicit rather than silent: a tmpfs write error,
an unreadable file or hitting the 8192-part ceiling each produce an `e` line and
`RESULT=PARTIAL`, and the host refuses to save anything in that case. Stale parts
from an aborted run are purged at startup by scanning `/tmp_wbshd` once, so a
retry never re-reads a previous run's bytes.

Offline verification (no camera):
- `builders/test_cp_copy_sim.py` compiles `sources/fx30_cp_copy_v1.c` for the
  host with a POSIX syscall shim (`builders/sim/cp_copy_sim.h`) and runs the real
  payload logic against a fake tree: part rollover at 4 KiB/8 KiB/64 KiB, files
  that straddle part boundaries, an empty file, a file of exactly one part,
  nested directories, missing root, defaults with no request file, probe
  pattern/size clamping, and the stale-part purge.
- `scripts/wbi.py self-test` parses the manifest and slices the stream with the
  same functions the live command uses.

Status: the payload and the host command are built and offline-tested; the live
run on the FX30 is the next step and nothing has been written to NAND by it.

**Measured on the stock FX30, 2026-11-30 22:48 UTC** (`logs/cp_20261130T224835Z`,
12 files + `MANIFEST.txt` + `SHA256SUMS.txt`):

```
  probe      :    65536 B ... ok (0.1 s, 922 KiB/s)
  probe      :   262144 B ... ok (0.1 s, 2726 KiB/s)
  probe      :  1048576 B ... ok (0.2 s, 6009 KiB/s)
  ceiling    : 1048576 B
  files      : 12 (19891556 B)
  stream     : 9a3f215cff5bd4f08efaf1a4af1d9607c788ad2c1eb048c89b17e25ecac10d5d
  part size  : 1048576 B x 19 parts
```

What this establishes:
- `GET_FILE2` returned 1 MiB in one call, 19 times, at ~6 MiB/s. The ceiling is
  still a **lower bound**: the probe stopped because the host capped it at the
  requested part size, not because the service failed. `--part-size 4194304`
  probes up to 4 MiB when the real limit matters.
- `cpapp-b.bin` (17,220,776 B) starts at stream offset 2,155,958 — not part
  aligned — so it spans 17 part boundaries and still matches its digest, which
  is the case the offline simulator was built around.
- All 12 files match the fingerprint of the same body taken minutes later, and
  re-concatenating them in manifest order reproduces the camera-side
  `stream_sha` exactly: `19,891,556 B → 9a3f215c…10d5d`.
- `shasum -a 256 -c SHA256SUMS.txt` is clean for all 12 files.

`/lens` is a separate one-file tree (262,592 B) and was not copied; the same
command with `--root /lens` does it.

### 5.7 Comparing two dumps (`dump_diff`, host-only)

`python3 -B scripts/dump_diff.py A B` accepts a dump directory or the zip that
the `FX30-CP-Dump` bundle produces. Both dumps are verified before anything is
compared: the zip sidecar SHA-256, every `SHA256SUMS.txt` entry, and the
`stream_sha` recomputed from the `F` offsets. It then lists every file as
`same` / `DIFF` / `only A` / `only B`. A corrupt or truncated manifest is a hard
error (exit 2), never a difference. `--self-test` builds synthetic dumps in a
temp dir and exercises the parser, the MIS decoder and the zip sidecar check
without a camera.

When `nor_ldr.img` differs, it decodes the DGU6 MIS block at `0x40000`: the
two `%MIS for DGU6 #Prameter version:600019` headers (at `+0x103` and
`+0xb03`), the 23 64-byte rows (two u16 fields at `+0x23` and `+0x3c`, each
followed by the `0x1900` tag), the float at `+0x798` and the 8-byte digest at
`+0x7f8`. `--mis A` does the same for one dump and compares the live region
against the shipped `MIS.bin`; `--all-rows` includes the empty `0xffff`
separators. `--dump --reference A` runs `cpdump` first (root + camera) and then
compares.

**Measured 2026-12-01** (stock body `logs/cp_20261130T224835Z` vs the other
body's `cp_dump_20261130-204245.zip`):

```
same=11  different=1  missing=0
nor_ldr.img  417792 B; 133 B differ (0.032%); 1 page; 34 runs
  page @0x40000: 133 B differ (bank1 133, 0xa00..0xfff 0)
  live vs MIS.bin: A 1129 B / B 1129 B in 119296 B
                   (1129/1129 over 0xff, 0/0 other); same fill offsets: True
  fill values differing between bodies: 133 B
  rows: 4 groups of 3 identical records (f0/f1 deltas -4867..+4612)
  float @0x40798: 2.549232 -> 2.474968
  digest @0x407f8: 59205ac820160cd1 -> d9428500911310d0
```

The 11 identical files include `cpapp-b.bin` (17,220,776 B), `cpImg.dat` and
`MIS.bin`; the 133 B are per-body DGU6 parameters, not a code or firmware
version change. Both streams verify (`9a3f215c…` and `5e4c185e…`), and the only
manifest line that differs is the `nor_ldr.img` digest.

`MIS.bin` is 119,296 B and matches the live region at `0x40000` byte for byte
except at 1,129 offsets where the shipped file is `0xff` and both cameras have
data — the same offsets in both. Only 133 of those values differ between the
two bodies. So `MIS.bin` behaves as the shipped fill template and the live page
is that template plus per-body values, not a different firmware build.

### 5.8 Diagnosis bundle (`diag_fx30`, firmware + WBI + /setting)

`scripts/diag_fx30.py` exists because a "is it firmware, /setting or hardware?"
question needs three layers that `dump_diff` alone cannot see. `collect` runs
three existing read-only payloads on one USB session:

| layer | source | payload |
|---|---|---|
| application | `/usr/lib/appFw.so` digest, `/cp` + `/lens` digests, static CP pages | `fp` |
| WBI | first 512 B of `/dev/nflasha5` | `hdr` (never `hdrp`) |
| persisted state | whole `/setting` tree | `cpdump` |

The only camera write is the usual `libJit.so` staging on `/dev/nflasha6`.
`hdr` without `--persist` and `fp` write only to `/tmp_wbshd` (tmpfs). The
`qa` payload is deliberately not used: when the header is `WBI2` it also writes
a 512 B backup to `/tmp/jiritsu`, and the diagnosis does not need it.

```
sudo .venv/bin/python -I -B scripts/diag_fx30.py collect --allow-flash-staging --zip
python3 -B scripts/diag_fx30.py compare logs/diag_A logs/diag_B [--report out.txt]
python3 -B scripts/diag_fx30.py self-test
```

Bundle: `diag.json` (session, module SHAs, per-root manifest summary, coverage
list), `fingerprint.txt`, `wbi_header.bin` (+ `.txt`), `setting/` and a
top-level `SHA256SUMS.txt`. `--zip` writes `diag_<ts>.zip` plus a `.sha256`
sidecar. `compare` accepts a bundle directory, the zip, or a plain `cpdump`
directory; it verifies every file against the manifest and recomputes the
stream digest before comparing, so a truncated copy is exit 2, never a
difference.

The report is layer-oriented: appFw status (`stock` only when the digest is in
`bins/APPFW_SHA256.txt`), `/cp` + `/lens` per-file digests, WBI state
(`WBI2` / zeroed / unknown), and every `/setting` file with byte runs for the
ones that differ. Basenames `smode`, `psd.bin`, `defdet.bin` and `Backup.bin`
get an explicit note: the diagnosis document assumes the updater preserves or
rewrites them, and that was not re-verified here. A `psd.bin`/`defdet.bin`
difference therefore cannot be presented as "the update will fix it".

Verified: the offline self-test covers identical bundles (rc 0), a changed
`sen/smode` (rc 1), a cleared WBI header (rc 1), a file altered without
updating the manifest (rejected), and a zip with a wrong sidecar (rejected).
The comparator also reproduces the real cross-body `/cp` result — 11 identical
files, `nor_ldr.img` with 133 B in 34 runs — from the two plain dumps above.
`scripts/diag_fx30.py` is copied into the `FX30-Diag` bundle
(`builders/build_dist.py --flavor diag`), which runs the same self-test before
zipping.

Not covered by design: PMBP (`nflasha23`), EEPROM/OTP, raw `nflasha4` (its
filesystem is unknown and `cpdump` copies mounted trees only), the rest of
`/usr` beyond `appFw.so`, and sensor/AFE registers. Those stay open questions
unless a reader for them is added.

**Measured 2026-12-01 — AP2 stock body vs the affected E38 body**
(`fx30_diag_20261201-103312.zip` sha256 `9084d2be…610f` vs
`fx30_diag_20261130-213755.zip` sha256 `969467a7…eb7a`, both sidecars OK):

| layer | result |
|---|---|
| `appFw.so` | equal, 79,032,104 B, `72d9136f…b24883` = stock on both |
| static CP pages | 13/13 igual digest; both skip `0x0155d000` (isp_registers) and `0x020d9000` (runtime_dynamic) |
| `/cp` + `/lens` | 13 files; only `nor_ldr.img` differs (133 B, the DGU6 block) |
| WBI header | both 512 B of `00` (cleared) |
| `/setting` | 24 files both; 13 equal, 11 differ |

The `/setting` differences are per-unit/variant, not a wipe: `psd.bin` keeps
the same 0x20-byte header and a 96% dense payload (87.35% of bytes differ,
deltas mostly ±1..±10); `defdet.bin` keeps counts `25 53`, is 94-95% `0xff` on
both, and differs in 5.90% of bytes. The `Backup.bin` board strings are
`CX96701_AP2` (this body) and `CX96700_E38` (the affected one) with the same
build string `31182_15.2025122501` — different variants, so `psd`/`defdet` are
expected to differ and this comparison cannot validate the affected sensor's
calibration. `bt_conf.cnf` is the 15-byte `Temporary File` placeholder on the
E38 and a full 847 B config here; `facerec0..3` are all-zero on the E38 and
filled here. No `smode` file exists under `/setting` on either body, so the
diagnosis document's `/setting/sen/smode = "UU"` is not in this firmware's
tree. Conclusion recorded in the report: no readable firmware or state file
differs in a way that explains the half-black/half-magenta frame; the live CP
pages, `nflasha4`, EEPROM/OTP and the sensor/AFE remain the open layers.

### 5.9 Raw NAND dump over USB (`nand_dump`, read-only)

`scripts/nand_dump.py` dumps a raw `/dev/nflasha*` device over the same service
session, without the vendor loader tree and without an SD card: the camera never
exposes those devices as USB block devices, so the read has to run inside it. A
freestanding payload (`sources/fx30_nand_v1.c` -> `bins/fx30_nand_dump_v1.so`)
opens the device `O_RDONLY`, reads `part`-byte windows with `pread`, writes them
to `/tmp/wbshd` (tmpfs) and reports FNV-1a per window; the host pulls each
window through `GET_FILE2`, checks the FNV, writes `<name>.bin.part`, fsyncs and
then deletes the camera copy.

Request `/tmp/jiritsu/nd_req.txt`: `mode=dump|list`, `dev`, `base`, `part`,
`want`. Status `/tmp_wbshd/nd_status` (`FX30ND1`), done `/tmp/wbshd/nd_done`.
The default window is 1 MiB (the measured `GET_FILE2` ceiling); a short pull is
retried, then the window shrinks 4x and rewinds. `.part` resumes at the last
whole-window boundary. `nflasha6` is skipped by `dump-all` because it receives
the staged `libJit.so`; `--include-staging` overrides that.

Offline: `python3 builders/test_nand_dump_sim.py` (32 checks, host shim plus
emulated `getdents64`). Verified live on 2026-12-03: `list` matched
`partitions.txt` (20 devices, 3,827,236,864 B), `nflasha4` in 1.5 s at 8.4 MB/s,
`dump-all` 19/19 (3,801,022,464 B, `nflasha6` skipped) in 6.3 min at 10.1 MB/s,
no short pulls. Clean tool zip: `python3 builders/build_nand_dist.py --out dist`.
Full record: `studies/nand-dump.md`.

---

## 6. Quick Commands for Future Agents
```zsh
# Offline SHA-256 & ELF integrity check (safe, no camera required)
.venv/bin/python -I -B run_fx30_opengate.py --verify-offline

# Offline AP-helper composition gate: 23.98p 30/30, 29.97p 14/14, S-I 15/15 (safe, no camera)
.venv/bin/python -I -B scripts/verify_ap_composition.py

# Compare AVWN tables between two live probe dumps (safe, no camera)
.venv/bin/python -I -B scripts/compare_probes.py <baseline_probe.bin> <live_probe.bin>

# Live injection (FX30 in STILLS / Mass Storage)
sudo .venv/bin/python -I -B run_fx30_opengate.py --opengate-pro --allow-flash-staging

# Read-only CP live state probe (FX30 in MOVIE / Mass Storage)
sudo .venv/bin/python -I -B run_fx30_opengate.py --probe --allow-flash-staging

# WBI offline self-test (safe, no camera)
.venv/bin/python -I -B scripts/wbi.py self-test

# Build the self-contained macOS bundle for another person (downloads once)
python3 builders/build_dist.py --out dist

# WBI read-only pre-clear gate (header + partition + appFw.so digest, verdict GO/NO-GO)
sudo .venv/bin/python -I -B scripts/wbi.py qa --allow-flash-staging

# WBI read-only header dump (stages libJit on nflasha6)
sudo .venv/bin/python -I -B scripts/wbi.py hdr --allow-flash-staging

# WBI clear: persistent backup + zero the first 512 B of nflasha5 (requires --yes)
sudo .venv/bin/python -I -B scripts/wbi.py clear --allow-flash-staging --yes

# Read-only body fingerprint (appFw + static CP pages + /cp and /lens digests)
sudo .venv/bin/python -I -B scripts/wbi.py fp --allow-flash-staging
.venv/bin/python -I -B scripts/wbi.py fp-diff logs/fp_A.txt logs/fp_B.txt

# Read-only copy of a NAND vfat tree to the host (probe first, then parts on tmpfs)
sudo .venv/bin/python -I -B scripts/wbi.py cpdump --allow-flash-staging
sudo .venv/bin/python -I -B scripts/wbi.py cpdump --root /lens --part-size 65536 \
    --fp logs/fp_20261130T223124Z_278b9893.txt --allow-flash-staging

# Compare two dumps on the host (directory or zip; verifies both streams)
python3 -B scripts/dump_diff.py logs/cp_A logs/cp_B

# Dump first, then compare with a reference (root + camera)
sudo .venv/bin/python -B scripts/dump_diff.py --dump --reference logs/cp_A

# Offline end-to-end test of the copy payload (compiles it for the host)
python3 builders/test_cp_copy_sim.py

# Raw NAND: list devices, then the first gate (read-only; stages libJit on nflasha6)
sudo .venv/bin/python -I -B scripts/nand_dump.py list --allow-flash-staging
sudo .venv/bin/python -I -B scripts/nand_dump.py dump nflasha4 \
    --out ~/fx30_dump --allow-flash-staging

# Offline end-to-end test of the NAND dump payload (compiles it for the host)
python3 builders/test_nand_dump_sim.py

# One diagnosis bundle: appFw digest + WBI header + whole /setting (read-only)
sudo .venv/bin/python -I -B scripts/diag_fx30.py collect --allow-flash-staging --zip
python3 -B scripts/diag_fx30.py compare logs/diag_A logs/diag_B
python3 -B scripts/diag_fx30.py self-test
```
