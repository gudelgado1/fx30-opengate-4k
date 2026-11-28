#!/usr/bin/env python3
"""Generate and compile 3840x2560 unified CP patch v6 (sources/fx30_cp_30p_v6.c -> bins/fx30_cp_30p_v6.so).

Builds cleanly on the 100% static, hardware-verified fx30_cp_30p_v3.so (ZERO runtime RAM tables touched!)
and adds a 42-byte static Thumb-2 .text patch in VDF 0x001e3114 (0x001e322a..0x001e3255):
  - Triggers ONLY when display == HDMI (r10 == 4) AND OSD sub-rect == (480x360) [Movie Cinema Info Display = On]
  - Computes exact 3:2 pillarbox INSIDE the Cinema OSD bars:
      out.w = (out.h * 3) >> 1   (1216x810 in 1080p, 2428x1620 in 4K — zero overlap with top/bottom OSD text)
      out.x = (disp_W - out.w) >> 1  (352 left/right in 1080p, 706 left/right in 4K — pixel-symmetric)
  - Leaves LCD, EVF, Clean HDMI (1620x1080 / 3240x2160 3:2), Stills, Menu, and Playback 100% untouched.
  - Touches ZERO runtime IPC RAM tables (0x00fe08a8..0x01171bxx), so pre-check always succeeds regardless
    of HDMI Info. Display = On/Off and LCD never regresses when plugging/unplugging HDMI.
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


def assemble_hdmi_cinema_patch(cp: bytes) -> tuple[list[tuple[int, int, int]], list[tuple[int, int, int]]]:
    """Assemble Thumb-2 code for 0x001e3224..0x001e3256 and return verified (p32_list, p16_list)."""
    asm = """
.syntax unified
.thumb
.text
.org 0x0
entry_1e3224:
    cmp.w  r10, #4
    bne.n  done_1e3256
    ldr    r0, [sp, #0x2c]
    movw   r1, #0x01e0
    movt   r1, #0x0168
    cmp    r0, r1
    bne.n  done_1e3256
    ldrh.w r0, [sp, #0x3e]
    add.w  r0, r0, r0, lsl #1
    lsrs   r0, r0, #1
    strh.w r0, [sp, #0x3c]
    ldrh.w r1, [sp, #0x24]
    subs   r1, r1, r0
    lsrs   r1, r1, #1
    strh.w r1, [sp, #0x38]
    nop
    nop
.org 0x32
done_1e3256:
    nop
"""
    with tempfile.TemporaryDirectory() as td:
        sfile = Path(td) / "p.s"
        ofile = Path(td) / "p.o"
        sfile.write_text(asm)
        subprocess.run(["clang", "-target", "thumbv7a-none-eabi", "-c", str(sfile), "-o", str(ofile)], check=True)
        dis = subprocess.run(
            ["/usr/bin/objdump", "-d", "--triple=thumbv7a-none-eabi", "--adjust-vma=0x1e3224", str(ofile)],
            capture_output=True, text=True, check=True,
        ).stdout
        print("=== Assembled HDMI Cinema OSD 3:2 patch (0x001e3224..0x001e3256) ===")
        print(dis.strip())

        elf = ofile.read_bytes()
        e_shoff = struct.unpack_from("<I", elf, 32)[0]
        e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", elf, 46)
        shstr_off = struct.unpack_from("<I", elf, e_shoff + e_shstrndx * e_shentsize + 16)[0]
        code = None
        for i in range(e_shnum):
            off = e_shoff + i * e_shentsize
            sh_name, _, _, _, sh_offset, _ = struct.unpack_from("<6I", elf, off)
            end = elf.find(b"\x00", shstr_off + sh_name)
            if elf[shstr_off + sh_name : end] == b".text":
                code = elf[sh_offset : sh_offset + 0x32]
                break
        assert code is not None and len(code) == 0x32

    orig = cp[0x001e3224 - BASE : 0x001e3256 - BASE]
    assert code[:6] == orig[:6], f"Entry cmp.w r10,#4; bne mismatch: {code[:6].hex()} vs {orig[:6].hex()}"

    p32_list = []
    for o in range(0, 0x30, 4):
        ow = struct.unpack_from("<I", orig, o)[0]
        nw = struct.unpack_from("<I", code, o)[0]
        if ow != nw:
            p32_list.append((0x001e3224 + o, ow, nw))

    p16_list = []
    oh = struct.unpack_from("<H", orig, 0x30)[0]
    nh = struct.unpack_from("<H", code, 0x30)[0]
    if oh != nh:
        p16_list.append((0x001e3254, oh, nh))

    return p32_list, p16_list


cp = DUMP.read_bytes()
hdmi_p32, hdmi_p16 = assemble_hdmi_cinema_patch(cp)

uni = (SRC / "fx30_cp_unified.c").read_text()

extra_p16_lines = [
    "  /* 30p (M2/M4) native div=2 (1x 29.97003 Hz = 33.367 ms, VMAXh=3528 >> S3=2020, stock HMAX=340 & Col 1) */",
    "  {0x00d11090UL,     1,     2, 1}, /* t24_M2_div (+0x08: 1 -> 2, 59.94Hz -> 29.97Hz) */",
    "  {0x00d110c8UL,     1,     2, 1}, /* t24_M4_div (+0x08: 1 -> 2, 59.94Hz -> 29.97Hz) */",
    "  /* DrvM2 (0x020d9664) div=2 fields */",
    "  {0x020d9674UL,     1,     2, 0}, /* DrvM2_div (+0x10) */",
    "  {0x020d972aUL,  1764,  3528, 0}, /* DrvM2_VMAXh1 (+0xc6) */",
    "  {0x020d972cUL,  1764,  3528, 0}, /* DrvM2_VMAXh2 (+0xc8) */",
    "  {0x020d9734UL, 11094, 22187, 0}, /* DrvM2_d0_lo (+0xd0: 0x008256ab = 8541867) */",
    "  {0x020d9736UL,    65,   130, 0}, /* DrvM2_d0_hi (+0xd2) */",
    "  {0x020d974cUL,  4271,  8542, 0}, /* DrvM2_e8 (+0xe8: 33.367 ms >> ec=4822) */",
    "  {0x020d978eUL,  1764,  3528, 0}, /* DrvM2_ZAF_VMAXh1 (+0x12a) */",
    "  {0x020d9790UL,  1764,  3528, 0}, /* DrvM2_ZAF_VMAXh2 (+0x12c) */",
    "  {0x020d9798UL, 11094, 22187, 0}, /* DrvM2_ZAF_d0_lo (+0x134) */",
    "  {0x020d979aUL,    65,   130, 0}, /* DrvM2_ZAF_d0_hi (+0x136) */",
    "  {0x020d97b0UL,  4271,  8542, 0}, /* DrvM2_ZAF_e8 (+0x14c) */",
    "  /* DrvM4 (0x020d9924) div=2 fields */",
    "  {0x020d9934UL,     1,     2, 0}, /* DrvM4_div (+0x10) */",
    "  {0x020d99eaUL,  1764,  3528, 0}, /* DrvM4_VMAXh1 (+0xc6) */",
    "  {0x020d99ecUL,  1764,  3528, 0}, /* DrvM4_VMAXh2 (+0xc8) */",
    "  {0x020d99f4UL, 11094, 22187, 0}, /* DrvM4_d0_lo (+0xd0: 0x008256ab = 8541867) */",
    "  {0x020d99f6UL,    65,   130, 0}, /* DrvM4_d0_hi (+0xd2) */",
    "  {0x020d9a0cUL,  4271,  8542, 0}, /* DrvM4_e8 (+0xe8: 33.367 ms >> ec=4822) */",
    "  {0x020d9a4eUL,  1764,  3528, 0}, /* DrvM4_ZAF_VMAXh1 (+0x12a) */",
    "  {0x020d9a50UL,  1764,  3528, 0}, /* DrvM4_ZAF_VMAXh2 (+0x12c) */",
    "  {0x020d9a58UL, 11094, 22187, 0}, /* DrvM4_ZAF_d0_lo (+0x134) */",
    "  {0x020d9a5aUL,    65,   130, 0}, /* DrvM4_ZAF_d0_hi (+0x136) */",
    "  {0x020d9a70UL,  4271,  8542, 0}, /* DrvM4_ZAF_e8 (+0x14c) */",
]
for addr, oh, nh in hdmi_p16:
    extra_p16_lines.append(f"  {{0x{addr:08x}UL, {oh:5d}, {nh:5d}, 0}}, /* VDF 0x001e3254 HDMI Cinema OSD tail nop */")
extra_p16_lines.append("};")

uni, n_end = re.subn(r"\n\};\n(#define NP16 )", "\n" + "\n".join(extra_p16_lines) + "\n\\1", uni, count=1)
assert n_end == 1, "Failed to insert extra P16 entries"

extra_p8_lcd = """  {0x001e303cUL, 0x07, 0x03}, /* VDF 0x001e3024 TBB pic=2 (16:9) -> 0x001e3040 (3:2) */
};"""
uni, n_p8 = re.subn(r"\n\};\n(#define NP8 )", "\n" + extra_p8_lcd + "\n\\1", uni, count=1)
assert n_p8 == 1, "Failed to insert VDF TBB P8 entry"

old_p32_block = """  {0x001e2d38UL, 0x00000003UL, 0x00000000UL}, /* LCD fit mode panel 0: letterbox -> fill */
  {0x001e2d3cUL, 0x00000003UL, 0x00000000UL}, /* LCD fit mode panel 1: letterbox -> fill */
  {0x001e2d50UL, 0x00000003UL, 0x00000000UL}, /* LCD fit mode alt: letterbox -> fill */"""

hdmi_p32_lines = [
    "  /* VDF 0x001e3114 HDMI Cinema OSD (480x360) -> exact 3:2 pillarbox (1216x810 in 1080p, 2428x1620 in 4K) */"
]
for addr, ow, nw in hdmi_p32:
    hdmi_p32_lines.append(f"  {{0x{addr:08x}UL, 0x{ow:08x}UL, 0x{nw:08x}UL}}, /* VDF HDMI Cinema 3:2 */")

new_p32_block = "\n".join([
    "  /* FX30 4:3 LCD true 3:2 letterbox + Clean HDMI 16:9 true 3:2 pillarbox */",
    "  {0x001e2cecUL, 0x2000d101UL, 0x2000e001UL}, /* VDF 0x001e2ce8 bne -> b: let (HDMI 16:9, Movie) use table */",
    "  {0x001e2d40UL, 0x00000000UL, 0x00000002UL}, /* HDMI 16:9 + Movie 3:2: fill (0) -> pillarbox (2) */",
    "  {0x001e3048UL, 0x0e09f04fUL, 0x0e02f04fUL}, /* VDF 0x001e3024 pic=2 mov.w lr,#9 -> #2 (3:2 H) */",
    "  {0x001e304cUL, 0xe0072010UL, 0xe0072003UL}, /* VDF 0x001e3024 pic=2 movs r0,#16 -> #3 (3:2 W) */",
    *hdmi_p32_lines,
    "  /* FX30 4:3 panel AF/tracking rects: 16:9 (0,60,640,360) -> 3:2 (0,26,640,428) */",
    "  {0x00de78f4UL, 0x003c0000UL, 0x001a0000UL}, /* cpActAfWindow blk0[3] x,y -> (0,26) */",
    "  {0x00de78f8UL, 0x01680280UL, 0x01ac0280UL}, /* cpActAfWindow blk0[3] w,h -> (640,428) */",
    "  {0x00de7944UL, 0x003c0000UL, 0x001a0000UL}, /* cpActAfWindow blk2[13] x,y -> (0,26) */",
    "  {0x00de7948UL, 0x01680280UL, 0x01ac0280UL}, /* cpActAfWindow blk2[13] w,h -> (640,428) */",
    "  {0x00de796cUL, 0x003c0000UL, 0x001a0000UL}, /* cpActAfWindowRemoteSend blk0[3] x,y -> (0,26) */",
    "  {0x00de7970UL, 0x01680280UL, 0x01ac0280UL}, /* cpActAfWindowRemoteSend blk0[3] w,h -> (640,428) */",
    "  {0x00de79bcUL, 0x003c0000UL, 0x001a0000UL}, /* cpActAfWindowRemoteSend blk2[13] x,y -> (0,26) */",
    "  {0x00de79c0UL, 0x01680280UL, 0x01ac0280UL}, /* cpActAfWindowRemoteSend blk2[13] w,h -> (640,428) */",
    "  {0x00de79e4UL, 0x003c0000UL, 0x001a0000UL}, /* cpActTrackingFrame blk0[3] x,y -> (0,26) */",
    "  {0x00de79e8UL, 0x01680280UL, 0x01ac0280UL}, /* cpActTrackingFrame blk0[3] w,h -> (640,428) */",
    "  {0x00de7a34UL, 0x003c0000UL, 0x001a0000UL}, /* cpActTrackingFrame blk2[13] x,y -> (0,26) */",
    "  {0x00de7a38UL, 0x01680280UL, 0x01ac0280UL}, /* cpActTrackingFrame blk2[13] w,h -> (640,428) */",
])
assert old_p32_block in uni, "Failed to find old LCD P32 block"
uni = uni.replace(old_p32_block, new_p32_block, 1)

uni = uni.replace("/tmp_wbshd/cp_", "/tmp_wbshd/cp30v6_")

# Verify every patch against fx30_cp_dump.bin and check for zero byte overlaps
patched_cp = bytearray(cp)
seen_bytes = set()
pages = set()
for m in re.finditer(r"\{(0x[0-9a-fA-F]+)UL,\s*(\d+),\s*(\d+),\s*[01]\}", uni):
    addr = int(m.group(1), 16)
    oldv, newv = int(m.group(2)), int(m.group(3))
    pages.add(addr & ~0xFFF)
    for k in range(2):
        assert (addr + k) not in seen_bytes, f"Duplicate P16 byte @ 0x{addr+k:08x}"
        seen_bytes.add(addr + k)
    got = struct.unpack_from("<H", cp, addr - BASE)[0]
    assert got == oldv, f"P16 dump mismatch @ 0x{addr:08x}: dump={got}, oldv={oldv}"
    struct.pack_into("<H", patched_cp, addr - BASE, newv)
for m in re.finditer(r"\{(0x[0-9a-fA-F]+)UL,\s*0x([0-9a-fA-F]{2}),\s*0x([0-9a-fA-F]{2})\}", uni):
    addr = int(m.group(1), 16)
    oldv, newv = int(m.group(2), 16), int(m.group(3), 16)
    pages.add(addr & ~0xFFF)
    assert addr not in seen_bytes, f"Duplicate P8 byte @ 0x{addr:08x}"
    seen_bytes.add(addr)
    got = cp[addr - BASE]
    assert got == oldv, f"P8 dump mismatch @ 0x{addr:08x}: dump={got:#x}, oldv={oldv:#x}"
    patched_cp[addr - BASE] = newv
for m in re.finditer(r"\{(0x[0-9a-fA-F]+)UL,\s*0x([0-9a-fA-F]{8})UL,\s*0x([0-9a-fA-F]{8})UL\}", uni):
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

# Disassemble patched 0x001e321c..0x001e3264 directly from patched_cp to verify exact round-trip!
with tempfile.TemporaryDirectory() as td:
    sfile = Path(td) / "v.s"
    ofile = Path(td) / "v.o"
    chunk = patched_cp[0x001e321c - BASE : 0x001e3264 - BASE]
    sfile.write_text(".syntax unified\n.text\n.thumb\n$t:\n.byte " + ", ".join(f"0x{b:02x}" for b in chunk) + "\n")
    subprocess.run(["clang", "-target", "thumbv7a-none-eabi", "-c", str(sfile), "-o", str(ofile)], check=True)
    dis = subprocess.run(
        ["/usr/bin/objdump", "-d", "--triple=thumbv7a-none-eabi", "--adjust-vma=0x1e321c", str(ofile)],
        capture_output=True, text=True, check=True,
    ).stdout
    print("\n=== Round-trip disassembly of patched CP 0x001e321c..0x001e3264 ===")
    print(dis.strip())

out_c = SRC / "fx30_cp_30p_v6.c"
out_c.write_text(uni)
print(f"\nWrote {out_c} (verified all P16/P8/P32 across {len(pages)} CP 4KB pages against {DUMP.name})")

out_so = BINS / "fx30_cp_30p_v6.so"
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
