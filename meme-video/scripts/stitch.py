#!/usr/bin/env python3
"""cards.json -> one video. usage: stitch.py cards.json out.mp4
"theme": comic | neon | retro. Title card (section, intro, outro): {"id","title","lines"?,"photos"?:[{"file","name"}],"music"?,"seconds"?};
the cards after it get its outline colour. Card sound: "sting":{"file","at","volume"?}
cards.json: {"size":[1920,1080],"fps":30,"bed"?,"bed_volume"?,"cards":[{"id","file","start"?,"end"?,"caption"?,"shot"?,"fade_out"?}]}
"shot" is the real screenshot, shown between the caption and the clip. "bed" is one music track under everything, ducked. Paths relative to the json.
Also writes out.placed.json (where each card landed) for check.py. Finished parts are reused."""
import hashlib, json, math, os, subprocess, sys, textwrap

def ff(*a, timeout=900):
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-y", *a], capture_output=True, text=True, timeout=timeout)
    if r.returncode:  # say what ffmpeg said, not just the command
        raise SystemExit("ffmpeg failed:\n" + r.stderr[-2000:])
    return r

def lines_of(text, width):
    if any(ord(c) >= 0x1F000 or 0x2600 <= ord(c) <= 0x27BF for c in text):
        raise SystemExit(f"emoji cannot be drawn here, remove it (or put it in the screenshot image): {text!r}")
    return textwrap.wrap(text, max(8, int(width)))

def font_for(text):
    """A font that has the script of this text (Hindi, Tamil, ...); plain Latin uses the default."""
    other = next((c for c in text if ord(c) > 0x2FF and c.isalpha()), None)
    if not other:
        return ""
    r = subprocess.run(["fc-match", "-f", "%{file}", f"sans:charset={ord(other):x}"], capture_output=True, text=True, timeout=30)
    return f"fontfile='{r.stdout}':" if r.stdout else ""

def drawn(stem, line, style):
    """One drawtext per line: a newline inside a text file is drawn as an empty box."""
    assert "'" not in stem, "the output folder path must not contain an apostrophe"
    with open(stem + ".txt", "w") as f:
        f.write(line)
    return f",drawtext={font_for(line)}textfile='{stem}.txt':expansion=none:{style}"

def probe(path, entry):
    return subprocess.run(["ffprobe", "-v", "error", "-show_entries", entry, "-of", "csv=p=0", path], check=True,
                          capture_output=True, text=True, timeout=60).stdout.strip()

# a theme is the look of title cards and outlines; "colours" go round the sections
THEMES = {
    "comic": {"colours": [(255, 209, 0), (236, 72, 153), (56, 189, 248), (74, 222, 128), (251, 113, 33)], "rays": 24, "dots": True, "text": "white", "edge": "black"},
    "neon": {"colours": [(0, 240, 255), (255, 0, 190), (140, 90, 255), (0, 255, 140)], "rays": 48, "dots": False, "text": "white", "edge": "0x1a0040"},
    "retro": {"colours": [(224, 122, 60), (201, 160, 90), (120, 160, 130), (190, 90, 80)], "rays": 14, "dots": True, "text": "0xfff1d6", "edge": "0x3a1f10"},
}

def sunburst(path, side, colour, theme):
    """Rays and halftone dots, written as a square PPM so nothing extra is needed. Big enough to spin."""
    dark = tuple(c // 3 for c in colour)
    step, rays = max(8, side // 80), theme["rays"]
    rows = []
    for y in range(side):
        row = bytearray()
        for x in range(side):
            dx, dy = x - side / 2, y - side / 2
            c = colour if int((math.atan2(dy, dx) + math.pi) * rays / (2 * math.pi)) % 2 else dark
            if theme["dots"]:
                r = math.hypot(dx, dy) / side * step * 1.2  # dots grow towards the edges
                if (x % step - step / 2) ** 2 + (y % step - step / 2) ** 2 < r * r / 4:
                    c = (12, 12, 20)
            row.extend(c)
        rows.append(bytes(row))
    with open(path, "wb") as f:
        f.write(b"P6 %d %d 255\n" % (side, side) + b"".join(rows))

def title_part(card, base, work, w, h, fps, colour, theme):
    """Section header, intro or outro: spinning background, title, lines that pop in one by one, photos with names."""
    lines, photos = card.get("lines", []), card.get("photos", [])
    dur = card.get("seconds", 2.0 + 1.2 * len(lines) + (2.0 if photos else 0))
    files = [os.path.join(base, p["file"]) for p in photos] + ([os.path.join(base, card["music"])] if card.get("music") else [])
    key = hashlib.sha1(json.dumps(["title3", card, w, h, fps, colour, theme, [os.path.getmtime(p) for p in files]], sort_keys=True).encode()).hexdigest()[:12]
    out = os.path.join(work, f"{card['id']}-{key}.mkv")
    if os.path.exists(out):
        return out
    side = int(math.hypot(w, h)) + 2
    sunburst(out + ".ppm", side, colour, theme)
    size = h // 8

    def text(name, words, px, x, y, after, width=w):
        """Returns the drawtext filters and the height they take."""
        style = (f"fontsize={px}:fontcolor={theme['text']}:borderw={max(2, px // 10)}:bordercolor={theme['edge']}:"
                 f"shadowx={px // 10}:shadowy={px // 10}:x={x}:enable='gte(t,{after})'")
        rows = lines_of(words, width / (px * 0.6))
        step = int(px * 1.3)
        first = f"(h-{step * len(rows)})/2" if y is None else str(y)
        return "".join(drawn(f"{out}.{name}{j}", row, f"{style}:y={first}+{j * step}") for j, row in enumerate(rows)), step * len(rows)

    inputs = ["-i", out + ".ppm"]
    graph = f"[0:v]loop=-1:1,fps={fps},rotate=t*0.12:ow={w}:oh={h}:c=black[v0]"
    for i, p in enumerate(photos):
        inputs += ["-i", os.path.join(base, p["file"])]
        pw, ph = int(w * 0.8 / len(photos)) - 20, int(h * 0.34)
        cx = int(w * 0.1 + (i + 0.5) * w * 0.8 / len(photos))
        graph += (f";[{i + 1}:v]scale={pw}:{ph}:force_original_aspect_ratio=decrease,pad=iw+12:ih+12:6:6:color=white[p{i}];"
                  f"[v{i}][p{i}]overlay={cx}-w/2:{int(h * 0.67)}-h/2:enable='gte(t,{0.8 + 0.3 * i})'[v{i + 1}]")
    last = f"v{len(photos)}"
    got, used = text("t", card["title"], size, "(w-tw)/2", int(h * 0.08) if lines or photos else None, 0)
    draw = "null" + got
    y = max(int(h * (0.38 if not photos else 0.26)), int(h * 0.08) + used + size // 4)
    for i, line in enumerate(lines):
        got, used = text(f"l{i}", line, size // 2, "(w-tw)/2", y, 0.8 + 1.2 * i)
        draw += got
        y += used + size // 8
    for i, p in enumerate(photos):
        cx = int(w * 0.1 + (i + 0.5) * w * 0.8 / len(photos))
        draw += text(f"n{i}", p["name"], size // 3, f"{cx}-tw/2", int(h * 0.87), 0.8 + 0.3 * i, w // len(photos))[0]
    graph += f";[{last}]{draw},format=yuv420p[v]"
    if card.get("music"):
        inputs += ["-i", os.path.join(base, card["music"])]
        graph += f";[{len(photos) + 1}:a]aresample=44100,loudnorm=I=-16:TP=-2,aresample=44100,apad,atrim=0:{dur},afade=t=out:st={max(0, dur - 0.5)}:d=0.5[a]"
    else:
        inputs += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
        graph += f";[{len(photos) + 1}:a]anull[a]"
    tmp = out + ".tmp.mkv"
    ff(*inputs, "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", str(dur),
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-c:a", "pcm_s16le", "-ac", "2", tmp)
    os.replace(tmp, out)
    return out

def part(card, base, work, w, h, fps, outline=None):
    src = os.path.join(base, card["file"])
    start = card.get("start", 0)
    end = card.get("end") or float(probe(src, "format=duration"))
    shot = os.path.join(base, card["shot"]) if card.get("shot") else None
    sting = card.get("sting")
    stamps = [os.path.getmtime(p) for p in (src, shot, sting and os.path.join(base, sting["file"])) if p]
    key = hashlib.sha1(json.dumps(["v4", card, w, h, fps, stamps, outline], sort_keys=True).encode()).hexdigest()[:12]
    out = os.path.join(work, f"{card['id']}-{key}.mkv")
    if os.path.exists(out):
        return out
    dur = round(round((end - start) * fps) / fps, 4)
    size, cap, top = h // 22, "", 0
    if card.get("caption"):
        style = f"fontsize={size}:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=10:x=(w-tw)/2"
        rows = lines_of(card["caption"], w / (size * 0.6))
        cap = "".join(drawn(f"{out}.c{j}", row, f"{style}:y={30 + j * int(size * 1.5)}") for j, row in enumerate(rows))
        top = len(rows) * int(size * 1.5) + 45
    shot_h = int(h * 0.3) // 2 * 2 if shot else 0
    area = (h - (top if shot else 0) - shot_h) // 2 * 2
    # clip in the free area over a blurred copy of itself: no black bars
    vf = (f"[0:v]fps={fps},split[a][b];[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=20:2,eq=brightness=-0.15[bg];"
          f"[b]scale={w}:{area}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:{h - area}+({area}-h)/2")
    sound = bool(probe(src, "stream=codec_type").count("audio"))
    fade = card.get("fade_out", 0.15)
    af = (f"loudnorm=I=-16:TP=-2:LRA=11," if sound else "") + \
         f"aresample=44100,apad,atrim=0:{dur},afade=t=in:d=0.04,afade=t=out:st={max(0, dur - fade)}:d={fade}"
    silent = [] if sound else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    if shot:  # the screenshot and the reaction are seen together, in one frame
        n = 1 if sound else 2
        vf += f"[c];[{n}:v]scale={int(w * 0.9)}:{shot_h - 16}:force_original_aspect_ratio=decrease[s];[c][s]overlay=(W-w)/2:{top}+({shot_h}-h)/2"
        silent = [*silent, "-i", shot]
    if outline:  # one colour per section, inside a thin black line
        b = h // 60
        vf += f",scale={w - 2 * b}:{h - 2 * b},pad={w}:{h}:{b}:{b}:color=0x%02x%02x%02x,drawbox=x={b}:y={b}:w={w - 2 * b}:h={h - 2 * b}:color=black:t=4" % tuple(outline)
    vf += cap + ",setsar=1[v]"
    voice = "0:a:0" if sound else "1:a"
    if sting:  # a punchline sound at a chosen second of the card
        n = silent.count("-i") + 1
        silent = [*silent, "-i", os.path.join(base, sting["file"])]
        vf += (f";[{voice}]{af}[m];[{n}:a]aresample=44100,volume={sting.get('volume', 0.8)},adelay={int(sting.get('at', 0) * 1000)}:all=1[st];"
               f"[m][st]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.9:level=false[a]")
        voice, af = "[a]", None   # already filtered inside the graph
    tmp = out + ".tmp.mkv"
    ff("-ss", str(start), "-t", str(dur), "-i", src, *silent, "-map", "[v]", "-map", voice,
       "-filter_complex", vf, *(["-af", af] if af else []), "-t", str(dur), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
       "-c:a", "pcm_s16le", "-ac", "2", tmp)
    os.replace(tmp, out)
    return out

def main(spec, out):
    with open(spec) as f:
        job = json.load(f)
    ids = [c["id"] for c in job["cards"]]
    assert len(ids) == len(set(ids)), "card ids must be unique"
    assert all(i.replace("-", "").replace("_", "").isalnum() for i in ids), "ids: letters, digits, - and _ only"
    w, h = job.get("size", [1920, 1080])
    base = os.path.dirname(os.path.abspath(spec))
    work = os.path.abspath(out) + ".parts"
    os.makedirs(work, exist_ok=True)
    parts, at, manifest = [], 0.0, []
    fps, section, colour = job.get("fps", 30), 0, None
    theme = THEMES[job.get("theme", "comic")]
    for c in job["cards"]:
        if "title" in c:
            colour = c.get("colour") or theme["colours"][section % len(theme["colours"])]
            section += 1
            p = title_part(c, base, work, w, h, fps, colour, theme)
        else:
            p = part(c, base, work, w, h, fps, colour if job.get("outline", True) else None)
        d = float(probe(p, "format=duration"))
        parts.append(p)
        manifest.append({"id": c["id"], "start": round(at, 3), "end": round(at + d, 3)})
        at += d
    listing = os.path.join(work, "list.txt")
    with open(listing, "w") as f:
        f.writelines("file '%s'\n" % p.replace("'", "'\\''") for p in parts)
    tmp = out + ".tmp.mp4"
    limit = "alimiter=limit=0.84:level=false"
    if job.get("bed"):
        mix = ["-stream_loop", "-1", "-i", os.path.join(base, job["bed"]), "-filter_complex",
               f"[0:a]asplit[m][k];[1:a]aresample=44100,atrim=0:{at},afade=t=out:st={max(0, at - 2)}:d=2,volume={job.get('bed_volume', 0.3)}[b];"
               f"[b][k]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=400[d];[m][d]amix=inputs=2:normalize=0,{limit}[a]",
               "-map", "0:v", "-map", "[a]", "-t", str(at)]
    else:
        mix = ["-af", limit]
    ff("-f", "concat", "-safe", "0", "-i", listing, *mix, "-c:v", "copy",
       "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp, timeout=3600)
    os.replace(tmp, out)
    with open(os.path.splitext(out)[0] + ".placed.json", "w") as f:
        json.dump(manifest, f, indent=1)
    print(f"{out}: {len(parts)} cards, {at:.1f} s")

if __name__ == "__main__":
    main(*sys.argv[1:3])
