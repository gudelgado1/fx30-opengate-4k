#!/usr/bin/env python3
"""Build FX30 3840x2560 XAVC HS/S 4K 23.98p/25p gap-fill AP helper:
  bins/libJit_level19_fx30_24p_4k_v1.so

WHY THIS EXISTS
---------------
`fx30og_v5` (the 23.98p / 25p XAVC HS+S helper) only patches 12 of the 30
four-K S/HS mode records that the camera keeps at the 24 fps table set
(+0x78 == 24). `fx30_30p_v2` patches all 14 of the 30 fps ones. That
asymmetry is the only structural difference between "29.97p never breaks"
and "23.98p breaks", and it is why 23.98p can come back up 16:9-inside-3:2
(the black bottom bar) after a codec-family switch re-selects a mode record
that og_v5 never touched.

The uncovered records are twins of covered ones: `101607` and `101613` are
byte-identical in the 0x100-byte pf record (base `key-0x20`, key at `+0x00`)
apart from the key id and three variant fields: `-0x18` (u8), `+0x36` (u16)
and `+0x3f` (u8), all key-relative. (`+0xe8` is the next record's `+0x08`,
not a field of this record.) og_v5 patches one twin of each pair. When the
switch re-selects the unpatched twin the image path keeps 2160 while the
output record is 2560, which is exactly a 16:9 image letterboxed inside a 3:2
frame.

This helper applies the SAME four-site transformation that og_v5 already
applies to its 12 keys (and that 30p_v2 applies to all 14 of its keys) to
the 18 four-K S/HS records left unpatched:

  23.98p/25p 4K HS/S keys patched here (18):
    101613 101615 101617  101706 101707 101708  101909 101911 101913
    102004 102005 102006  102203 102204 102205  102300 102301 102302

Per key, identically to og_v5:
  - ds_hit + 0x58   u16 2160 -> 2560
  - pf_hit - 0x1a   u16 2160 -> 2560
  - pf_hit + 0x18   u32 2160 -> 2560
  - pf_hit + 0x6c   u16 2160 -> 2560

No key is patched twice: the 12 og_v5 keys and the 18 keys here are disjoint,
so the four AP helpers compose idempotently in a single USB session.
The 4 fixed T1 records and all 19 T2 (`libmpr.so`) records are copied
verbatim from `fx30_si_2560_v1.so`.
"""
import hashlib
import os
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_SO = ROOT / "bins" / "libJit_level19_fx30_si_2560_v1.so"
OUT_SO = ROOT / "bins" / "libJit_level19_fx30_24p_4k_v1.so"

PROBE_CANDIDATES = [
    ROOT / "logs" / "fx30_57k_probe_20261126T222612.bin",
    ROOT.parent / "fx30-opengate" / "logs" / "fx30_57k_probe_20261126T222612.bin",
]

T1_OFF = 0x940
T1_MAX = 132
T1_FIXED = 4
T2_OFF = 0x1DE0
T2_COUNT = 19
OFF_ASCII_COUNT = 0x2A0
OFF_TAG = 0x8B8
OFF_MOV_W2 = 0x32F0
OFF_CMP_X22 = 0x35D8
OFF_CMP_X28 = 0x3F08

# 24 fps (23.98p/25p share this table set) four-K XAVC HS/S records that
# fx30og_v5 does NOT cover.
GAP_KEYS = [
    101613, 101615, 101617,
    101706, 101707, 101708,
    101909, 101911, 101913,
    102004, 102005, 102006,
    102203, 102204, 102205,
    102300, 102301, 102302,
]

# The 12 keys fx30og_v5 already owns; asserted disjoint so the helpers compose.
OG_V5_KEYS = {
    101607, 101609, 101611,
    101702, 101703, 101705,
    101901, 101905, 101907,
    102000, 102002, 102003,
}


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
    for p in PROBE_CANDIDATES:
        if p.is_file():
            break
    else:
        raise SystemExit(
            "live probe dump not found; pass it via FX30_PROBE=<path>\n"
            "  looked in: " + "\n             ".join(str(x) for x in PROBE_CANDIDATES)
        )
    p = Path(os.environ.get("FX30_PROBE", p))
    blob = p.read_bytes()
    assert blob[:8] in (b"FX3057K1", b"FX3057K2"), f"unexpected probe header {blob[:8]!r}"
    pos = 8
    av_base, avwn = 0, b""
    while pos + 8 <= len(blob):
        tag = blob[pos : pos + 4]
        sz = struct.unpack_from("<I", blob, pos + 4)[0]
        pay = blob[pos + 8 : pos + 8 + sz]
        pos += 8 + sz
        if tag == b"AVWN":
            av_base = struct.unpack_from("<II", pay, 0)[0]
            avwn = pay[8:]
    assert avwn, f"probe {p} has no AVWN chunk"
    return p, av_base, avwn


def key_hits(av_base: int, avwn: bytes, key: int):
    pat = struct.pack("<II", key, 0xFFFFFFFF)
    hits, pos = [], 0
    while True:
        idx = avwn.find(pat, pos)
        if idx < 0:
            break
        hits.append(av_base + idx)
        pos = idx + 4
    return hits


def find_key_pair(av_base: int, avwn: bytes, key: int):
    hits = key_hits(av_base, avwn, key)
    ds = [h for h in hits if 0x390000 <= h < 0x3AA000]
    pf = [h for h in hits if 0x3AA000 <= h < 0x3E0000]
    assert len(ds) == 1 and len(pf) == 1, f"Key {key}: hits={[hex(h) for h in hits]} ds={ds} pf={pf}"
    return ds[0], pf[0]


def read_t1(buf: bytes):
    out, q = [], T1_OFF
    while q + 40 <= T2_OFF:
        va, n, fl = struct.unpack_from("<IBB", buf, q)
        if va == 0 and n == 0 and fl == 0:
            break
        out.append((va, buf[q + 6 : q + 6 + n], buf[q + 22 : q + 22 + n] if fl else b"", fl))
        q += 40
    return out


def main():
    probe, av_base, avwn = load_probe()
    assert not (set(GAP_KEYS) & OG_V5_KEYS), "gap keys overlap fx30og_v5 keys"
    assert len(set(GAP_KEYS)) == len(GAP_KEYS), "duplicate gap key"

    base = BASE_SO.read_bytes()
    assert len(base) == 25960
    fixed = read_t1(base)[:T1_FIXED]
    assert len(fixed) == T1_FIXED
    assert [va for va, _, _, _ in fixed] == [0x381B40, 0x3838BC, 0x390630, 0x3926E8], fixed

    h2160 = struct.pack("<H", 2160)
    h2560 = struct.pack("<H", 2560)
    recs = [(va, old, new, fl) for va, old, new, fl in fixed]

    covered = set()
    for k in GAP_KEYS:
        ds, pf = find_key_pair(av_base, avwn, k)
        for off, old_b, new_b, label in (
            (ds + 0x58, h2160, h2560, "ds+0x58"),
            (pf - 0x1A, h2160, h2560, "pf-0x1a"),
            (pf + 0x18, struct.pack("<I", 2160), struct.pack("<I", 2560), "pf+0x18"),
            (pf + 0x6C, h2160, h2560, "pf+0x6c"),
        ):
            rel = off - av_base
            assert 0 <= rel and rel + len(old_b) <= len(avwn), f"OOB {label} key {k} @0x{off:06x}"
            got = avwn[rel : rel + len(old_b)]
            assert got == old_b, f"guard mismatch key {k} {label} @0x{off:06x}: got={got.hex()} exp={old_b.hex()}"
            recs.append((off, old_b, new_b, 1))
            covered.add(off)

    assert len(recs) == T1_FIXED + 4 * len(GAP_KEYS)
    assert len(covered) == 4 * len(GAP_KEYS), "duplicate patch site"
    n1 = len(recs)
    assert n1 <= T1_MAX, f"T1 overflow: {n1} > {T1_MAX}"

    # T2 (libmpr.so) is copied verbatim from the base helper.
    t2_raw = base[T2_OFF : T2_OFF + T2_COUNT * 40]
    t2 = []
    for i in range(T2_COUNT):
        va, n, fl = struct.unpack_from("<IBB", t2_raw, i * 40)
        t2.append((va, t2_raw[i * 40 + 6 : i * 40 + 6 + n],
                   t2_raw[i * 40 + 22 : i * 40 + 22 + n] if fl else b"", fl))
    assert len(t2) == T2_COUNT
    assert [va for va, _, _, _ in t2][:3] == [0x000000, 0x21FF68, 0x2200A0], [hex(v) for v, _, _, _ in t2]

    buf = bytearray(base)
    buf[T1_OFF : T2_OFF] = b"\x00" * (T2_OFF - T1_OFF)
    for i, rec in enumerate(recs):
        buf[T1_OFF + i * 40 : T1_OFF + (i + 1) * 40] = pack_record(*rec)
    for i, rec in enumerate(t2):
        buf[T2_OFF + i * 40 : T2_OFF + (i + 1) * 40] = pack_record(*rec)

    tag = b"fx30_24p_4k_v1"
    buf[OFF_TAG : OFF_TAG + 18] = tag.ljust(18, b"\x00")
    buf[OFF_ASCII_COUNT : OFF_ASCII_COUNT + 8] = f"{n1}".encode("ascii").ljust(8, b"\x00")
    struct.pack_into("<I", buf, OFF_MOV_W2, 0x52800002 | (n1 << 5))
    struct.pack_into("<I", buf, OFF_CMP_X22, 0xF10002DF | (n1 << 10))
    struct.pack_into("<I", buf, OFF_CMP_X28, 0xF100039F | (n1 << 10))

    OUT_SO.write_bytes(bytes(buf))
    sha = hashlib.sha256(buf).hexdigest()
    print(f"probe      : {probe}")
    print(f"built      : {OUT_SO} ({len(buf)} B)")
    print(f"sha256     : {sha}")
    print(f"T1         : {n1}/{T1_MAX} ({T1_FIXED} fixed + {4 * len(GAP_KEYS)} for {len(GAP_KEYS)} keys)")
    print(f"T2         : {T2_COUNT}/{T2_COUNT} verbatim from {BASE_SO.name}")
    print("keys       : " + " ".join(str(k) for k in GAP_KEYS))


if __name__ == "__main__":
    main()
