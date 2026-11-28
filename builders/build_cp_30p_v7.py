#!/usr/bin/env python3
"""Generate and compile 3840x2560 unified CP patch v7 (sources/fx30_cp_30p_v7.c -> bins/fx30_cp_30p_v7.so).

Builds on hardware-verified fx30_cp_30p_v6.so (23.98p + 25p + 29.97p div=2 + 3840x2560 +
FX30 4:3 LCD true 3:2 letterbox + Clean HDMI 3:2 pillarbox 1620x1080/3240x2160 +
Cinema Line HDMI Info. Display = On true 3:2 pillarbox 1216x810/2428x1620, ZERO runtime RAM tables)
and adds the 3 surgical 2-byte static .text patches for HDMI AF & Tracking box visibility:
  - 0x001284e6 (cpActAfWindow):           0xd002 (beq 0x1284ee) -> 0xd07e (beq 0x1285e6 = return 1)
  - 0x00128c9c (cpActAfWindowRemoteSend): 0xd002 (beq 0x128ca4) -> 0xd07d (beq 0x128d9a = return 1)
  - 0x00129462 (cpActTrackingFrame):      0xd002 (beq 0x12946a) -> 0xd07e (beq 0x129562 = return 1)
When active display == HDMI (r0 == 2), bypasses the 4:3 LCD +/-5px rect guard (which rejected
3:2 pillarboxed HDMI rects (50,0,540,480) and (117,60,405,360)) so Spot, Center Fix, Expand Spot,
Zone, Wide, and Tracking boxes display immediately on HDMI. LCD/EVF and Menu/Playback checks
remain 100% untouched.
"""
import hashlib
import re
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "sources"
BINS = ROOT / "bins"
DUMP = ROOT / "logs" / "fx30_cp_dump.bin"
BASE = 0x000C0000

cp = DUMP.read_bytes()
v6_c = (SRC / "fx30_cp_30p_v6.c").read_text()

extra_af_hdmi_p16 = """  /* HDMI (r0==2) AF & Tracking visibility: bypass 4:3 LCD +/-5px rect guard -> return 1 */
  {0x001284e6UL, 0xd002, 0xd07e, 0}, /* cpActAfWindow:           beq 0x1284ee -> beq 0x1285e6 (return 1) */
  {0x00128c9cUL, 0xd002, 0xd07d, 0}, /* cpActAfWindowRemoteSend: beq 0x128ca4 -> beq 0x128d9a (return 1) */
  {0x00129462UL, 0xd002, 0xd07e, 0}, /* cpActTrackingFrame:      beq 0x12946a -> beq 0x129562 (return 1) */
};"""

v7_c, n_ins = re.subn(r"\n\};\n(#define NP16 )", "\n" + extra_af_hdmi_p16 + "\n\\1", v6_c, count=1)
assert n_ins == 1, "Failed to insert HDMI AF P16 entries"
v7_c = v7_c.replace("/tmp_wbshd/cp30v6_", "/tmp_wbshd/cp30v7_")

# Parse all P16/P8/P32 entries (supporting decimal or 0x hex in P16) and verify against fx30_cp_dump.bin
patched_cp = bytearray(cp)
seen_bytes = set()
pages = set()
for m in re.finditer(r"\{(0x[0-9a-fA-F]+)UL,\s*(0x[0-9a-fA-F]+|\d+),\s*(0x[0-9a-fA-F]+|\d+),\s*[01]\}", v7_c):
    addr = int(m.group(1), 16)
    oldv, newv = int(m.group(2), 0), int(m.group(3), 0)
    pages.add(addr & ~0xFFF)
    for k in range(2):
        assert (addr + k) not in seen_bytes, f"Duplicate P16 byte @ 0x{addr+k:08x}"
        seen_bytes.add(addr + k)
    got = struct.unpack_from("<H", cp, addr - BASE)[0]
    assert got == oldv, f"P16 dump mismatch @ 0x{addr:08x}: dump=0x{got:04x}, oldv=0x{oldv:04x}"
    struct.pack_into("<H", patched_cp, addr - BASE, newv)
for m in re.finditer(r"\{(0x[0-9a-fA-F]+)UL,\s*0x([0-9a-fA-F]{2}),\s*0x([0-9a-fA-F]{2})\}", v7_c):
    addr = int(m.group(1), 16)
    oldv, newv = int(m.group(2), 16), int(m.group(3), 16)
    pages.add(addr & ~0xFFF)
    assert addr not in seen_bytes, f"Duplicate P8 byte @ 0x{addr:08x}"
    seen_bytes.add(addr)
    got = cp[addr - BASE]
    assert got == oldv, f"P8 dump mismatch @ 0x{addr:08x}: dump={got:#x}, oldv={oldv:#x}"
    patched_cp[addr - BASE] = newv
for m in re.finditer(r"\{(0x[0-9a-fA-F]+)UL,\s*0x([0-9a-fA-F]{8})UL,\s*0x([0-9a-fA-F]{8})UL\}", v7_c):
    addr = int(m.group(1), 16)
    oldv, newv = int(m.group(2), 16), int(m.group(3), 16)
    pages.add(addr & ~0xFFF)
    for k in range(4):
        assert (addr + k) not in seen_bytes, f"Duplicate P32 byte @ 0x{addr+k:08x}"
        seen_bytes.add(addr + k)
    got = struct.unpack_from("<I", cp, addr - BASE)[0]
    assert got == oldv, f"P32 dump mismatch @ 0x{addr:08x}: dump={got:#x}, oldv={oldv:#x}"
    struct.pack_into("<I", patched_cp, addr - BASE, newv)

assert len(pages) <= 64, f"Too many CP pages: {len(pages)}"

# Round-trip disassemble all 3 patched AF beq targets to verify exact branch destinations!
with tempfile.TemporaryDirectory() as td:
    for label, start, end, expected_target in [
        ("cpActAfWindow", 0x001284e2, 0x001284f0, "0x1285e6"),
        ("cpActAfWindowRemoteSend", 0x00128c98, 0x00128ca6, "0x128d9a"),
        ("cpActTrackingFrame", 0x0012945e, 0x0012946c, "0x129562"),
    ]:
        sfile = Path(td) / f"{label}.s"
        ofile = Path(td) / f"{label}.o"
        chunk = patched_cp[start - BASE : end - BASE]
        sfile.write_text(".syntax unified\n.text\n.thumb\n$t:\n.byte " + ", ".join(f"0x{b:02x}" for b in chunk) + "\n")
        subprocess.run(["clang", "-target", "thumbv7a-none-eabi", "-c", str(sfile), "-o", str(ofile)], check=True)
        dis = subprocess.run(
            ["/usr/bin/objdump", "-d", "--triple=thumbv7a-none-eabi", f"--adjust-vma=0x{start:x}", str(ofile)],
            capture_output=True, text=True, check=True,
        ).stdout
        print(f"=== Verified {label} ===")
        for line in dis.splitlines():
            if "beq" in line or "cmp" in line:
                print(" ", line.strip())
        assert expected_target in dis, f"{label} did not branch to {expected_target}!\n{dis}"

out_c = SRC / "fx30_cp_30p_v7.c"
out_c.write_text(v7_c)
print(f"\nWrote {out_c} (verified all P16/P8/P32 across {len(pages)} CP 4KB pages against {DUMP.name})")

out_so = BINS / "fx30_cp_30p_v7.so"
with tempfile.TemporaryDirectory() as td:
    tdp = Path(td)
    stub_c = tdp / "sencore_stub.c"
    stub_so = tdp / "libsencore.so"
    stub_c.write_text(
        "unsigned long _Z9dmm_allocjPj(unsigned int s, unsigned int *h){(void)s;(void)h;return 0;}\n"
        "unsigned long _Z8dmm_freej(unsigned int h){(void)h;return 0;}\n"
        "unsigned int sen_dma_transfer(unsigned int d, unsigned long s, unsigned long dst, unsigned int sz){(void)d;(void)s;(void)dst;(void)sz;return 0;}\n"
    )
    subprocess.run([
        "zig", "cc", "-target", "aarch64-linux-gnu", "-shared", "-fPIC", "-nostdlib",
        "-Wl,-soname,libsencore.so", str(stub_c), "-o", str(stub_so)
    ], check=True)
    subprocess.run([
        "zig", "cc", "-target", "aarch64-linux-gnu", "-shared", "-fPIC", "-O2", "-s", "-nostdlib",
        "-Wl,-soname,libJit.so", str(out_c), str(stub_so), "-o", str(out_so)
    ], check=True)

raw = out_so.read_bytes()
assert raw[:4] == b"\x7fELF" and raw[4] == 2 and struct.unpack_from("<H", raw, 18)[0] == 183
assert b"libsencore.so" in raw and b".init_array" in raw
print(f"Compiled {out_so} ({len(raw)} B) sha256={hashlib.sha256(raw).hexdigest()}")
