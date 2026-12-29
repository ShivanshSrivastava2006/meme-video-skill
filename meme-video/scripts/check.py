#!/usr/bin/env python3
"""Final gate. usage: check.py cards.json out.mp4   (exit 1 on any FAIL; LISTEN lines need ears or a listening model)"""
import json, os, re, subprocess, sys
from stitch import probe

def log(*a):
    return subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", *a, "-f", "null", "-"],
                          capture_output=True, text=True, timeout=3600).stderr

def main(spec, video):
    with open(spec) as f:
        cards = json.load(f)["cards"]
    with open(os.path.splitext(video)[0] + ".placed.json") as f:
        placed = {m["id"]: m for m in json.load(f)}
    bad = []
    wanted = [c["id"] for c in cards]
    if wanted != list(placed):
        bad.append(f"cards differ: missing {sorted(set(wanted) - set(placed))}, extra {sorted(set(placed) - set(wanted))}, or order changed")
    errors = log("-v", "error", "-i", video).strip()
    if errors:
        bad.append("decode errors: " + errors.splitlines()[0])
    r = log("-i", video, "-vn", "-af", "ebur128=peak=true")
    loud = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])
    peak = float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r)[-1])
    if not -18 <= loud <= -14:
        bad.append(f"loudness {loud} LUFS, want about -16")
    if peak > -0.5:
        bad.append(f"peak {peak} dBFS, want below -0.5")
    d = probe(video, "stream=duration").split()
    if abs(float(d[0]) - float(d[1])) > 0.15:
        bad.append(f"picture {d[0]} s but sound {d[1]} s")
    for start, end in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log("-i", video, "-an", "-vf", "blackdetect=d=0.03:pix_th=0.05")):
        ids = [i for i, m in placed.items() if m["start"] < float(end) and m["end"] > float(start)]
        bad.append(f"black picture {start}-{end} s in {ids}")
    base = os.path.dirname(os.path.abspath(spec))
    for c in cards:
        if "file" not in c:
            continue
        src = os.path.join(base, c["file"])
        if "audio" not in probe(src, "stream=codec_type"):
            continue
        end = c.get("end") or float(probe(src, "format=duration"))
        r = log("-ss", str(max(0, end - 0.12)), "-t", "0.12", "-i", src, "-vn", "-af", "volumedetect")
        m = re.search(r"mean_volume: (-?[\d.]+) dB", r)
        if m and float(m[1]) > -30:
            print(f"LISTEN {c['id']}: still loud ({m[1]} dB) where it is cut; the line may be clipped")
    for b in bad:
        print("FAIL", b)
    print(f"{'FAILED' if bad else 'PASSED'}: {len(placed)} cards, {loud} LUFS, peak {peak} dBFS")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
