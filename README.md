# Sony ILME-FX30 — 4K Open Gate 3:2 (`3840×2560`)

> **Languages:** **English** | [Português (PT-BR)](README.pt-BR.md)

Hardware-verified runtime **4K Open Gate 3:2 (`3840×2560`)** release for the **Sony ILME-FX30 (Firmware 6.01 / IMX684 APS-C 6K sensor / BIONZ XR)**.

Applies full-height **3:2 (`5952×3968` → `3840×2560`)** oversampled readout in **one USB service session (~10 seconds)** with zero dropped frames across **XAVC HS 4K** (`23.98p`), **XAVC S 4K** (`23.98p`/`29.97p`), and **XAVC S-I 4K (All-Intra)** (`23.98p`/`29.97p`), plus full 3:2 monitoring and AF/Tracking overlays on both the camera LCD and external HDMI monitors.

Side investigations that are not part of the patch itself — WBI header, body fingerprint, body identity, `/cp` copies, dump diff, firmware-vs-state diagnosis, grid probe — are indexed in [`studies/`](studies/README.md).

---

## Hardware-Verified Feature Matrix

Tested on an **ILME-FX30 (FW 6.01)** with an **Atomos** external monitor (`0` dropped frames across all modes):

| Capability | Status | Details |
|---|---|---|
| **XAVC HS 4K** (`23.98p`) | Verified (0 drops) | `3840×2560` (3:2), HEVC 4:2:2 10-bit, 100M. The FX30 offers no `25p` or `29.97p` in this format |
| **XAVC S 4K** (`23.98p / 25p / 29.97p`) | Verified (0 drops) | `3840×2560` (3:2), H.264 4:2:2 10-bit (100M at `23.98p`, 140M at `25p`/`29.97p`) and 4:2:0 8-bit (100M/60M at `25p`). `25p` requires the NTSC/PAL selector on PAL |
| **XAVC S-I 4K All-Intra** (`23.98p / 25p / 29.97p`) | Verified (0 drops) | `3840×2560` (3:2), H.264 4:2:2 10-bit Intra, 240M/250M/300M, dual-core split at row `1280` (invisible seam), AVC Level `6.0` |
| **XAVC S-I DCI 4K** (`4096×2160`, `24.00p`) | Not supported | Never validated; does not work with this patch |
| **Camera 4:3 LCD** | Verified | True 3:2 letterbox (`640×428` at `(0, 26)`), retains aspect across HDMI plug/unplug |
| **Clean HDMI** (`HDMI Info. Display = Off`) | Verified | Exact 3:2 pillarbox (`1620×1080` in 1080p, `3240×2160` in 4K) |
| **Cinema OSD HDMI** (`HDMI Info. Display = On`) | Verified | Exact 3:2 pillarbox inside Cinema status bars (`1216×810` in 1080p, `2428×1620` in 4K, zero OSD overlap) |
| **HDMI AF & Tracking Overlays** | Verified | `Spot`, `Center Fix`, `Expand Spot`, `Zone`, `Wide`, and Real-time Tracking visible & aligned on HDMI |
| **DMM Pool Fix** (`28.50 MB`) | Verified | Eliminates bottom black/purple STBY artifact in `XAVC S-I 4K 23.98p` |

> This table lists what was **recorded**, not what the tables cover: `30/30`, `14/14` and `15/15` are `av-cam`/`libmpr` table coverage. `25p` was recorded in `XAVC S 4K` and `XAVC S-I 4K` with the `NTSC/PAL Selector` on PAL; it exists in neither `XAVC HS 4K` nor NTSC mode. `24.00p` exists only in `XAVC S-I DCI 4K` (`4096×2160`), was never validated, and does not work with this patch.

Measured with `ffprobe` on the card (`3840×2560` in every row):

| clip | codec | `r_frame_rate` | `pix_fmt` | stream bitrate |
|---|---|---|---|---|
| `C1401`, `C1402` | XAVC HS 4K | `24000/1001` | `yuv422p10le` | 97, 99 Mbps |
| `C1398`–`C1400` | XAVC S 4K | `24000/1001` | `yuv422p10le` | 97–99 Mbps |
| `C1383`, `C1385`, `C1387`–`C1397` | XAVC S-I 4K | `24000/1001` | `yuv422p10le` | 227–228 Mbps |
| `C1378`, `C1379` | XAVC S 4K | `30000/1001` | `yuv422p10le` | 140 Mbps |
| `C1382`, `C1384`, `C1386` | XAVC S-I 4K | `30000/1001` | `yuv422p10le` | 285 Mbps |
| `C1412` | XAVC S 4K | `25/1` | `yuv422p10le` | 140 Mbps |
| `C1413` | XAVC S 4K | `25/1` | `yuvj420p` | 97 Mbps |
| `C1414` | XAVC S 4K | `25/1` | `yuvj420p` | 57 Mbps |
| `C1415` | XAVC S-I 4K | `25/1` | `yuv422p10le` | 236 Mbps |

`23.98p` measures `24000/1001`, not `24.00`. There is no `XAVC HS 4K` clip at `25p`/`29.97p` because the menu has no such rows.

---

## Compatibility & Safety Disclosure

> **Read carefully before running on hardware:**
> - **Target hardware:** Strictly **Sony ILME-FX30** running **Firmware `6.01`**. Every CP and AP helper enforces strict pre-check guards against expected FW 6.01 bytes and aborts with zero writes on mismatch.
> - **Immutable firmware:** This project **never** runs a firmware updater, writes a firmware image, or modifies NAND firmware partitions.
> - **Flash staging transparency:** The USB service loader stages `libJit.so` temporarily at `/tmp/jiritsu` (writable VFAT on `/dev/nflasha6`, separate from firmware NAND partitions) and deletes it immediately after execution. `/tmp_wbshd` is `tmpfs`. Because of this temporary write to `/dev/nflasha6`, live injection explicitly requires `--allow-flash-staging`.
> - **Volatile runtime patches:** Patches live in camera RAM only. Removing the battery for **~10 seconds** returns the camera 100% to stock.
> - **Use at your own risk:** Provided as-is for research and personal use with no warranty.

---

## Requirements & Setup (macOS)

- **macOS** with Python 3.10+ (tested on Apple Silicon macOS with Python 3.15)
- USB-C data cable connected directly to the FX30
- `ffmpeg` / `ffprobe` (optional, only for clip QA via `scripts/qa_verify_clip.py`)

Create the isolated virtual environment and install dependencies:

```zsh
git clone https://github.com/gudelgado1/fx30-opengate-4k.git
cd fx30-opengate-4k

python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

---

## Quick Start

### 1. Offline Integrity Check (no camera required)
Verifies SHA-256 hashes, ELF64 AArch64 headers, `libsencore.so` imports, and `.init_array` entries for all 7 binaries:

```zsh
.venv/bin/python -I -B run_fx30_opengate.py --verify-offline
```

### 1b. Offline AP Composition Gate (no camera required)
Replays all four AP helpers against a live `av-cam.bin` probe and asserts no guard/site conflicts, full `23.98p` coverage (`30/30` four-K XAVC HS/S mode records at `2560`), `29.97p` (`14/14`), `XAVC S-I` (`15/15`), and rerun idempotency:

```zsh
.venv/bin/python -I -B scripts/verify_ap_composition.py
```

### 2. Apply 4K Open Gate Pro (1 USB session, ~10 seconds)
On the FX30:
1. Set the mode dial/switch to **STILLS (Photo)**.
2. Ensure **USB Connection Mode** is set to **Mass Storage** (`Setup → USB → USB Connection Mode → Mass Storage`).
3. Connect the camera via USB-C and run:

```zsh
sudo .venv/bin/python -I -B run_fx30_opengate.py --opengate-pro --allow-flash-staging
```

Or double-click [`RUN_FX30_OPENGATE.command`](RUN_FX30_OPENGATE.command) in Finder and pick option `2`.

Once it finishes:
4. Disconnect the USB-C cable.
5. Switch the FX30 to **MOVIE** mode and shoot in **XAVC HS 4K** (`23.98p`), **XAVC S 4K**, or **XAVC S-I 4K** (`23.98p`/`29.97p`).

---

## Power, Warmboot (`WBI/LIRO`), and Returning to Stock

Understanding Sony's warmboot behavior (`warm.mode=2`) is essential on set:

- **Continuous shooting day:** Keep the camera **powered ON** (set *Power Save Start Time* to `Off`, powered via USB-C PD or V-Mount). Open Gate stays active all day.
- **Power switch OFF → ON (battery kept inside):** The **CP resets to stock (`16:9`)**, while the **AP (`libmpr.so` / `libav.so`) persists in RAM (`3840×2560`)**. Recording in this mixed state produces a `3840×2560` file with 200 px top/bottom black bars (16:9 letterboxed inside 3:2), and the LCD can show a magenta strip at the bottom of the standby image right after a mode change (see `CONTEXT_FOR_AGENT.md` §5.2).
  - **To re-activate Open Gate:** Re-run `--opengate-pro`. All 4 AP helpers are idempotent (they report `NOTHING TO DO` if already applied) and only CP `v7` + `dmmwb` are re-applied.
  - **Rule of thumb:** a magenta strip at the bottom of standby means the CP state is stale. Re-run `--opengate-pro`; do not record in that state.
  - **To return 100% to stock (`16:9`):** Turn the camera OFF and **remove the battery for ~10 seconds** to clear both AP WBI and CP RAM.

### Clearing the WBI snapshot (separate tool, advanced)

`--opengate-pro` applies the patch in RAM and **does not modify firmware**. If someone wrote a modified `appFw.so` and later reverted the file, the boot may still restore the old `/dev/nflasha5` (WBI) snapshot, making the revert **look** like it failed. `scripts/wbi.py` reads, backs up, clears and restores **only the first 512 B** of that header.

```zsh
# 0) Read-only QA: header, partition size, appFw.so SHA-256 and backup
sudo .venv/bin/python -I -B scripts/wbi.py qa --allow-flash-staging

# 1) Read-only: show magic/sections/sector and save the header on the host
sudo .venv/bin/python -I -B scripts/wbi.py hdr --allow-flash-staging

# 2) Clear (persistent backup first; requires --yes)
sudo .venv/bin/python -I -B scripts/wbi.py clear --allow-flash-staging --yes

# 3) Undo before the cold boot, if needed
sudo .venv/bin/python -I -B scripts/wbi.py restore logs/wbi_hdr_<...>.bin --allow-flash-staging --yes
```

- `qa` is the gate: it returns **GO** only when the measured `/usr/lib/appFw.so` SHA-256 is listed in `bins/APPFW_SHA256.txt` **and** the camera-side backup matches the current header. Record a body in that file only after confirming it never had `appFw.so` modified. On an already-cleared body it also returns **GO**, with "nothing to clear".
- The backup lives on the host (`logs/wbi_hdr_*.bin`) **and** on the camera (`/tmp/jiritsu/wbihdr_backup.bin`). Do not delete either until the camera boots normally.
- After `clear`: power off, **remove the battery for ≥30 s**, then boot. A warm restart may still use the old snapshot.
- **Risk:** with the WBI cleared, the next boot takes the `/usr/lib/appFw.so` layout from NAND. If that file is modified or corrupt, the camera may not boot. Have a recovery path (USB/official) first.
- The tool is **not** a firmware updater and does not touch firmware partitions; the only byte range is `nflasha5[0..511]`.
- **Connect the camera directly to the Mac, no hub.** Switching to service mode performs a USB device reset; behind chained hubs the first command can time out and the camera drops off the bus. If that happens, replug the cable or power-cycle the camera — nothing was written.
- Test on your own camera first; do not run `clear` on someone else's body without a backup and a recovery plan.
- **Test status:** `hdr` and `hdr --persist` verified on a stock FX30 on 2026-11-30 (`WBI2`, `sections=1409`, `sector=512`, bytes 88–511 zero, dump SHA-256 in `CONTEXT_FOR_AGENT.md` §5.4). `restore --from-camera` verified on the same body: `write=512`, `fsync=0`, `match=1`. `qa` returned GO (11/11). `clear` ran on the same body (`zero=1`, `fsync=0`) and the cold boot — battery out for at least 30 s — reached the normal shooting screen with the header still entirely zero, so the bootloader read NAND and did not rebuild the snapshot. The first boot took longer than usual.

Modules: `bins/fx30_wbi_{hdr,hdrp,qa,clear,restore}_v1.so`; source in `sources/fx30_wbi_v1.c`; build with `python3 builders/build_wbi_v1.py`.

### Body fingerprint and read-only copies

`fp` builds a small identity manifest of a body instead of dumping 22 MB: `appFw.so` + the static CP pages the patch already proved + every file under `/cp` and `/lens`. `fp-diff` compares two saved manifests on the host. `cpdump` copies a whole vfat tree (`/cp` by default) to the Mac in parts staged on `/tmp_wbshd` (tmpfs) — read-only on the camera.

```zsh
# Fingerprint the body (read-only; ~30 s)
sudo .venv/bin/python -I -B scripts/wbi.py fp --allow-flash-staging

# Compare two fingerprints on the host, no camera needed
.venv/bin/python -I -B scripts/wbi.py fp-diff logs/fp_A.txt logs/fp_B.txt

# Copy /cp to logs/cp_<ts>/ (read-only; measures the GET_FILE2 ceiling first)
# Other trees get their own prefix: --root /setting -> logs/setting_<ts>/, etc.
sudo .venv/bin/python -I -B scripts/wbi.py cpdump --allow-flash-staging

# Same, and check every copied file against a measured fingerprint
sudo .venv/bin/python -I -B scripts/wbi.py cpdump --fp logs/fp_<...>.txt --allow-flash-staging

# Compare two dumps on the host (directory or zip; verifies both streams)
python3 -B scripts/dump_diff.py logs/cp_A logs/cp_B

# One dump: the live DGU6 MIS block against the shipped MIS.bin
python3 -B scripts/dump_diff.py --mis logs/cp_A

# Dump first, then compare with a reference (root + camera connected)
sudo .venv/bin/python -B scripts/dump_diff.py --dump --reference logs/cp_A

# Offline self-test: synthetic dumps, no camera and no root
python3 -B scripts/dump_diff.py --self-test
```

- Two CP pages are excluded from the page hash and declared in the manifest (`skip 020d9000 reason=runtime_dynamic`, `skip 0155d000 reason=isp_registers`), because live state moves them. 13 pages are hashed.
- Raw `/dev/nflasha8` / `/dev/nflasha18` digests are informational: they include vfat free space and timestamps, so two healthy bodies differ there.
- `cpdump` probes with a known byte pattern (64 KiB → 256 KiB → 1 MiB → 4 MiB) and copies with the largest part size that came back intact, so an unmeasured `GET_FILE2` limit costs one probe instead of a corrupt copy. `MANIFEST.txt`, `SHA256SUMS.txt` and a per-file part-offset manifest are written next to the files.
- **Measured 2026-11-30:** `GET_FILE2` returned 1 MiB per call at ~6 MiB/s, so `/cp` came down as 19 parts in one run (`logs/cp_20261130T224835Z`). All 12 files match the body's fingerprint and the re-concatenated stream reproduces the camera-side digest `9a3f215c…10d5d`. That 1 MiB ceiling is a lower bound: the probe stopped at the requested part size, not on a service error.
- The copy is read-only on the camera: the tree is opened `O_RDONLY` and the parts live in `tmpfs`. The only flash write is the usual `libJit.so` staging on `nflasha6`, which `--allow-flash-staging` authorises.
- Measured `/cp`: 12 files, 19,891,556 B, largest `cpapp-b.bin` 17,220,776 B. `/lens`: 1 file, 262,592 B.
- Two back-to-back `fp` runs on the same body give the same tree digest (`d644ffe3…5022`), so the fingerprint is reproducible, not a one-shot snapshot.
- **Cross-body comparison (2026-12-01):** a second FX30's `/cp` (zip from the `FX30-CP-Dump` bundle) and the stock body are identical in 11 of 12 files. Only `nor_ldr.img` differs: 133 B in 417,792 (0.032%), all in the DGU6 `MIS_HEAD` region at `0x40000` (`%MIS for DGU6 #Prameter version:600019`). `cpapp-b.bin`, `cpImg.dat`, `MIS.bin` and the other files are byte-identical, so the difference is per-body live DGU6 parameters, not a code or firmware-version change. `MIS.bin` (119,296 B) matches the live region at every offset except 1,129 bytes where the shipped file is `0xff`; both bodies fill the same offsets and only 133 values differ. `dump_diff.py` reproduces this and decodes the 23 MIS rows.

To build a bundle for another person (embedded Python for Apple Silicon and Intel, nothing to install): `python3 builders/build_dist.py --out dist` for the WBI tool, `python3 builders/build_dist.py --flavor cpdump --out dist` for a one-action `/cp` dump, or `--flavor diag` for the diagnosis bundle below. The launchers and text files live in `builders/dist_files/`; the WBI menu logs to `app/logs/relatorio_<ts>.txt`, the CP dump logs to `app/logs/cpdump_<ts>.txt` and leaves a `cp_dump_<ts>.zip` next to the launcher, and the builder writes a `.sha256` next to the zip.

### Raw NAND dump over USB

The camera never exposes `/dev/nflasha*` as USB block devices, so a raw dump has to be read inside it. `scripts/nand_dump.py` stages its own freestanding payload and pulls 1 MiB windows through `GET_FILE2`, with FNV-1a per window and SHA-256 per partition. No vendor loader tree, no SD card, no firmware write.

```zsh
# Build the payload (zig); the digest lands in bins/FX30_NAND_SHA256.txt
python3 builders/build_nand_v1.py

# What the camera reports (read-only)
sudo .venv/bin/python -I -B scripts/nand_dump.py list --allow-flash-staging

# First gate: 12.5 MB, 12 windows, 2 batches
sudo .venv/bin/python -I -B scripts/nand_dump.py dump nflasha4 \
    --out ~/fx30_dump --allow-flash-staging

# The usual pair
sudo .venv/bin/python -I -B scripts/nand_dump.py dump nflasha4 nflasha23 \
    --out ~/fx30_dump --allow-flash-staging

# Everything (nflasha6 skipped by default; it holds this session's libJit.so)
sudo .venv/bin/python -I -B scripts/nand_dump.py dump-all \
    --out ~/fx30_dump --allow-flash-staging

# Remove camera-side leftovers (parts, manifest, request, libJit.so)
sudo .venv/bin/python -I -B scripts/nand_dump.py clean --allow-flash-staging

# Offline end-to-end test, no camera and no root
python3 builders/test_nand_dump_sim.py

# Two zips for handing over: the tool alone (~100 KB), or self-contained
# for a Mac with no Python and no pyusb (~41 MB, arm64 + x86_64)
python3 builders/build_nand_dist.py --out dist
python3 builders/build_dist.py --flavor nand --out dist
```

- The device is opened `O_RDONLY` and read with `pread`; the flash writes are the 13 KB `libJit.so` staging and the ~64 B request file, both on `nflasha6`.
- Windows land in `/tmp_wbshd` (tmpfs). The host verifies the FNV before writing `<name>.bin.part`, fsyncs, then deletes the camera copy. A short pull is retried and then handled by shrinking the window (4×) and rewinding. 1 MiB is the largest size proven so far (3,650 windows, all whole), so it is the default; `.part` boundaries survive a later change of `--part`.
- A crash leaves a `.part`; the next run resumes at the last whole-window boundary. The manifest carries the final SHA-256, part size, window count and the payload digest.
- **Verified on hardware 2026-12-03** on a stock FX30 (FW 6.01): `list` matched `partitions.txt` exactly (20 devices, 3,827,236,864 B), `nflasha4` closed in 1.5 s at 8.4 MB/s, and `dump-all` finished 19/19 partitions (3,801,022,464 B, `nflasha6` skipped) in 6.3 min at a 10.1 MB/s average, with no short pulls or retries. 32 offline checks still run without a camera.
- `nflasha6` receives the staged `libJit.so`, so its image includes that transient artifact. `dump-all` skips it; `--include-staging` includes it. The detailed record is in [`studies/nand-dump.md`](studies/nand-dump.md).

### Diagnosis bundle: appFw + WBI + /setting

`scripts/diag_fx30.py` collects the three layers a firmware-vs-hardware question needs: the `/usr/lib/appFw.so` digest (`fp`), the 512 B WBI header (`hdr`, never `hdrp`) and the whole `/setting` tree (`cpdump`). It runs all three on one USB session; the only camera write is the usual `libJit.so` staging on `/dev/nflasha6`.

```zsh
# Collect one body (read-only; 2-4 min)
sudo .venv/bin/python -I -B scripts/diag_fx30.py collect --allow-flash-staging --zip

# Compare two bodies layer by layer (directory, zip or plain dump)
python3 -B scripts/diag_fx30.py compare logs/diag_A logs/diag_B

# Offline self-test, no camera and no root
python3 -B scripts/diag_fx30.py self-test
```

The bundle holds `diag.json`, `fingerprint.txt`, `wbi_header.bin` and `setting/`. The comparison reports appFw equal/different (and whether it is in the stock list), `/cp` + `/lens` digests, the WBI header state (live/cleared) and every `/setting` file, printing `sen/smode` when present. `psd.bin`, `defdet.bin` and `Backup.bin` carry a note because the diagnosis document assumes the updater preserves or rewrites them; that was not re-verified here.

Not covered: PMBP (`nflasha23`), EEPROM/OTP, raw `nflasha4`, the rest of `/usr` beyond `appFw.so`, and sensor/AFE registers.

---

## Diagnostics & Clip QA

```zsh
# Read-only live CP state probe (FX30 in MOVIE / Mass Storage)
sudo .venv/bin/python -I -B run_fx30_opengate.py --probe --allow-flash-staging

# Remove any leftover /tmp/jiritsu/libJit.so on the camera
sudo .venv/bin/python -I -B run_fx30_opengate.py --clean --allow-flash-staging

# Verify recorded MP4 resolution, fps, frame drops, and dual-core seam
.venv/bin/python -I -B scripts/qa_verify_clip.py /Volumes/<CARD>/M4ROOT/CLIP/CXXXX.MP4

# Compare AVWN tables across two live probe dumps (confirms 30/30 23.98p & 14/14 29.97p survival)
.venv/bin/python -I -B scripts/compare_probes.py <baseline_probe.bin> <live_probe.bin>
```

---

## Repository Structure

```text
.
├── run_fx30_opengate.py          # Single-session USB service injector & offline verifier
├── RUN_FX30_OPENGATE.command     # Interactive macOS double-click launcher
├── bins/                         # 7 hardware-verified AArch64 ELF helpers + SHA256SUMS.txt
├── sources/                      # Exact C sources for the 3 CP helpers (v7, dmmwb, probe)
├── builders/                     # Reproducible Python generators/compilers (clang + zig)
├── scripts/                      # AP gate, probe/dump diff, clip QA & MP4 helper, WBI/cpdump
├── studies/                      # Side studies: WBI, fingerprint, body ID, cpdump, dump diff, diagnosis
├── kit/                          # Guarded USB service transport + pinned Sony-PMCA-RE
├── CONTEXT_FOR_AGENT.md          # Complete RE address map, patch details & agent handoff
├── AGENTS.md                     # Hard safety constraints for AI agents
├── README.md                     # This file (English)
├── README.pt-BR.md               # Portuguese documentation
├── requirements.txt              # Python dependencies for .venv
└── LICENSE                       # MIT License + third-party notices
```

---

## Verified Binary Manifest

All hashes match [`bins/SHA256SUMS.txt`](bins/SHA256SUMS.txt):

| Binary | Role | Size | SHA-256 |
|---|---|---:|---|
| `bins/libJit_level19_fx30og_v5.so` | AP: `23.98p` & `25p` XAVC HS/S + 5-row `T2` + dual-core `A0-unit` order | 25,960 B | `f693d89abca68ffae1d64d159d12c1230e23a0413ddb3502621b6786c3316305` |
| `bins/libJit_level19_fx30_30p_v2.so` | AP: `29.97p` XAVC HS/S (idempotent composition with `v5`) | 25,960 B | `4c1f4dbc26257b32c3da5a0178ca2b73707c1db6e912563d0d41aa0221f4e66f` |
| `bins/libJit_level19_fx30_24p_4k_v1.so` | AP: gap-fill for the 18 `23.98p`/`25p` four-K XAVC HS/S records `fx30og_v5` leaves unpatched (12 + 18 = 30/30) | 25,960 B | `64478fdecce32dacba8069489064477eabfcdca9c7903a2c46653ec168f3dfa7` |
| `bins/libJit_level19_fx30_si_2560_v1.so` | AP: `23.98p / 25p / 29.97p` XAVC S-I 4K All-Intra (15 keys, `r1=1280`, AVC L6.0) | 25,960 B | `959839a1ad645e2073e5444247df64b643453b052d5e2112ca523431ab0fb5e6` |
| `bins/fx30_cp_30p_v7.so` | CP: IMX684 `5952×3968`, `div=2` 29.97p, `3840×2560`, LCD/HDMI 3:2, HDMI AF (15 static pages, 561 entries) | 12,896 B | `ce6a593020a4d369b2ae67840e2bbb9575ba9db62c725c243cee757947618dad` |
| `bins/fx30_dmmwb_safe_v2.so` | CP: DMM `0x57f` pool expansion (`23.53 MB → 28.50 MB`, total `58 MB ≤ 71 MB`) | 4,744 B | `454941d7d03073212d3972b70c7363ed2d0cca484689038cdb5123cd671d0f3b` |
| `bins/fx30_read_probe_v2.so` | CP: read-only 1024 B live imager/P2S/outsz/LCD state probe | 5,832 B | `43c0ec9d8b976b70863859d8c7f4ede0f6324cdd536b66904cad35603d4f1cb7` |

---

## Technical Highlights

For the full reverse-engineering reference (exact addresses, Thumb-2 encodings, verification logs, and why `5.7K` was retired), see [`CONTEXT_FOR_AGENT.md`](CONTEXT_FOR_AGENT.md).

- **Full 4K mode-table coverage across codec/fps switches (`fx30_24p_4k_v1.so`):** Composes idempotently with `fx30og_v5`, `fx30_30p_v2`, and `fx30_si_2560_v1` to cover all `30/30` `23.98p`/`25p` XAVC HS/S records (filling the 18 twin keys `fx30og_v5` left unpatched), `14/14` `29.97p` XAVC S records (the FX30 has no `29.97p` in HS 4K), and `15/15` `XAVC S-I` records so switching between `XAVC S-I ↔ XAVC S / HS` and `23.98p ↔ 29.97p` never reverts to a truncated 16:9-in-3:2 frame.
- **Zero dynamic CP RAM tables touched:** All 561 entries in `fx30_cp_30p_v7.so` target 15 static 4 KB CP pages with strict pre-check and post-write readback verification. Dynamic IPC buffers (`0x00fe08a8..0x01171bxx`) and RTOS heap (`0x01903xxx`) are never modified.
- **Static 42-byte Cinema HDMI VDF patch (`0x001e322a..0x001e3255`):** Triggers exclusively when `display == HDMI` and `OSD sub-rect == 480×360` (`HDMI Info. Display = On`), computing `out.w = (out.h * 3) >> 1` and `out.x = (disp_W - out.w) >> 1` for pixel-symmetric 3:2 framing inside the Cinema status bars.
- **Static 3× 2-byte HDMI AF/Tracking patches (`0x001284e6`, `0x00128c9c`, `0x00129462`):** Bypasses the 4:3 LCD `±5 px` rect guard on HDMI so `cpActAfWindow`, `cpActAfWindowRemoteSend`, and `cpActTrackingFrame` render all focus modes accurately against the live 3:2 HDMI display rect.

---

## Credits & License
- Nauck.Rec (https://github.com/NauckNauck/NAUCKREC-FX30-UNLOCK-OPENGATE-)
- USB service transport uses a pinned subset of [**Sony-PMCA-RE**](https://github.com/ma1co/Sony-PMCA-RE) by `ma1co` (MIT License).
- Released under the [MIT License](LICENSE).
