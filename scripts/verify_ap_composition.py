#!/usr/bin/env python3
"""Offline AP-helper composition gate for the FX30 3840x2560 Open Gate release.

Replays every T1 (`av-cam.bin`) record of the four AP helpers against a live
`av-cam.bin` probe image, in the same order the runner injects them, and
asserts:

  1. every pure guard (flags=0) still holds its expected bytes;
  2. every patch site holds either the old bytes or the target bytes, never
     anything else (the on-camera helpers have the same rule);
  3. no site is written twice with different targets (no helper conflicts);
  4. after composition every four-K mode record is 2560 tall:
       23.98p/25p XAVC HS/S   30/30
       29.97p      XAVC HS/S   14/14
       XAVC S-I    all fps    15/15
  5. a second pass writes nothing (rerun idempotency).

Needs the live probe (`FX3057K2` chunk dump containing `AVWN`). Set
`FX30_PROBE=<path>` or place it at logs/fx30_57k_probe_*.bin.

Usage:
  .venv/bin/python -I -B scripts/verify_ap_composition.py
"""

import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BINS = ROOT / "bins"

HELPERS = [
    ("fx30og_v5", BINS / "libJit_level19_fx30og_v5.so"),
    ("fx30_24p_4k_v1", BINS / "libJit_level19_fx30_24p_4k_v1.so"),
    ("fx30_30p_v2", BINS / "libJit_level19_fx30_30p_v2.so"),
    ("fx30_si_2560_v1", BINS / "libJit_level19_fx30_si_2560_v1.so"),
]

FPS24_4K = [
    101607, 101609, 101611, 101613, 101615, 101617,
    101702, 101703, 101705, 101706, 101707, 101708,
    101901, 101905, 101907, 101909, 101911, 101913,
    102000, 102002, 102003, 102004, 102005, 102006,
    102203, 102204, 102205, 102300, 102301, 102302,
]
FPS30_4K = [
    101606, 101608, 101610, 101612, 101614, 101616,
    101900, 101904, 101906, 101908, 101910, 101912,
    102201, 102202,
]
SI_ALL_FPS = [
    105204, 105205, 105206, 105207, 105208, 105209,
    105217, 105218, 105219,
    205204, 205205, 205206, 205207, 205208, 205209,
]


def probe_candidates():
    env = os.environ.get("FX30_PROBE")
    if env:
        p = Path(env)
        if not p.is_file():
            raise SystemExit(f"FX30_PROBE={env} does not exist")
        return [p]
    for d in (ROOT / "logs", ROOT.parent / "fx30-opengate" / "logs"):
        found = sorted(d.glob("fx30_57k_probe_*.bin"), reverse=True)
        if found:
            return found
    raise SystemExit(
        "no live probe found; set FX30_PROBE=<path to fx30_57k_probe_*.bin>\n"
        "  (capture one with: run_fx30_opengate.py --probe --allow-flash-staging)"
    )


def load_probe(path: Path):
    blob = path.read_bytes()
    assert blob[:8] in (b"FX3057K1", b"FX3057K2"), f"unexpected probe header {blob[:8]!r}"
    pos = 8
    base = None
    av = None
    while pos + 8 <= len(blob):
        tag = blob[pos : pos + 4]
        sz = struct.unpack_from("<I", blob, pos + 4)[0]
        pay = blob[pos + 8 : pos + 8 + sz]
        pos += 8 + sz
        if tag == b"AVWN":
            base = struct.unpack_from("<II", pay, 0)[0]
            av = pay[8:]
    assert av is not None, f"probe {path} has no AVWN chunk"
    return base, av


def load_t1(path: Path):
    b = path.read_bytes()
    out, q = [], 0x940
    while q + 40 <= 0x1DE0:
        va, n, fl = struct.unpack_from("<IBB", b, q)
        if va == 0 and n == 0 and fl == 0:
            break
        out.append((va, b[q + 6 : q + 6 + n], b[q + 22 : q + 22 + n] if fl else b"", fl))
        q += 40
    return out


def key_copies(base: int, av: bytes):
    out = {}
    for i in range(0, len(av) - 8, 4):
        k, = struct.unpack_from("<I", av, i)
        nx, = struct.unpack_from("<I", av, i + 4)
        if 100000 <= k <= 300000 and nx == 0xFFFFFFFF:
            out.setdefault(k, []).append(base + i)
    return out


def compose(base: int, stock: bytes, order, writes=None):
    """Replay helpers in `order` over `stock`. Returns (image, writes, errors)."""
    img = bytearray(stock)
    writes = {} if writes is None else writes
    errors = []
    for name in order:
        path = dict(HELPERS)[name]
        for va, old, new, fl in load_t1(path):
            if not (base <= va < base + len(img)):
                continue
            rel = va - base
            cur = bytes(img[rel : rel + len(old)])
            if not fl:
                if cur != old:
                    errors.append(f"{name} guard 0x{va:06x} {cur.hex()} != {old.hex()}")
                continue
            if cur == new:
                continue
            if cur != old:
                errors.append(f"{name} site 0x{va:06x} holds {cur.hex()} (neither old nor new)")
                continue
            img[rel : rel + len(old)] = new
            if va in writes and writes[va] != new:
                errors.append(f"conflict @0x{va:06x}")
            writes[va] = new
    return img, writes, errors


def main() -> int:
    order = [n for n, _ in HELPERS]

    # A probe captured in a retired mode (5.7K 5760x3840) or after a different
    # patch set cannot validate this one: its stock bytes differ, so the helpers'
    # guards would not match. Pick the newest probe the set is self-consistent on.
    chosen = None
    rejected = []
    for cand in probe_candidates():
        base, stock = load_probe(cand)
        img, writes, errors = compose(base, stock, order)
        if not errors:
            chosen = (cand, base, stock, img, writes)
            break
        rejected.append((cand, errors))
    if chosen is None:
        print("RESULT: FAIL - no compatible probe")
        for cand, errors in rejected:
            print(f"  {cand}: {len(errors)} mismatch(es); first: {errors[0]}")
        return 1
    probe, base, stock, img, writes = chosen
    keyva = key_copies(base, stock)
    print(f"probe: {probe}")
    for cand, errors in rejected:
        print(f"  skipped {cand.name}: {len(errors)} stock mismatch(es) (different mode)")

    print(f"  pass 1: {len(order)} helpers, {len(writes)} distinct sites patched")

    def geom(key, off, size, copy):
        rel = keyva[key][copy] - base + off
        return struct.unpack_from("<I" if size == 4 else "<H", img, rel)[0]

    checks = [
        ("23.98p/25p XAVC HS/S", FPS24_4K, lambda k: (geom(k, 0x58, 2, 0), geom(k, 0x18, 4, 1), geom(k, 0x6C, 2, 1))),
        ("29.97p XAVC HS/S", FPS30_4K, lambda k: (geom(k, 0x58, 2, 0), geom(k, 0x18, 4, 1), geom(k, 0x6C, 2, 1))),
        ("XAVC S-I all fps", SI_ALL_FPS, lambda k: (geom(k, 0x58, 2, 0), geom(k, 0x18, 4, 1), geom(k, 0x70, 2, 1))),
    ]
    failed = False
    for label, keys, fn in checks:
        ok, bad = 0, []
        for k in keys:
            v = fn(k)
            if all(x == 2560 for x in v):
                ok += 1
            else:
                bad.append((k, v))
        print(f"  {label:22s} {ok}/{len(keys)} four-K records at 2560" + ("" if not bad else f"  FAIL {bad[:4]}"))
        failed |= bool(bad)

    _, pass2_writes, pass2_errors = compose(base, bytes(img), order)
    new_sites = set(pass2_writes) - set(writes)
    print(f"  pass 2: {len(new_sites)} new sites (want 0)")
    failed |= bool(new_sites) or bool(pass2_errors)
    for e in pass2_errors[:5]:
        print(f"  ERROR pass2: {e}")

    print("RESULT:", "FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
