#!/usr/bin/env python3
"""Mede o padrão de meia-tela num clipe gravado pela câmera.

Responde, por clipe, com números: onde está a costura vertical, quanto de
sinal existe na metade esquerda, e a grade de quadrados (quantos, tamanho em
pixels, passo, posição). Serve para comparar modos de gravação e para dizer,
sem ambiguidade, se o defeito continua ou sumiu.

  python3 -B scripts/grid_probe.py C0006.MP4 C0007.MP4
  python3 -B scripts/grid_probe.py --json C0006.MP4
  python3 -B scripts/grid_probe.py --at 1,8,11 C0006.MP4

Só lê o arquivo: nada aqui toca a câmera.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROW_STEP_SEAM = 8       # linhas amostradas no perfil de colunas
COARSE = 4              # granularidade da máscara de detecção (px)
GRID_THRESHOLD = 400    # 10-bit; quadrados medidos em ~838, fundo em ~96
MIN_BOX_PX = 24         # lado mínimo de um componente para ser quadrado
MIN_FILL = 0.30         # preenchimento mínimo dentro da caixa (anti-ruído)


class ProbeError(RuntimeError):
    pass


def out(msg: str = "") -> None:
    print(msg)


def ffprobe_size(path: Path) -> tuple[int, int, float]:
    exe = shutil.which("ffprobe")
    if not exe:
        raise ProbeError("ffprobe não encontrado no PATH")
    res = subprocess.run(
        [exe, "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height",
         "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True)
    if res.returncode != 0:
        raise ProbeError(f"ffprobe falhou em {path}: {res.stderr.strip()[:200]}")
    meta = json.loads(res.stdout or "{}")
    streams = meta.get("streams") or []
    if not streams:
        raise ProbeError(f"{path}: sem trilha de vídeo")
    try:
        duration = float((meta.get("format") or {}).get("duration") or 0.0)
    except ValueError:
        duration = 0.0
    return int(streams[0]["width"]), int(streams[0]["height"]), duration


def grab_y(path: Path, width: int, height: int, ts: float) -> bytes:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise ProbeError("ffmpeg não encontrado no PATH")
    cmd = [exe, "-v", "error"]
    if ts > 0:
        cmd += ["-ss", f"{ts:.3f}"]
    cmd += ["-i", str(path), "-frames:v", "1",
            "-pix_fmt", "yuv422p10le", "-f", "rawvideo", "-"]
    res = subprocess.run(cmd, capture_output=True)
    want = width * height * 2
    if len(res.stdout) < want:
        raise ProbeError(f"{path}: frame em t={ts:.2f}s não decodificou")
    return res.stdout[:want]


def px(Y: bytes, width: int, x: int, y: int) -> int:
    i = (y * width + x) * 2
    return Y[i] | (Y[i + 1] << 8)


def median(values: list[int]) -> float:
    s = sorted(values)
    return float(s[len(s) // 2]) if s else 0.0


def column_profile(Y: bytes, width: int, height: int) -> list[float]:
    """Média por coluna, em resolução nativa (1 amostra a cada ROW_STEP_SEAM)."""
    rows = range(0, height, ROW_STEP_SEAM)
    prof = []
    for x in range(width):
        acc = 0
        for y in rows:
            i = (y * width + x) * 2
            acc += Y[i] | (Y[i + 1] << 8)
        prof.append(acc / max(1, len(rows)))
    return prof


def find_seam(prof: list[float]) -> int | None:
    """Primeira coluna onde o nível sobe e permanece (borda da metade)."""
    n = len(prof)
    if n < 40:
        return None
    edge = max(8, n // 10)
    left = median([p for p in prof[:edge]])
    right = median([p for p in prof[-edge:]])
    if right - left < 100:
        return None
    mid = (left + right) / 2
    run = 0
    for x in range(n - 12):
        if prof[x] > mid:
            run += 1
            if run >= 10:
                start = x - run + 1
                # a costura é um degrau, não uma rampa: exige salto local
                step = prof[start] - prof[start - 1]
                if step < 0.35 * (right - left):
                    return None
                return start
        else:
            run = 0
    return None


# ---------------------------------------------------------------- quadrados

def coarse_mask(Y: bytes, width: int, height: int) -> tuple[int, int, bytearray]:
    gw, gh = width // COARSE, height // COARSE
    mask = bytearray(gw * gh)
    for cy in range(gh):
        y = cy * COARSE + COARSE // 2
        base = y * width
        for cx in range(gw):
            i = (base + cx * COARSE) * 2
            if (Y[i] | (Y[i + 1] << 8)) >= GRID_THRESHOLD:
                mask[cy * gw + cx] = 1
    return gw, gh, mask


def components(gw: int, gh: int, mask: bytearray) -> list[tuple[int, int, int, int, int]]:
    """Caixas (cx0, cx1, cy0, cy1, área) dos componentes conexos."""
    seen = bytearray(gw * gh)
    boxes = []
    for start in range(gw * gh):
        if not mask[start] or seen[start]:
            continue
        stack = [start]
        seen[start] = 1
        cx0 = cx1 = start % gw
        cy0 = cy1 = start // gw
        area = 0
        while stack:
            c = stack.pop()
            area += 1
            cx, cy = c % gw, c // gw
            if cx < cx0:
                cx0 = cx
            if cx > cx1:
                cx1 = cx
            if cy < cy0:
                cy0 = cy
            if cy > cy1:
                cy1 = cy
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < gw and 0 <= ny < gh:
                    n = ny * gw + nx
                    if mask[n] and not seen[n]:
                        seen[n] = 1
                        stack.append(n)
        boxes.append((cx0, cx1, cy0, cy1, area))
    return boxes


def _edge_run(Y: bytes, width: int, height: int, box: tuple[int, int, int, int],
              axis: str) -> tuple[int, int]:
    """Borda exata do quadrado, por maioria de linhas/colunas dentro da caixa."""
    x0, x1, y0, y1 = box
    if axis == "x":
        span = range(y0, y1 + 1)
        n = len(span)
        need = max(1, int(n * 0.7))

        def bright(pos: int, other: int) -> bool:
            return px(Y, width, pos, other) >= GRID_THRESHOLD

        lo = x0
        while lo < x1 and sum(1 for y in span if bright(lo, y)) < need:
            lo += 1
        hi = x1
        while hi > lo and sum(1 for y in span if bright(hi, y)) < need:
            hi -= 1
        return lo, hi

    span = range(x0, x1 + 1)
    n = len(span)
    need = max(1, int(n * 0.7))

    def bright(pos: int, other: int) -> bool:
        return px(Y, width, other, pos) >= GRID_THRESHOLD

    lo = y0
    while lo < y1 and sum(1 for x in span if bright(lo, x)) < need:
        lo += 1
    hi = y1
    while hi > lo and sum(1 for x in span if bright(hi, x)) < need:
        hi -= 1
    return lo, hi


def find_boxes(Y: bytes, width: int, height: int,
               seam: int | None = None) -> list[tuple[int, int, int, int]]:
    gw, gh, mask = coarse_mask(Y, width, height)
    boxes: list[tuple[int, int, int, int]] = []
    min_side = MIN_BOX_PX // COARSE
    # a metade com imagem passa do limiar inteira; nada dela é quadrado
    limit = (seam - COARSE) if seam else int(width * 0.6)
    for cx0, cx1, cy0, cy1, area in components(gw, gh, mask):
        w, h = cx1 - cx0 + 1, cy1 - cy0 + 1
        if w < min_side or h < min_side:
            continue
        if area < MIN_FILL * w * h:
            continue
        if not (0.5 <= w / h <= 2.0):
            continue
        if (cx1 + 1) * COARSE > limit:
            continue
        # caixa em pixels, com folga de 1 célula para achar as bordas reais
        px0 = max(0, (cx0 - 1) * COARSE)
        px1 = min(width - 1, (cx1 + 2) * COARSE)
        py0 = max(0, (cy0 - 1) * COARSE)
        py1 = min(height - 1, (cy1 + 2) * COARSE)
        ex0, ex1 = _edge_run(Y, width, height, (px0, px1, py0, py1), "x")
        ey0, ey1 = _edge_run(Y, width, height, (ex0, ex1, py0, py1), "y")
        if ex1 - ex0 + 1 < MIN_BOX_PX or ey1 - ey0 + 1 < MIN_BOX_PX:
            continue
        boxes.append((ex0, ex1, ey0, ey1))
    boxes.sort(key=lambda b: (b[2], b[0]))
    return boxes


# ---------------------------------------------------------------- estatística

def left_stats(Y: bytes, width: int, height: int, seam: int | None,
               boxes: list[tuple[int, int, int, int]]) -> tuple[float, float]:
    """Média e desvio da metade esquerda, fora dos quadrados."""
    limit = seam if seam else width // 2
    margin = 8

    def inside(x: int, y: int) -> bool:
        for x0, x1, y0, y1 in boxes:
            if (x0 - margin <= x <= x1 + margin
                    and y0 - margin <= y <= y1 + margin):
                return True
        return False

    s = s2 = 0.0
    n = 0
    for y in range(height // 8, height - height // 8, 12):
        for x in range(width // 32, max(width // 32 + 1, limit - width // 32), 3):
            if inside(x, y):
                continue
            v = px(Y, width, x, y)
            s += v
            s2 += v * v
            n += 1
    if not n:
        return 0.0, 0.0
    m = s / n
    var = s2 / n - m * m
    return m, (var ** 0.5 if var > 0 else 0.0)


def cluster_edges(edges: list[int], tol: int = 16) -> list[float]:
    """Agrupa bordas próximas (linhas de cima e de baixo não caem no mesmo px)."""
    out: list[list[int]] = []
    for e in sorted(edges):
        if out and e - out[-1][-1] <= tol:
            out[-1].append(e)
        else:
            out.append([e])
    return [sum(g) / len(g) for g in out]


def probe(path: Path, times: list[float] | None = None) -> dict:
    width, height, duration = ffprobe_size(path)
    if times:
        stamps = [t for t in times if 0.0 <= t <= max(duration, 0.0)]
    else:
        stamps = [duration * f for f in (0.2, 0.5, 0.8)] if duration > 0.3 else [0.0]
    if not stamps:
        stamps = [0.0]

    frames = []
    for ts in stamps:
        Y = grab_y(path, width, height, ts)
        seam = find_seam(column_profile(Y, width, height))
        boxes = [b for b in find_boxes(Y, width, height, seam)
                 if MIN_BOX_PX <= b[1] - b[0] + 1 <= width // 4
                 and MIN_BOX_PX <= b[3] - b[2] + 1 <= height // 4]
        mean, sd = left_stats(Y, width, height, seam, boxes)
        frames.append({
            "t": round(ts, 2),
            "seam": seam,
            "boxes": boxes,
            "left_mean": round(mean, 1),
            "left_sd": round(sd, 2),
        })

    ref = frames[len(frames) // 2]
    boxes = ref["boxes"]
    widths = sorted(b[1] - b[0] + 1 for b in boxes)
    heights = sorted(b[3] - b[2] + 1 for b in boxes)
    columns = cluster_edges([b[0] for b in boxes])
    pitches = [round(b - a) for a, b in zip(columns, columns[1:])]

    # a assinatura medida é: metade esquerda chapada (sd ~2) + quadrados
    if boxes and ref["left_sd"] < 3.0:
        verdict = "PADRAO"
    elif ref["left_sd"] >= 3.0:
        verdict = "LIMPO"
    else:
        verdict = "CHAPADO"   # sem imagem e sem grade: tampa, preto, ou padrão off

    return {
        "file": str(path),
        "width": width,
        "height": height,
        "duration": round(duration, 2),
        "frames": frames,
        "seam": ref["seam"],
        "left_mean": ref["left_mean"],
        "left_sd": ref["left_sd"],
        "n_boxes": len(boxes),
        "box_w": widths,
        "box_h": heights,
        "pitch": pitches[0] if len(pitches) == 1 else (pitches or None),
        "frac_pct": round(widths[0] / width * 100, 2) if widths else None,
        "box_xy": [(b[0], b[2]) for b in boxes],
        "verdict": verdict,
    }


def cmd_measure(args: argparse.Namespace) -> int:
    times = None
    if args.at:
        try:
            times = [float(t) for t in args.at.split(",") if t.strip()]
        except ValueError:
            print("--at espera lista de segundos, ex: 1,8,11", file=sys.stderr)
            return 2

    results = []
    for name in args.files:
        path = Path(name).expanduser()
        if not path.is_file():
            print(f"{path}: não encontrado", file=sys.stderr)
            return 2
        try:
            results.append(probe(path, times))
        except ProbeError as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            return 2

    if args.json:
        print(json.dumps(results, indent=2))
        return 0

    for r in results:
        out(f"=== {Path(r['file']).name}")
        out(f"  {r['width']}x{r['height']}  {r['duration']}s")
        out(f"  costura vertical : {r['seam'] if r['seam'] is not None else 'ausente'}")
        out(f"  metade esquerda  : média {r['left_mean']}  desvio {r['left_sd']}")
        out(f"  quadrados        : {r['n_boxes']}"
            + (f"  tam {r['box_w']} x {r['box_h']}" if r["n_boxes"] else ""))
        if isinstance(r["pitch"], list):
            out(f"  passos           : {r['pitch']} px")
        elif r["pitch"]:
            out(f"  passo horizontal : {r['pitch']} px"
                f"  ({r['pitch'] / r['width'] * 100:.2f}% da largura)")
        if r["frac_pct"]:
            out(f"  lado / largura   : {r['frac_pct']}%")
        if r["n_boxes"]:
            out(f"  posições (x,y)   : {r['box_xy']}")
        for f in r["frames"]:
            if f["seam"] != r["seam"] or [b[1] - b[0] + 1 for b in f["boxes"]] != r["box_w"]:
                sizes = [b[1] - b[0] + 1 for b in f["boxes"]]
                out(f"  variação t={f['t']:>5}s: costura {f['seam']}, "
                    f"{len(f['boxes'])} quadrados, larguras {sizes}")
        out(f"  veredito         : {r['verdict']}")
        out()

    if len(results) > 1:
        out(f"{'clipe':12s} {'costura':>8s} {'esq_sd':>7s} {'quadr':>6s} "
            f"{'lado':>5s} {'passo':>7s} {'lado%':>6s}  veredito")
        for r in results:
            name = Path(r["file"]).name[:12]
            side = r["box_w"][0] if r["box_w"] else 0
            pitch = r["pitch"]
            pitch_s = ("/".join(str(p) for p in pitch)
                       if isinstance(pitch, list) else str(pitch or "-"))
            out(f"{name:12s} {str(r['seam'] or '-'):>8s} {r['left_sd']:7.2f} "
                f"{r['n_boxes']:6d} {side:5d} {pitch_s:>7s} "
                f"{str(r['frac_pct'] or '-'):>6s}  {r['verdict']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="mede a costura e a grade de quadrados num clipe gravado")
    ap.add_argument("files", nargs="+", help="um ou mais clipes .MP4")
    ap.add_argument("--json", action="store_true", help="saída em JSON")
    ap.add_argument("--at", help="instantes a amostrar, em segundos (ex: 1,8,11)")
    args = ap.parse_args(argv)
    try:
        return cmd_measure(args)
    except ProbeError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
