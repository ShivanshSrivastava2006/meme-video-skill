#!/usr/bin/env python3
"""A/B taste page on this computer only. usage: ab.py pairs.json answers.json [port]   |   ab.py --score pairs.json answers.json
pairs.json: [{"id","axis","a":{"text"|"file"},"b":{...},"guess":"a"|"b"}]   guess = the model's prediction, never shown"""
import json, mimetypes, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Which one?</title>
<style>body{font:18px system-ui;background:#111;color:#eee;text-align:center;margin:1em}#p{display:flex;flex-wrap:wrap;gap:1em;justify-content:center}
.c{flex:1 1 300px;max-width:560px}img,video{max-width:100%}button{font:inherit;padding:.7em 1.4em;margin:.4em}</style>
<h2 id=n></h2><div id=p></div><div id=k></div><script>
let pairs,done,i;const $=s=>document.querySelector(s),el=(t,x)=>Object.assign(document.createElement(t),x||{});
const btn=(label,f)=>el('button',{textContent:label,onclick:f});
function card(side){const c=el('div',{className:'c'}),o=pairs[i][side];
 if(o.file){const v=/\\.(mp4|webm)$/i.test(o.file);c.append(el(v?'video':'img',{src:'/f/'+i+'/'+side,controls:v,alt:'option '+side}))}
 if(o.text)c.append(el('p',{textContent:o.text}));c.append(btn(side.toUpperCase(),()=>pick(side)));return c}
function show(){i=pairs.findIndex(x=>!(x.id in done));$('#p').replaceChildren();$('#k').replaceChildren();
 if(i<0){$('#n').textContent='Done. Thank you!';return}
 $('#n').textContent='Which one? '+(Object.keys(done).length+1)+' / '+pairs.length;$('#p').append(card('a'),card('b'));
 $('#k').append(btn('Neither',()=>why()))}
function why(){$('#k').replaceChildren(el('p',{textContent:'Why neither?'}),...['Too long',"Didn't get it",'Cringe'].map(r=>btn(r,()=>pick('neither',r))),btn('Skip',()=>pick('neither')))}
async function pick(p,reason){const id=pairs[i].id;const r=await fetch('/pick',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,pick:p,reason})});
 if(!r.ok){alert('Not saved');return}done[id]=p;show()}
fetch('/state').then(r=>r.json()).then(s=>{pairs=s.pairs;done=s.done;show()});</script>"""

def load(path, default=None):
    if default is not None and not os.path.exists(path):
        return default
    with open(path) as f:
        return json.load(f)

def score(pairs, answers):
    seen = [(p["guess"], answers[p["id"]]["pick"]) for p in pairs if "guess" in p and p["id"] in answers]
    return sum(g == a for g, a in seen), len(seen)

def serve(pairs_path, answers_path, port=8765):
    pairs = load(pairs_path)
    base = os.path.dirname(os.path.abspath(pairs_path))

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body=b"", kind="text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def local(self):  # a web page elsewhere must not reach this through DNS tricks
            return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

        def do_GET(self):
            if not self.local():
                return self.send(403)
            if self.path == "/":
                return self.send(200, PAGE.encode(), "text/html; charset=utf-8")
            if self.path == "/state":
                shown = [{k: p[k] for k in ("id", "a", "b")} for p in pairs]
                done = {k: v["pick"] for k, v in load(answers_path, {}).items()}
                return self.send(200, json.dumps({"pairs": shown, "done": done}).encode(), "application/json")
            try:  # only files named in pairs.json, addressed by position
                _, f, i, side = self.path.split("/")
                assert f == "f" and side in ("a", "b")
                path = os.path.join(base, pairs[int(i)][side]["file"])
                with open(path, "rb") as fh:
                    return self.send(200, fh.read(), mimetypes.guess_type(path)[0] or "application/octet-stream")
            except (ValueError, AssertionError, IndexError, KeyError, OSError):
                return self.send(404)

        def do_POST(self):
            if not self.local() or self.path != "/pick" or self.headers.get("Content-Type") != "application/json":
                return self.send(403)
            try:
                d = json.loads(self.rfile.read(min(int(self.headers["Content-Length"]), 10000)))
                assert d["pick"] in ("a", "b", "neither") and d["id"] in [p["id"] for p in pairs]
            except (ValueError, KeyError, TypeError, AssertionError):
                return self.send(400)
            answers = load(answers_path, {})
            answers[d["id"]] = {"pick": d["pick"], "reason": d.get("reason")}
            with open(answers_path + ".tmp", "w") as f:
                json.dump(answers, f, indent=1)
            os.replace(answers_path + ".tmp", answers_path)
            self.send(200)

    # one request at a time for writes is enough for one person tapping
    return ThreadingHTTPServer(("127.0.0.1", port), H)

if __name__ == "__main__":
    if sys.argv[1] == "--score":
        right, total = score(load(sys.argv[2]), load(sys.argv[3], {}))
        print(f"model guessed {right} of {total} picks")
    else:
        server = serve(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 8765)
        print(f"open http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
