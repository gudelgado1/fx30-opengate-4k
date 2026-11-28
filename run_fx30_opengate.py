#!/usr/bin/env python3
"""Sony ILME-FX30 (FW 6.01) — 4K Open Gate 3:2 Pro (3840x2560) clean runner.
USB helper staging writes temporarily to flash-backed /tmp/jiritsu (/dev/nflasha6).
"""
import argparse
import hashlib
import importlib.util
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
BINS = BASE / "bins"
LOGS = BASE / "logs"
CT1 = BASE / "kit" / "camera_tests" / "CT1_usb_first_contact"
LISTER = CT1 / "ct1_stage2_service.py"

sys.path.insert(0, str(CT1))

AP_BINS = {
    "fx30og_v5": (
        BINS / "libJit_level19_fx30og_v5.so",
        "f693d89abca68ffae1d64d159d12c1230e23a0413ddb3502621b6786c3316305",
    ),
    "fx30_30p_v2": (
        BINS / "libJit_level19_fx30_30p_v2.so",
        "4c1f4dbc26257b32c3da5a0178ca2b73707c1db6e912563d0d41aa0221f4e66f",
    ),
    "fx30_si_2560_v1": (
        BINS / "libJit_level19_fx30_si_2560_v1.so",
        "959839a1ad645e2073e5444247df64b643453b052d5e2112ca523431ab0fb5e6",
    ),
    "fx30_24p_4k_v1": (
        BINS / "libJit_level19_fx30_24p_4k_v1.so",
        "64478fdecce32dacba8069489064477eabfcdca9c7903a2c46653ec168f3dfa7",
    ),
}

CP_BINS = {
    "fx30_cp_30p_v7": (
        BINS / "fx30_cp_30p_v7.so",
        "ce6a593020a4d369b2ae67840e2bbb9575ba9db62c725c243cee757947618dad",
    ),
    "fx30_dmmwb_safe_v2": (
        BINS / "fx30_dmmwb_safe_v2.so",
        "454941d7d03073212d3972b70c7363ed2d0cca484689038cdb5123cd671d0f3b",
    ),
    "fx30_read_probe_v2": (
        BINS / "fx30_read_probe_v2.so",
        "43c0ec9d8b976b70863859d8c7f4ede0f6324cdd536b66904cad35603d4f1cb7",
    ),
}

SET_FILE_PATH, GET_FILE2, SET_FILE2, FILE_DELETE2 = 0x400F, 0x4011, 0x4010, 0x4012
LIB_PATH = b"/tmp/jiritsu/libJit.so"
AP_RESULT_PATH = b"../../tmp_wbshd/readcheck_result.txt"
BUSY_PATH = b"../../tmp/jbusy"


def verify_offline() -> int:
    print("=== OFFLINE INTEGRITY CHECK ===")
    ok = True
    for name, (path, expected_sha) in AP_BINS.items():
        if not path.is_file():
            print(f"  [MISSING] {name}: {path}")
            ok = False
            continue
        raw = path.read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        is_elf = raw[:4] == b"\x7fELF" and raw[4] == 2 and struct.unpack_from("<H", raw, 18)[0] == 183
        match = (got == expected_sha) and is_elf
        print(f"  [{'OK' if match else 'BAD'}] {name:18s} ({len(raw)} B) sha256={got[:16]}... aarch64={is_elf}")
        if not match:
            ok = False
    for name, (path, expected_sha) in CP_BINS.items():
        if not path.is_file():
            print(f"  [MISSING] {name}: {path}")
            ok = False
            continue
        raw = path.read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        is_elf = raw[:4] == b"\x7fELF" and raw[4] == 2 and struct.unpack_from("<H", raw, 18)[0] == 183
        has_sencore = b"libsencore.so" in raw
        has_init = b".init_array" in raw
        good = (got == expected_sha) and is_elf and has_init and has_sencore
        print(
            f"  [{'OK' if good else 'BAD'}] {name:18s} ({len(raw)} B) "
            f"sha256={got[:16]}... aarch64={is_elf} libsencore={has_sencore} init_array={has_init}"
        )
        if not good:
            ok = False
    return 0 if ok else 1


def usb_state() -> str:
    r = subprocess.run(
        [sys.executable, "-I", "-B", str(LISTER), "--list"],
        capture_output=True,
        text=True,
        errors="replace",
        cwd=str(CT1),
    )
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()
        raise SystemExit(f"Falha ao listar dispositivos USB ({sys.executable}):\n{msg}")
    m = re.search(r"libusb sees: (\d+) Sony mass-storage device\(s\).*?, (\d+) Sony service device\(s\)", r.stdout)
    if not m:
        return "other"
    return "drive" if int(m.group(1)) == 1 and int(m.group(2)) == 0 else "service" if int(m.group(2)) else "other"


def wait_for_drive(first: bool, mode_hint: str = "STILLS (Photo)"):
    if not first:
        print("\n>>> Desconecte o cabo USB-C da camera e conecte novamente (Mass Storage).")
        print(">>> Se aparecer 'Image Transfer (MSC)' na tela, aperte o botao central.")
        end_u = time.time() + 30
        while time.time() < end_u and usb_state() == "drive":
            time.sleep(0.5)
    asked = False
    while True:
        if usb_state() == "drive":
            time.sleep(1.5)
            return
        if not asked:
            print(f"\n>>> Aguardando FX30 em USB Mass Storage ({mode_hint})...")
            asked = True
        time.sleep(1)


def open_service_session(name: str, allowed_paths: set, read_only: bool = False):
    import ct1_common as c
    import ct1_stage2_service as service

    c.use_pmca()
    from pmca.usb.sony import SonySenserAuthDevice, SonySenserCamera, SonySenserDevice

    rules = {
        (c.PFUNC_ADJUST, 0x1001, SET_FILE_PATH): ("SET_FILE_PATH", lambda p: p[:1] == b"\x00" and p[1:] in allowed_paths),
        (c.PFUNC_ADJUST, 0x1001, GET_FILE2): ("GET_FILE2", lambda p: p == b"\x00\xff\x00"),
    }
    if not read_only:
        rules.update({
            (c.PFUNC_ADJUST, 0x1001, SET_FILE2): ("SET_FILE2", lambda p: p[:3] == b"\x00\xff\x00"),
            (c.PFUNC_ADJUST, 0x1001, FILE_DELETE2): ("FILE_DELETE2", lambda p: p == b"\x00\xff"),
        })

    class FlexGuard(c.ServiceGuard):
        def _send(self, pFunc, data, _oData):
            dev = self._device
            hdr = struct.pack(c.SENSER_HEADER, len(data), pFunc, dev._sequence, 0, 0, 0, 0)
            dev.driver.write(hdr + bytes(data))
            resp, out = c.read_service_answer(dev.driver, dev._sequence, self.session.log)
            dev._sequence += 1
            return resp, out

    session = c.Session(name, test="FX30OG")
    inner = service.connect(session)
    drv = c.GuardedDriver(inner, session, "senser")
    auth = SonySenserAuthDevice(drv)
    auth.start()
    auth.authenticate()
    dev = SonySenserDevice(drv)
    FlexGuard(dev, session, rules)
    cam = SonySenserCamera(dev)
    return session, auth, cam


def cmd(cam, code, payload):
    ans = cam._sendAdjustControlPacket(0x1001, code, payload)
    if len(ans) < 4:
        return None, b""
    return struct.unpack_from("<I", ans)[0], ans[4:]


def run_ap_step(cam, design: str):
    so_path, _ = AP_BINS[design]
    LOGS.mkdir(parents=True, exist_ok=True)
    print(f"\n=== Injecting AP Helper: {design} ({so_path.stat().st_size} B) ===")
    cmd(cam, SET_FILE_PATH, b"\x00" + BUSY_PATH)
    bst, _ = cmd(cam, GET_FILE2, b"\x00\xff\x00")
    if bst == 0:
        raise SystemExit("/tmp/jbusy exists on camera; aborting safely.")

    cmd(cam, SET_FILE_PATH, b"\x00" + LIB_PATH)
    cmd(cam, FILE_DELETE2, b"\x00\xff")
    cmd(cam, SET_FILE_PATH, b"\x00" + AP_RESULT_PATH)
    cmd(cam, FILE_DELETE2, b"\x00\xff")

    cmd(cam, SET_FILE_PATH, b"\x00" + LIB_PATH)
    st, _ = cmd(cam, SET_FILE2, b"\x00\xff\x00" + so_path.read_bytes())
    print(f"  write/load status: {st}")
    time.sleep(0.5)

    cmd(cam, SET_FILE_PATH, b"\x00" + LIB_PATH)
    cmd(cam, FILE_DELETE2, b"\x00\xff")

    cmd(cam, SET_FILE_PATH, b"\x00" + AP_RESULT_PATH)
    rst, rbytes = cmd(cam, GET_FILE2, b"\x00\xff\x00")
    result_text = rbytes.decode("latin1", errors="replace") if rbytes else ""
    (LOGS / f"{design}_result.txt").write_text(result_text, encoding="utf-8")
    print(f"  result status={rst}, bytes={len(rbytes)}, saved -> logs/{design}_result.txt")
    for line in result_text.splitlines()[-8:]:
        print(f"    {line}")
    cmd(cam, SET_FILE_PATH, b"\x00" + AP_RESULT_PATH)
    cmd(cam, FILE_DELETE2, b"\x00\xff")
    if "NOT DONE" in result_text or (rst != 0 and not rbytes):
        raise SystemExit(f"AP step {design} did not succeed. Check logs/{design}_result.txt")
    if "DONE:" not in result_text and "NOTHING TO DO:" not in result_text:
        raise SystemExit(f"AP step {design} ended without DONE/NOTHING TO DO. Check logs/{design}_result.txt")


def run_cp_step(cam, name: str, so_path: Path, markers: list, strict_ok: bool = True):
    print(f"\n=== Injecting CP Helper: {name} ({so_path.stat().st_size} B) ===")
    cmd(cam, SET_FILE_PATH, b"\x00" + LIB_PATH)
    cmd(cam, FILE_DELETE2, b"\x00\xff")
    cmd(cam, SET_FILE_PATH, b"\x00" + LIB_PATH)
    st, _ = cmd(cam, SET_FILE2, b"\x00\xff\x00" + so_path.read_bytes())
    print(f"  write/load status: {st}")
    time.sleep(0.5)
    found = {}
    for mk in markers:
        cmd(cam, SET_FILE_PATH, b"\x00" + mk)
        mst, md = cmd(cam, GET_FILE2, b"\x00\xff\x00")
        if mst == 0 or md:
            key = mk.split(b"/")[-1].decode()
            found[key] = md
            print(f"  marker {mk.decode()}: present={mst == 0} content={md!r}")
    cmd(cam, SET_FILE_PATH, b"\x00" + LIB_PATH)
    cmd(cam, FILE_DELETE2, b"\x00\xff")
    if strict_ok:
        bad = [k for k in found if k.endswith(("_bad", "_mismatch"))]
        if bad:
            raise SystemExit(f"CP helper {name} failed with markers: { {k: found[k] for k in bad} }")
        if not any(k.endswith("_ok") and found[k] == b"OK" for k in found):
            raise SystemExit(f"CP helper {name} did not report OK (markers={found})")


def inject_ap_helper(design: str):
    allowed = {LIB_PATH, AP_RESULT_PATH, BUSY_PATH}
    session, auth, cam = open_service_session(f"ap_{design}", allowed)
    try:
        run_ap_step(cam, design)
    finally:
        auth.stop()
        print("Stop request sent.")
        session.finish("completed")


def inject_cp_helpers(helpers: list, dump_out: Path = None, strict_ok: bool = True):
    all_markers = []
    for _, _, mks in helpers:
        all_markers.extend(mks)
    allowed_paths = {LIB_PATH, b"../../tmp_wbshd/probe_dump.bin", *all_markers}
    session, auth, cam = open_service_session("fx30_cp", allowed_paths)
    try:
        for name, so_path, markers in helpers:
            run_cp_step(cam, name, so_path, markers, strict_ok=strict_ok)
        if dump_out is not None:
            cmd(cam, SET_FILE_PATH, b"\x00../../tmp_wbshd/probe_dump.bin")
            dst, dbytes = cmd(cam, GET_FILE2, b"\x00\xff\x00")
            if dst == 0 and dbytes:
                LOGS.mkdir(parents=True, exist_ok=True)
                dump_out.write_bytes(dbytes)
                print(f"\nSaved live probe dump ({len(dbytes)} B) -> {dump_out}")
    finally:
        auth.stop()
        print("Stop request sent (IMG INIT triggered).")
        session.finish("completed")


def inject_one_session(ap_queue: list, cp_queue: list):
    all_markers = []
    for _, _, mks in cp_queue:
        all_markers.extend(mks)
    allowed_paths = {LIB_PATH, AP_RESULT_PATH, BUSY_PATH, *all_markers}
    session, auth, cam = open_service_session("fx30_oneshot", allowed_paths)
    try:
        for design in ap_queue:
            run_ap_step(cam, design)
        for name, so_path, markers in cp_queue:
            run_cp_step(cam, name, so_path, markers, strict_ok=True)
    finally:
        auth.stop()
        print("Stop request sent (single-session IMG INIT triggered).")
        session.finish("completed")


def clean_partition():
    allowed = {LIB_PATH, AP_RESULT_PATH}
    session, auth, cam = open_service_session("clean", allowed)
    try:
        for p in (LIB_PATH, AP_RESULT_PATH):
            cmd(cam, SET_FILE_PATH, b"\x00" + p)
            st, _ = cmd(cam, FILE_DELETE2, b"\x00\xff")
            print(f"Delete {p.decode()}: status={st}")
    finally:
        auth.stop()
        session.finish("completed")


def decode_probe(dump_path: Path):
    d = dump_path.read_bytes()
    rec = d[0:352]
    p2s = d[512:640]
    outsz = d[640:672]
    s2 = d[672:692]
    s4 = d[692:704]
    s1w = d[704:720]
    m2sc = d[720:736]
    lcd = d[736:744]

    print("\n=== LIVE PROBE DECODE ===")
    print(
        f"  ImagerDrvParam M6: vratio={rec[6]}/{rec[7]} S5={struct.unpack_from('<H',rec,0x62)[0]} "
        f"H={struct.unpack_from('<H',rec,0x66)[0]} S6={struct.unpack_from('<H',rec,0x6a)[0]} "
        f"S10={struct.unpack_from('<H',rec,0x8c)[0]} cropV=({struct.unpack_from('<H',rec,0xf6)[0]},{struct.unpack_from('<H',rec,0x102)[0]}) "
        f"n7={struct.unpack_from('<H',rec,0x10e)[0]} S3={struct.unpack_from('<H',rec,0x142)[0]} S8={struct.unpack_from('<H',rec,0x15a)[0]}"
    )
    p2s_vals = {struct.unpack_from("<H", p2s, i)[0]: struct.unpack_from("<H", p2s, i + 2)[0] for i in range(2, 120, 4)}
    print(
        f"  Active P2S Sensor: Reg6(VBL_lo)=0x{p2s_vals.get(6,0):02x} Reg7(VBL_hi)=0x{p2s_vals.get(7,0):02x} "
        f"Reg8(Act_lo)=0x{p2s_vals.get(8,0):02x} Reg9(Act_hi)=0x{p2s_vals.get(9,0):02x} "
        f"RegE(n7)=0x{p2s_vals.get(0xe,0):02x} Reg10(n8)=0x{p2s_vals.get(0x10,0):02x} Reg19(n10)=0x{p2s_vals.get(0x19,0):02x}"
    )
    print(
        f"  S2={struct.unpack_from('<H',s2,6)[0]} n7={struct.unpack_from('<H',s2,18)[0]} | "
        f"S4={struct.unpack_from('<H',s4,10)[0]} | "
        f"S5/S1/S6={struct.unpack_from('<H',s1w,4)[0]}/{struct.unpack_from('<H',s1w,8)[0]}/{struct.unpack_from('<H',s1w,12)[0]}"
    )
    print(
        f"  Mode2 +0x784/+0x78c={struct.unpack_from('<H',m2sc,4)[0]}/{struct.unpack_from('<H',m2sc,12)[0]} | "
        f"outsz={struct.unpack_from('<HH',outsz,12)} | LCD fit={struct.unpack_from('<I',lcd,0)[0]}/{struct.unpack_from('<I',lcd,4)[0]}"
    )


def main():
    ap = argparse.ArgumentParser(description="Sony FX30 (FW 6.01) — 4K Open Gate 3:2 Pro (3840x2560)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--verify-offline", action="store_true", help="Verifica SHA-256 e integridade ELF dos 6 binarios offline")
    g.add_argument("--opengate-pro", action="store_true", help="Aplica 4K Open Gate 3:2 Pro (XAVC HS/S/S-I em 24p/25p/30p + LCD/HDMI 3:2 + AF/Tracking + DMMWB) em 1 sessao USB")
    g.add_argument("--probe", action="store_true", help="Le estado ativo do CP em modo Movie via fx30_read_probe_v2 (somente leitura)")
    g.add_argument("--clean", action="store_true", help="Remove /tmp/jiritsu/libJit.so e /tmp_wbshd/readcheck_result.txt residuais da camera")
    ap.add_argument("--two-step", action="store_true", help="Forca sessoes separadas com reconexao USB-C")
    ap.add_argument("--allow-flash-staging", action="store_true", help="Autoriza gravacao temporaria de libJit.so em /tmp/jiritsu (/dev/nflasha6)")
    args = ap.parse_args()

    if args.verify_offline:
        sys.exit(verify_offline())
    if verify_offline() != 0:
        raise SystemExit("Offline integrity check failed!")
    if not args.allow_flash_staging:
        raise SystemExit(
            "Bloqueado: o loader grava libJit.so temporariamente em /tmp/jiritsu (/dev/nflasha6). "
            "Use --allow-flash-staging para autorizar explicitamente."
        )
    if importlib.util.find_spec("usb") is None:
        venv_py = BASE / ".venv" / "bin" / "python"
        hint = f"sudo {venv_py} -I -B {Path(__file__).resolve()} {' '.join(sys.argv[1:])}" if venv_py.is_file() else "use o Python do .venv com pyusb"
        raise SystemExit(f"Python atual ({sys.executable}) nao tem o modulo 'usb' (pyusb).\nExecute com:\n  {hint}")
    if os.geteuid() != 0:
        raise SystemExit("Execute com sudo (macOS precisa de root para assumir a conexao USB da FX30).")

    if args.clean:
        wait_for_drive(True, "STILLS (Photo)")
        clean_partition()
        print("\n>>> Limpeza USB concluida. Para zerar toda a RAM (AP WBI/LIRO + CP), remova a bateria por ~10s.")
        return

    if args.probe:
        wait_for_drive(True, "MOVIE MODE (Video)")
        out = LOGS / "probe_dump.bin"
        probe_path, _ = CP_BINS["fx30_read_probe_v2"]
        inject_cp_helpers([(
            "fx30_read_probe_v2",
            probe_path,
            [b"../../tmp_wbshd/pb_start", b"../../tmp_wbshd/pb_ok", b"../../tmp_wbshd/pb_bad", b"../../tmp_wbshd/pb_done"],
        )], dump_out=out)
        if out.is_file():
            decode_probe(out)
        return

    ap_queue = ["fx30og_v5", "fx30_24p_4k_v1", "fx30_30p_v2", "fx30_si_2560_v1"]
    cp_path, _ = CP_BINS["fx30_cp_30p_v7"]
    dmm_path, _ = CP_BINS["fx30_dmmwb_safe_v2"]
    cp_queue = [
        (
            "fx30_cp_30p_v7",
            cp_path,
            [b"../../tmp_wbshd/cp30v7_start", b"../../tmp_wbshd/cp30v7_ok", b"../../tmp_wbshd/cp30v7_mismatch", b"../../tmp_wbshd/cp30v7_bad", b"../../tmp_wbshd/cp30v7_done"],
        ),
        (
            "fx30_dmmwb_safe_v2",
            dmm_path,
            [b"../../tmp_wbshd/dm_start", b"../../tmp_wbshd/dm_ok", b"../../tmp_wbshd/dm_mismatch", b"../../tmp_wbshd/dm_bad", b"../../tmp_wbshd/dm_done"],
        ),
    ]

    if not args.two_step:
        wait_for_drive(True, "STILLS (Photo)")
        inject_one_session(ap_queue, cp_queue)
    else:
        for idx, design in enumerate(ap_queue):
            wait_for_drive(idx == 0, "STILLS (Photo)")
            inject_ap_helper(design)
        wait_for_drive(False, "STILLS (Photo)")
        inject_cp_helpers(cp_queue)

    print("\n>>> CONCLUIDO! Desconecte o USB-C, mude o seletor para MOVIE e pode gravar em 24p/25p/30p 3:2 Open Gate.")


if __name__ == "__main__":
    main()
