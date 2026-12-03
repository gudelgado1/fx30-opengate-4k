# Grid probe: measuring the half-frame defect

## Question

A defective recording can show a flat left half with a few square patches. Can
that be measured from the file alone, with numbers that distinguish "the defect
is still there" from "the defect is gone"?

## What the tool reports

`scripts/grid_probe.py` reads a recorded clip (or a still) and reports:

- The vertical seam `x`.
- The left-half mean and standard deviation (10-bit).
- The test-pattern squares: count, width/height, horizontal pitch and position.
- A verdict: `PADRAO` (flat half + squares), `LIMPO` (normal image) or `CHAPADO`
  (no image and no squares).

It only reads the file; nothing in the tool touches the camera.

```zsh
python3 -B scripts/grid_probe.py C1412.MP4
python3 -B scripts/grid_probe.py --json C1412.MP4
python3 -B scripts/grid_probe.py --at 1,8,11 C1412.MP4
```

## Validation on a known-bad clip

The tool was validated against the clip that motivated it (commit `ea13bbd`):
seam at `1933`, left-half standard deviation `2.07`, four squares of
`164–167 px` at a `1329 px` pitch. Those are the numbers a healthy recording
must not produce.

## The 25p clips

The four 25p clips recorded for the PAL matrix (`C1412`–`C1415`, all
`3840×2560`) measure clean:

| Clip | Codec / bitrate | Duration | Seam | Left sd | Boxes | Verdict |
|---|---|---:|---:|---:|---:|---|
| `C1412` | XAVC S 4K 140M | 39.84 s | none | 160.75 | 0 | `LIMPO` |
| `C1413` | XAVC S 4K 100M 4:2:0 | 12.0 s | none | 144.40 | 0 | `LIMPO` |
| `C1414` | XAVC S 4K 60M 4:2:0 | 14.4 s | none | 136.91 | 0 | `LIMPO` |
| `C1415` | XAVC S-I 4K 250M | 16.8 s | none | 158.28 | 1 (485 px wide) | `LIMPO` |

`C1415` has one 485 px box, but the left-half standard deviation is in the
normal-image range; the verdict is `LIMPO`. It is not the four-square defect
signature.

The sidecar XML for these clips exposes only `tcFps="25"`; there is no
`captureFps` attribute in the XML. The 25p confirmation therefore comes from
`ffprobe` (`r_frame_rate=25/1`) and the XML timecode, not from a separate capture
rate field.

## Files

Host only: `scripts/grid_probe.py`; it uses `ffmpeg`/`ffprobe` to extract
frames. No camera payload is involved.

## What it does not establish

- The cause of the defect. The tool measures the pattern, not the pipeline stage
  that produced it.
- Whether a scaled 1080p recording shows the same defect at a smaller pixel
  size. The 1080p post-scaler comparison is still open.
- That every clip from a body is defective or clean; it measures the clips it is
  given.

The tool was committed in `ea13bbd`; the 25p run above was taken on the card on
2026-12-03. The card and its clips are not committed (`*.MP4` is gitignored).
