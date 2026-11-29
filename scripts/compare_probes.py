"""Compare two FX30 57K probe dumps: did the 23.98p gap-fill survive on hardware?

Usage:
  python3 compare_probes.py <baseline.bin> <live.bin>
"""
import struct
import sys
from pathlib import Path

FPS24 = [101607, 101609, 101611, 101613, 101615, 101617,
         101702, 101703, 101705, 101706, 101707, 101708,
         101901, 101905, 101907, 101909, 101911, 101913,
         102000, 102002, 102003, 102004, 102005, 102006,
         102203, 102204, 102205, 102300, 102301, 102302]
FPS30 = [101606, 101608, 101610, 101612, 101614, 101616,
         101900, 101904, 101906, 101908, 101910, 101912,
         102201, 102202]
OG12 = {101607, 101609, 101611, 101702, 101703, 101705,
        101901, 101905, 101907, 102000, 102002, 102003}


def load(path):
    blob = Path(path).read_bytes()
    assert blob[:8] in (b"FX3057K1", b"FX3057K2"), f"{path}: bad header {blob[:8]!r}"
    pos, base, av = 8, None, None
    while pos + 8 <= len(blob):
        tag = blob[pos:pos + 4]
        sz = struct.unpack_from("<I", blob, pos + 4)[0]
        pay = blob[pos + 8:pos + 8 + sz]
        pos += 8 + sz
        if tag == b"AVWN":
            base = struct.unpack_from("<I", pay, 0)[0]
            av = pay[8:]
    assert av is not None, f"{path}: no AVWN chunk"
    return base, av


def copies(base, av, key):
    pat = struct.pack("<II", key, 0xFFFFFFFF)
    out, i = [], 0
    while True:
        i = av.find(pat, i)
        if i < 0:
            break
        out.append(base + i)
        i += 4
    return out


def u16(av, base, va, off):
    return struct.unpack_from("<H", av, va - base + off)[0]


def u32(av, base, va, off):
    return struct.unpack_from("<I", av, va - base + off)[0]


def sites(base, av, key):
    """The four sites fx30og_v5 / fx30_24p_4k_v1 patch, as current values."""
    ds, pf = copies(base, av, key)
    return {
        "ds+0x58": u16(av, base, ds, 0x58),
        "pf-0x1a": u16(av, base, pf, -0x1A),
        "pf+0x18": u32(av, base, pf, 0x18),
        "pf+0x6c": u16(av, base, pf, 0x6C),
    }


def report(label, path):
    base, av = load(path)
    print(f"\n=== {label}: {Path(path).name}  base=0x{base:06x} len=0x{len(av):x}")
    for name, keys in (("23.98p/25p (24 fps table)", FPS24), ("29.97p (30 fps table)", FPS30)):
        ok = partial = bad = 0
        bad_keys = []
        for k in keys:
            v = sites(base, av, k)
            vals = list(v.values())
            if all(x == 2560 for x in vals):
                ok += 1
            elif all(x == 2160 for x in vals):
                bad += 1
                bad_keys.append((k, v))
            else:
                partial += 1
                bad_keys.append((k, v))
        print(f"  {name}: 2560={ok}  2160={bad}  mixed={partial}  (of {len(keys)})")
        for k, v in bad_keys:
            tag = "OG " if k in OG12 else "GAP"
            print(f"    {tag} {k}: " + "  ".join(f"{n}={x}" for n, x in v.items()))
    # shared fixed records
    for va, name in ((0x390630, "0x390630"), (0x3926E8, "0x3926E8")):
        if base <= va < base + len(av):
            print(f"  fixed {name}: " + av[va - base:va - base + 12].hex())
    return base, av


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    b_base, b_av = report("BASELINE", sys.argv[1])
    l_base, l_av = report("LIVE", sys.argv[2])
    if (b_base, len(b_av)) != (l_base, len(l_av)):
        print("\n!! probe geometry differs; values not comparable")
        return
    diffs = [(i, b_av[i], l_av[i]) for i in range(len(b_av)) if b_av[i] != l_av[i]]
    print(f"\n=== raw AVWN byte diffs: {len(diffs)}")
    for i, a, b in diffs[:80]:
        print(f"  0x{b_base + i:06x}: {a:02x} -> {b:02x}")


if __name__ == "__main__":
    main()
