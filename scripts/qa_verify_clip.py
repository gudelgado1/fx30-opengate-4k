#!/usr/bin/env python3
"""Automated QA verifier for Sony FX30 3:2 Open Gate MP4 recordings (23.98p / 25p / 29.97p).

Usage:
  .venv/bin/python -I -B scripts/qa_verify_clip.py /path/to/clip.MP4 [clip2.MP4 ...]
"""
import json
import statistics
import subprocess
import sys
from pathlib import Path


def run_json(cmd):
    out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL)
    return json.loads(out)


def check_clip(path: Path) -> bool:
    print(f"\n==================== QA: {path.name} ====================")
    if not path.is_file():
        print(f"  [FAIL] Arquivo nao encontrado: {path}")
        return False

    info = run_json([
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)
    ])
    v_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not v_streams:
        print("  [FAIL] Nenhum stream de video encontrado")
        return False

    v = v_streams[0]
    w = int(v.get("width", 0))
    h = int(v.get("height", 0))
    sar = v.get("sample_aspect_ratio", "?")
    dar = v.get("display_aspect_ratio", "?")
    codec = v.get("codec_name", "?")
    pix_fmt = v.get("pix_fmt", "?")
    r_fps = v.get("r_frame_rate", "0/1")
    avg_fps = v.get("avg_frame_rate", "0/1")
    dur_v = float(v.get("duration", info.get("format", {}).get("duration", 0)) or 0)
    bitrate_mbps = int(v.get("bit_rate", info.get("format", {}).get("bit_rate", 0)) or 0) / 1e6

    def parse_frac(s):
        if "/" in s:
            a, b = s.split("/", 1)
            return float(a) / float(b) if float(b) else 0.0
        return float(s or 0)

    fps_r = parse_frac(r_fps)
    fps_avg = parse_frac(avg_fps)

    ok = True
    geom_ok = (w == 3840 and h == 2560)
    sar_ok = sar in ("1:1", "N/A", "?")
    dar_ok = dar in ("3:2", "N/A", "?")
    fps_ok = abs(fps_r - fps_avg) < 0.05 and any(abs(fps_r - t) < 0.05 for t in (23.976, 25.0, 29.970))

    print(f"  Resolucao:  {w}x{h}  [{'OK' if geom_ok else 'FAIL'} — esperado 3840x2560]")
    print(f"  Aspecto:    SAR={sar}, DAR={dar}  [{'OK' if (sar_ok and dar_ok) else 'WARN'}]")
    print(f"  Codec/Cor:  {codec} / {pix_fmt} / {bitrate_mbps:.1f} Mbps")
    print(f"  Framerate:  r={r_fps} ({fps_r:.3f} fps), avg={avg_fps} ({fps_avg:.3f} fps)  [{'OK' if fps_ok else 'FAIL'}]")
    print(f"  Duracao V:  {dur_v:.3f} s")

    if not (geom_ok and fps_ok):
        ok = False

    if a_streams:
        a = a_streams[0]
        dur_a = float(a.get("duration", 0) or 0)
        diff_av = abs(dur_v - dur_a)
        av_ok = diff_av < 0.15
        print(f"  Audio:      {a.get('codec_name')} {a.get('sample_rate')}Hz {a.get('channels')}ch, dur={dur_a:.3f}s (diff V-A={diff_av*1000:.1f}ms)  [{'OK' if av_ok else 'WARN'}]")
    else:
        print("  Audio:      nenhum stream de audio")

    # Packet PTS cadence check (first 300 video packets)
    pkts = run_json([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "packet=pts_time", "-read_intervals", "%+12",
        "-of", "json", str(path)
    ]).get("packets", [])
    pts = sorted(float(p["pts_time"]) for p in pkts if "pts_time" in p)
    if len(pts) >= 5:
        deltas = [pts[i + 1] - pts[i] for i in range(len(pts) - 1)]
        expected_dt = 1.0 / fps_r if fps_r else 0.033367
        min_dt, max_dt = min(deltas), max(deltas)
        med_dt = statistics.median(deltas)
        jitter_ms = max(abs(max_dt - expected_dt), abs(min_dt - expected_dt)) * 1000.0
        cadence_ok = jitter_ms < 2.0
        print(f"  Cadencia:   {len(pts)} frames checados, dt_med={med_dt*1000:.3f}ms (esp {expected_dt*1000:.3f}ms), max_jitter={jitter_ms:.3f}ms  [{'OK' if cadence_ok else 'WARN'}]")
        if not cadence_ok:
            ok = False

    # Sample 3 frames (start/mid/end) for color cast & duplicate-frame check
    sample_ts = [min(0.2, dur_v * 0.1), dur_v * 0.5, max(0.0, dur_v - 0.3)] if dur_v > 0.6 else [0.0]
    frame_rgb_means = []
    for idx, ts in enumerate(sample_ts):
        raw = subprocess.check_output([
            "ffmpeg", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(path),
            "-frames:v", "1", "-vf", "scale=160:106", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
        ])
        if len(raw) == 160 * 106 * 3:
            rs = raw[0::3]
            gs = raw[1::3]
            bs = raw[2::3]
            rm, gm, bm = sum(rs) / len(rs), sum(gs) / len(gs), sum(bs) / len(bs)
            frame_rgb_means.append((ts, rm, gm, bm))
            # Severe purple/magenta hardware corruption usually has R,B >> G
            purple_ratio = ((rm + bm) / 2.0) / max(gm, 1.0)
            flag = "WARN_MAGENTA" if purple_ratio > 1.6 and gm < 120 else "OK"
            print(f"  Frame #{idx+1} (@{ts:5.2f}s): RGB=({rm:5.1f}, {gm:5.1f}, {bm:5.1f})  [{flag}]")

    # Consecutive frame diff check near middle to verify frames aren't duplicated 2x (15fps repeated as 30fps)
    if dur_v > 1.0:
        raw6 = subprocess.check_output([
            "ffmpeg", "-v", "error", "-ss", f"{dur_v * 0.4:.3f}", "-i", str(path),
            "-frames:v", "6", "-vf", "scale=160:106", "-f", "rawvideo", "-pix_fmt", "gray", "-"
        ])
        fsz = 160 * 106
        if len(raw6) >= 6 * fsz:
            diffs = []
            for k in range(5):
                f0 = raw6[k * fsz : (k + 1) * fsz]
                f1 = raw6[(k + 1) * fsz : (k + 2) * fsz]
                diffs.append(sum(abs(a - b) for a, b in zip(f0, f1)) / fsz)
            zero_pairs = sum(1 for d in diffs if d < 0.05)
            print(f"  Motion diff (5 pares): {[round(d, 2) for d in diffs]}  [{'OK (cadencia nativa)' if zero_pairs == 0 else f'INFO ({zero_pairs} pares identicos — camera parada ou dup?)'}]")

    print(f"  >>> RESULTADO: {'PASS' if ok else 'CHECK WARNINGS/FAILS'}")
    return ok


def main():
    if len(sys.argv) < 2:
        print("Uso: .venv/bin/python -I -B scripts/qa_verify_clip.py <clip1.MP4> [clip2.MP4 ...]")
        sys.exit(2)
    all_ok = True
    for arg in sys.argv[1:]:
        if not check_clip(Path(arg)):
            all_ok = False
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
