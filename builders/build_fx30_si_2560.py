#!/usr/bin/env python3
"""Build FX30 3840x2560 XAVC S-I 4K (All-Intra) AP helper:
  bins/libJit_level19_fx30_si_2560_v1.so

Covers ALL 15 FX30 XAVC S-I 4K (UHD 3840x2160 -> 3840x2560) keys for 23.98p, 25p, and 29.97p:
  - 23.98p: 105206, 105209, 105219 (dual-core), 205206, 205209 (single-core)
  - 25p:    105205, 105208, 105218 (dual-core), 205205, 205208 (single-core)
  - 29.97p: 105204, 105207, 105217 (dual-core), 205204, 205207 (single-core)

Patches per key:
  - DS+0x58 (height u16: 2160 -> 2560)
  - PF+0x0e (height u16: 2160 -> 2560)
  - PF+0x40 (height u32: 2160 -> 2560)
  - PF+0x5e (rows_first_core u16: 1072 -> 1280 = 2560/2)
  - PF+0x98 (AVC height u16: 2160 -> 2560)
  - PF+0xaf (AVC level u8: 51 [0x33] -> 60 [0x3c], since 240x160 = 38,400 MBs > L5.1 36,864)

Base guards, A3-clip (3840x2560), A0-unit (single-core 4K order), and all 19 T2 (libmpr.so)
records are copied verbatim from libJit_level19_fx30og_v4.so so fx30og_v4 + fx30_30p_v1 +
fx30_si_2560_v1 compose 100% idempotently in a single USB session.
"""
import hashlib
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_SO = ROOT / "bins" / "libJit_level19_fx30og_v4.so"
LIVE_PROBE = ROOT / "logs" / "fx30_57k_probe_20261126T222612.bin"
OUT_SO = ROOT / "bins" / "libJit_level19_fx30_si_2560_v1.so"

T1_OFF = 0x940
T1_MAX = 132
T2_OFF = 0x1DE0
OFF_ASCII_COUNT = 0x2A0
OFF_TAG = 0x8B8
OFF_MOV_W2 = 0x32F0
OFF_CMP_X22 = 0x35D8
OFF_CMP_X28 = 0x3F08

SI_KEYS = [
    105204, 105205, 105206, 105207, 105208, 105209,
    105217, 105218, 105219,
    205204, 205205, 205206, 205207, 205208, 205209,
]


def pack_record(va: int, old_bytes: bytes, new_bytes: bytes, flags: int = 1) -> bytes:
    assert 1 <= len(old_bytes) <= 16
    assert len(new_bytes) == len(old_bytes) or flags == 0
    return (
        struct.pack("<IBB", va, len(old_bytes), flags)
        + old_bytes.ljust(16, b"\x00")
        + (new_bytes if flags else b"").ljust(16, b"\x00")
        + b"\x00\x00"
    )


def load_probe():
    blob = LIVE_PROBE.read_bytes()
    assert blob[:8] in (b"FX3057K1", b"FX3057K2")
    pos = 8
    av_base, avwn = 0, b""
    mprw = {}
    while pos + 8 <= len(blob):
        tag = blob[pos : pos + 4]
        sz = struct.unpack_from("<I", blob, pos + 4)[0]
        pay = blob[pos + 8 : pos + 8 + sz]
        pos += 8 + sz
        if tag == b"AVWN":
            av_base = struct.unpack_from("<II", pay, 0)[0]
            avwn = pay[8:]
        elif tag == b"MPRW":
            mo = struct.unpack_from("<II", pay, 0)[0]
            mprw[mo] = pay[8:]
    assert avwn and mprw, "Probe dump missing AVWN or MPRW chunks"
    return av_base, avwn, mprw


def read_mpr(mprw: dict, va: int, n: int) -> bytes:
    for mo, buf in mprw.items():
        if mo <= va and va + n <= mo + len(buf):
            return buf[va - mo : va - mo + n]
    raise AssertionError(f"libmpr offset 0x{va:06x}+{n} not in MPRW probe windows")


def find_key_pair(av_base: int, avwn: bytes, key: int) -> tuple[int, int]:
    pat = struct.pack("<II", key, 0xFFFFFFFF)
    hits, pos = [], 0
    while True:
        idx = avwn.find(pat, pos)
        if idx < 0:
            break
        hits.append(av_base + idx)
        pos = idx + 4
    ds_hits = [h for h in hits if 0x390000 <= h < 0x3AA000]
    pf_hits = [h for h in hits if 0x3AA000 <= h < 0x3E0000]
    assert len(ds_hits) == 1 and len(pf_hits) == 1, f"Key {key}: ds={ds_hits} pf={pf_hits}"
    return ds_hits[0], pf_hits[0] - 0x28


def main():
    av_base, avwn, mprw = load_probe()

    recs = [
        (0x381B40, bytes.fromhex("d8882701c0ffffffd8882701c0ffffff"), b"", 0),
        (0x3838BC, bytes.fromhex("c0fffffff89f2801c0ffffff20a02801"), b"", 0),
        (0x390630, struct.pack("<3I", 8192, 4320, 3), struct.pack("<3I", 3840, 2560, 23), 1),
        (0x3926E8, bytes.fromhex("00000000730400007604000079040000"),
                   bytes.fromhex("7704000086040000740400007a040000"), 1),
    ]

    for k in SI_KEYS:
        ds, pf = find_key_pair(av_base, avwn, k)
        recs.extend([
            (ds + 0x58, struct.pack("<H", 2160), struct.pack("<H", 2560), 1),
            (pf + 0x0E, struct.pack("<H", 2160), struct.pack("<H", 2560), 1),
            (pf + 0x40, struct.pack("<I", 2160), struct.pack("<I", 2560), 1),
            (pf + 0x5E, struct.pack("<H", 1072), struct.pack("<H", 1280), 1),
            (pf + 0x98, struct.pack("<H", 2160), struct.pack("<H", 2560), 1),
            (pf + 0xAF, b"\x33", b"\x3c", 1),
        ])

    for va, old_b, _, _ in recs:
        rel = va - av_base
        assert 0 <= rel and rel + len(old_b) <= len(avwn), f"OOB 0x{va:06x}"
        got = avwn[rel : rel + len(old_b)]
        assert got == old_b, f"Guard mismatch @0x{va:06x}: got={got.hex()} exp={old_b.hex()}"

    n1 = len(recs)
    assert n1 <= T1_MAX, f"T1 overflow: {n1} > {T1_MAX}"

    buf = bytearray(BASE_SO.read_bytes())
    assert len(buf) == 25960
    assert buf[OFF_TAG : OFF_TAG + 18] == b"fx30og_v4\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    assert buf[OFF_ASCII_COUNT : OFF_ASCII_COUNT + 8] == b"112\x00\x00\x00\x00\x00"
    assert struct.unpack_from("<I", buf, OFF_MOV_W2)[0] == 0x52800E02
    assert struct.unpack_from("<I", buf, OFF_CMP_X22)[0] == 0xF101C2DF
    assert struct.unpack_from("<I", buf, OFF_CMP_X28)[0] == 0xF101C39F

    # Build complete 19-slot T2 (libmpr.so) for 3840x2560 covering ALL 5 comb rows (0,2,5,7,9)
    # and ALL 5 wtr rows (0,2,5,7,9) including row 9 = XAVC S-I 4K All-Intra!
    h_2160 = struct.pack("<H", 2160)
    h_2560 = struct.pack("<H", 2560)
    t2 = [
        (0x000000, bytes.fromhex("7f454c46020101030000000000000000"), b"", 0),
        (0x21FF68, bytes.fromhex("060e8152"), bytes.fromhex("06408152"), 1),  # avc1 mov w6,#2160 -> #2560
        (0x2200A0, bytes.fromhex("060e8152"), bytes.fromhex("06408152"), 1),  # hvc1 mov w6,#2160 -> #2560
        (0x1164B0, bytes.fromhex("000e8152"), bytes.fromhex("00408152"), 1),  # mov w0,#2160 -> #2560
        (0x21FF5C, bytes.fromhex("03008052"), b"", 0),
        (0x21FF60, bytes.fromhex("44018052"), b"", 0),
        (0x21FF64, bytes.fromhex("45008052"), b"", 0),
        (0x21FF6C, bytes.fromhex("07e08152"), b"", 0),
        (0x220090, bytes.fromhex("22008052"), b"", 0),
        # comb[0, 2, 5, 7, 9] height 2160 -> 2560 (row 9 = XAVC S-I 4K!)
        (0x2CB13E, h_2160, h_2560, 1),
        (0x2CB16E, h_2160, h_2560, 1),
        (0x2CB1B6, h_2160, h_2560, 1),
        (0x2CB1E6, h_2160, h_2560, 1),
        (0x2CB216, h_2160, h_2560, 1),
        # wtr[0, 2, 5, 7, 9] height 2160 -> 2560 (row 9 = XAVC S-I 4K!)
        (0x2E0BB6, h_2160, h_2560, 1),
        (0x2E0BEE, h_2160, h_2560, 1),
        (0x2E0C42, h_2160, h_2560, 1),
        (0x2E0C7A, h_2160, h_2560, 1),
        (0x2E0CB2, h_2160, h_2560, 1),
    ]
    assert len(t2) == 19
    for va, old_b, _, _ in t2[1:]:
        got = read_mpr(mprw, va, len(old_b))
        assert got == old_b, f"MPRW guard mismatch @0x{va:06x}: got={got.hex()} exp={old_b.hex()}"

    buf[T1_OFF : T2_OFF] = b"\x00" * (T2_OFF - T1_OFF)
    for i, rec in enumerate(recs):
        buf[T1_OFF + i * 40 : T1_OFF + (i + 1) * 40] = pack_record(*rec)
    for i, rec in enumerate(t2):
        buf[T2_OFF + i * 40 : T2_OFF + (i + 1) * 40] = pack_record(*rec)

    buf[OFF_TAG : OFF_TAG + 18] = b"fx30_si_2560_v1".ljust(18, b"\x00")
    buf[OFF_ASCII_COUNT : OFF_ASCII_COUNT + 8] = f"{n1}".encode("ascii").ljust(8, b"\x00")
    struct.pack_into("<I", buf, OFF_MOV_W2, 0x52800002 | (n1 << 5))
    struct.pack_into("<I", buf, OFF_CMP_X22, 0xF10002DF | (n1 << 10))
    struct.pack_into("<I", buf, OFF_CMP_X28, 0xF100039F | (n1 << 10))

    OUT_SO.write_bytes(buf)
    sha = hashlib.sha256(buf).hexdigest()
    print(f"Built {OUT_SO} ({len(buf)} B, sha256={sha}) T1={n1}/{T1_MAX} (15 XAVC S-I 4K keys), T2=19/19 verbatim from fx30og_v4")


if __name__ == "__main__":
    main()
