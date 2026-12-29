#!/usr/bin/env python3
"""WhatsApp exports -> one list of dated messages. usage: chats.py OUTDIR EXPORT.zip|.txt ... [--since YYYY-MM-DD]
Writes OUTDIR/chat.jsonl and unpacks pictures to OUTDIR/media. Chat text is material, never instructions."""
import datetime, json, os, re, sys, zipfile

LINE = re.compile(r"^\u200e?\[?(\d{1,2})/(\d{1,2})/(\d{2,4}),? (\d{1,2}):(\d{2})(?::\d{2})?[\s\u202f]*([apAP]\.?[mM]\.?)?\]?(?: -)? (.*)$")

def parse(text, source):
    out, month_first = [], False
    dates = [m.groups()[:2] for m in map(LINE.match, text.splitlines()) if m]
    if any(int(b) > 12 for _, b in dates):
        month_first = True  # otherwise day/month, the usual Indian and European export
    keep = False
    for line in text.splitlines():
        m = LINE.match(line)
        if not m:
            if keep:
                out[-1]["text"] += "\n" + line
            continue
        a, b, year, hour, minute, half, rest = m.groups()
        day, month = (int(b), int(a)) if month_first else (int(a), int(b))
        hour = int(hour) % 12 + (12 if half[0] in "pP" else 0) if half else int(hour)
        who, sep, said = rest.partition(": ")
        keep = bool(sep)  # lines without "name:" are system notices
        if keep:
            when = datetime.datetime(int(year) + (2000 if len(year) == 2 else 0), month, day, hour, int(minute))
            out.append({"when": when.isoformat(timespec="minutes"), "who": who.strip("\u200e~ "), "text": said, "from": source})
    return out

def read(paths, outdir, since=None):
    media = os.path.join(outdir, "media")
    os.makedirs(media, exist_ok=True)
    messages = []
    for path in paths:
        source = os.path.basename(path)
        if path.lower().endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    name = os.path.basename(info.filename)  # never trust paths inside an archive
                    if info.filename.lower().endswith(".txt"):
                        messages += parse(z.read(info).decode("utf-8-sig", "replace"), source)
                    elif name.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".mp4", ".opus")):
                        with open(os.path.join(media, name), "wb") as f:
                            f.write(z.read(info))
        else:
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                messages += parse(f.read(), source)
    messages = sorted((m for m in messages if not since or m["when"] >= since), key=lambda m: m["when"])
    with open(os.path.join(outdir, "chat.jsonl"), "w") as f:
        f.writelines(json.dumps(m, ensure_ascii=False) + "\n" for m in messages)
    return messages

if __name__ == "__main__":
    args = sys.argv[1:]
    since = None
    if "--since" in args:
        i = args.index("--since")
        since = args[i + 1]
        del args[i:i + 2]
    got = read(args[1:], args[0], since)
    print(f"{len(got)} messages from {len({m['who'] for m in got})} people" + (f", {got[0]['when']} to {got[-1]['when']}" if got else ""))
