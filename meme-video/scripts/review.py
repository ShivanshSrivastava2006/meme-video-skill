#!/usr/bin/env python3
"""Card-by-card review on this computer only. usage: review.py cards.json video.mp4 verdicts.json [port] [--all]
Least sure cards first ("sure": 0..1 in cards.json, set by the judge), 30 at most unless --all. Saves as you go."""
import json, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from stitch import ff

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Review</title>
<style>body{font:18px system-ui;background:#111;color:#eee;max-width:720px;margin:auto;padding:1em}video{width:100%}
section{margin-bottom:2em}button,input{font:inherit;padding:.5em 1em;margin:.3em}input{width:90%}button[aria-pressed=true]{background:#fc0}</style>
<h2 id=n></h2><div id=p></div><script>
const el=(t,x)=>Object.assign(document.createElement(t),x||{});let done={},cards=[];
async function save(id){const r=await fetch('/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,...done[id]})});
 if(!r.ok)alert('Not saved');count()}
function count(){document.querySelector('#n').textContent=Object.values(done).filter(d=>d.v).length+' of '+cards.length+' reviewed'}
fetch('/state').then(r=>r.json()).then(s=>{cards=s.cards;done=s.done;cards.forEach((c,i)=>{const box=el('section');done[c.id]=done[c.id]||{v:'',note:''};
 box.append(el('video',{src:'/c/'+i,controls:true,preload:'metadata'}));
 const bs=['keep','change','cut'].map(v=>el('button',{textContent:v,onclick(){done[c.id].v=v;bs.forEach(b=>b.ariaPressed=b.textContent==v);save(c.id)}}));
 bs.forEach(b=>b.ariaPressed=b.textContent==done[c.id].v);
 const note=el('input',{placeholder:'note (optional)',value:done[c.id].note});note.setAttribute('aria-label','note');
 note.onchange=()=>{done[c.id].note=note.value;save(c.id)};box.append(...bs,note);document.querySelector('#p').append(box)});count()});</script>"""

def load(path, default):
    if not os.path.exists(path):
        return default
    with open(path) as f:
        return json.load(f)

def serve(spec, video, verdicts, port=8766, cap=30):
    cards = [c for c in load(spec, {})["cards"] if "file" in c]
    cards = sorted(cards, key=lambda c: c.get("sure", 1))[:cap]
    placed = {m["id"]: m for m in load(os.path.splitext(video)[0] + ".placed.json", [])}
    folder = video + ".review"
    os.makedirs(folder, exist_ok=True)
    clips = []
    for c in cards:  # small whole files: the browser can play them without seeking support
        m = placed[c["id"]]
        out = os.path.join(folder, c["id"] + ".mp4")
        ff("-ss", str(m["start"]), "-t", str(m["end"] - m["start"]), "-i", video, "-vf", "scale=720:-2",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-c:a", "aac", "-movflags", "+faststart", out)
        clips.append(out)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body=b"", kind="text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

        def do_GET(self):
            if not self.local():
                return self.send(403)
            if self.path == "/":
                return self.send(200, PAGE.encode(), "text/html; charset=utf-8")
            if self.path == "/state":
                body = {"cards": [{"id": c["id"]} for c in cards], "done": load(verdicts, {})}
                return self.send(200, json.dumps(body).encode(), "application/json")
            n = self.path[3:]
            if self.path.startswith("/c/") and n.isdigit() and int(n) < len(clips):
                with open(clips[int(n)], "rb") as f:
                    return self.send(200, f.read(), "video/mp4")
            self.send(404)

        def do_POST(self):
            if not self.local() or self.path != "/save" or self.headers.get("Content-Type") != "application/json":
                return self.send(403)
            try:
                d = json.loads(self.rfile.read(min(int(self.headers["Content-Length"]), 10000)))
                assert d["id"] in [c["id"] for c in cards] and d["v"] in ("", "keep", "change", "cut")
                note = str(d.get("note", ""))
            except (ValueError, KeyError, TypeError, AssertionError):
                return self.send(400)
            all_ = load(verdicts, {})
            all_[d["id"]] = {"v": d["v"], "note": note}
            with open(verdicts + ".tmp", "w") as f:
                json.dump(all_, f, indent=1)
            os.replace(verdicts + ".tmp", verdicts)
            self.send(200)

    # one person tapping: requests are far enough apart that no lock is needed
    return ThreadingHTTPServer(("127.0.0.1", port), H)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--all"]
    server = serve(*args[:3], int(args[3]) if len(args) > 3 else 8766, None if "--all" in sys.argv else 30)
    print(f"open http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
