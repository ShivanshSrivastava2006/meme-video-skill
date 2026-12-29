#!/usr/bin/env python3
"""usage: test.py  -> builds tiny clips in a temp folder and exercises stitch, check and ab."""
import json, os, subprocess, sys, tempfile, threading, urllib.error, urllib.request, zipfile
import ab, chats, check, review, sounds, stitch

def code(url, data=None, kind="application/json"):
    try:
        req = urllib.request.Request(url, data=data, headers={"Content-Type": kind} if data else {})
        return urllib.request.urlopen(req, timeout=10).status
    except urllib.error.HTTPError as e:
        return e.code

with tempfile.TemporaryDirectory() as d:
    p = lambda n: os.path.join(d, n)
    tone = ["-f", "lavfi", "-i", "sine=frequency=440:duration=2"]
    stitch.ff("-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=2", *tone, "-shortest", p("tone.mp4"))
    stitch.ff("-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=2", p("silent.mp4"))
    stitch.ff("-f", "lavfi", "-i", "color=black:size=640x360:duration=1", p("black.mp4"))
    spec = {"size": [640, 360], "cards": [
        {"id": "one", "file": "tone.mp4", "end": 1.5, "caption": "it's 100%: a \\ test, with a caption long enough to wrap onto two lines"},
        {"id": "two", "file": "silent.mp4"}]}
    json.dump(spec, open(p("cards.json"), "w"))
    stitch.main(p("cards.json"), p("out.mp4"))
    assert check.main(p("cards.json"), p("out.mp4")) == 0, "good video must pass"
    stitch.ff("-f", "lavfi", "-i", "color=red:size=600x200", "-frames:v", "1", p("shot.png"))
    spec["cards"][0]["shot"] = spec["cards"][1]["shot"] = "shot.png"
    spec["bed"] = "tone.mp4"
    json.dump(spec, open(p("cards.json"), "w"))
    stitch.main(p("cards.json"), p("laid.mp4"))
    assert check.main(p("cards.json"), p("laid.mp4")) == 0, "screenshot layout and music bed must pass"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-i", p("laid.mp4"), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    assert any(raw[i] > 200 and raw[i + 1] < 60 and raw[i + 2] < 60 for i in range(0, 640 * 180 * 3, 300)), "screenshot must be on screen"
    del spec["bed"]
    spec["cards"].append({"id": "three", "file": "black.mp4"})
    json.dump(spec, open(p("cards.json"), "w"))
    assert check.main(p("cards.json"), p("out.mp4")) == 1, "a missing card must fail"
    stitch.main(p("cards.json"), p("out.mp4"))
    assert check.main(p("cards.json"), p("out.mp4")) == 1, "black picture must fail"

    spec = {"size": [640, 360], "cards": [{"id": "s1", "title": "Profs: it's 100%", "seconds": 1},
            {"id": "one", "file": "tone.mp4", "end": 1.5, "sting": {"file": "tone.mp4", "at": 0.5}},
            {"id": "two", "file": "silent.mp4", "sting": {"file": "tone.mp4", "at": 1}, "sure": 0.2}]}
    json.dump(spec, open(p("cards.json"), "w"))
    stitch.main(p("cards.json"), p("s.mp4"))
    assert check.main(p("cards.json"), p("s.mp4")) == 0, "sections and stings must pass"
    heard = subprocess.run(["ffmpeg", "-hide_banner", "-ss", "3.6", "-t", "0.8", "-i", p("s.mp4"), "-vn", "-af", "volumedetect", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    assert float(heard.split("mean_volume:")[1].split()[0]) > -40, "sting on a silent card must be heard"

    spec2 = {"size": [640, 360], "theme": "neon", "cards": [
        {"id": "intro", "title": "The makers", "lines": ["a film: 100%", "by us"], "photos": [{"file": "shot.png", "name": "A"}, {"file": "shot.png", "name": "B's"}], "music": "tone.mp4", "seconds": 3},
        {"id": "outro", "title": "Fin", "lines": ["see you"], "seconds": 2}]}
    json.dump(spec2, open(p("cards2.json"), "w"))
    stitch.main(p("cards2.json"), p("t.mp4"))
    assert check.main(p("cards2.json"), p("t.mp4")) == 0, "intro and outro must pass"

    with zipfile.ZipFile(p("chat.zip"), "w") as z:
        z.writestr("_chat.txt", "[12/06/26, 9:05:11 PM] Ana: results?\nstill waiting\n[13/06/26, 10:00:00 AM] Bo: lol\n")
        z.writestr("WhatsApp Chat with x.txt", "01/02/2026, 21:13 - Cy: old one\n03/07/2026, 08:00 - Messages are encrypted\n")
        z.writestr("../evil.jpg", "x")
    got = chats.read([p("chat.zip")], p("chatout"), since="2026-06-01")
    assert [(m["who"], m["text"]) for m in got] == [("Ana", "results?\nstill waiting"), ("Bo", "lol")], got
    assert not os.path.exists(p("evil.jpg"))

    odd = {"size": [640, 360], "cards": [{"id": "h", "title": "नमस्ते", "lines": ["a very long line that has to wrap over more than one row on this small card"], "seconds": 2}]}
    json.dump(odd, open(p("odd.json"), "w"))
    stitch.main(p("odd.json"), p("odd.mp4"))
    assert json.load(open(p("odd.json"))) == odd, "rendering must never overwrite the card list"
    for bad in ({"id": "e", "title": "ok 😭"}, {"id": "m", "file": "missing.mp4"}):
        json.dump({"cards": [bad]}, open(p("odd.json"), "w"))
        try:
            stitch.main(p("odd.json"), p("bad.mp4"))
        except (SystemExit, subprocess.CalledProcessError, OSError):
            pass
        else:
            raise AssertionError(f"must refuse {bad}")

    for name in sounds.make(p("sfx")):
        level = subprocess.run(["ffmpeg", "-hide_banner", "-i", p(f"sfx/{name}.wav"), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
        assert -30 < float(level.split("max_volume:")[1].split()[0]) <= 0, name + " must be audible"

    r = review.serve(p("cards.json"), p("s.mp4"), p("verdicts.json"), 0)
    threading.Thread(target=r.serve_forever, daemon=True).start()
    u = f"http://127.0.0.1:{r.server_port}"
    state = json.load(urllib.request.urlopen(u + "/state"))
    assert [c["id"] for c in state["cards"]] == ["two", "one"], "least sure first, no title cards"
    assert code(u + "/") == 200 and code(u + "/c/0") == 200 and code(u + "/c/9") == 404 and code(u + "/c/../cards.json") == 404
    assert code(u + "/save", b'{"id":"one","v":"keep"}', "text/plain") == 403
    assert code(u + "/save", b'{"id":"s1","v":"keep"}') == 400
    assert code(u + "/save", b'{"id":"one","v":"change","note":"longer"}') == 200
    assert json.load(open(p("verdicts.json")))["one"] == {"v": "change", "note": "longer"}
    r.shutdown()

    json.dump([{"id": "p1", "a": {"text": "x"}, "b": {"file": "tone.mp4"}, "guess": "b"}], open(p("pairs.json"), "w"))
    s = ab.serve(p("pairs.json"), p("answers.json"), 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    u = f"http://127.0.0.1:{s.server_port}"
    assert code(u + "/") == 200 and code(u + "/f/0/b") == 200
    assert code(u + "/f/0/a") == 404 and code(u + "/../cards.json") == 404
    assert b"guess" not in urllib.request.urlopen(u + "/state").read()
    assert code(u + "/pick", b'{"id":"p1","pick":"b"}', "text/plain") == 403
    assert code(u + "/pick", b'{"id":"zz","pick":"b"}') == 400
    assert code(u + "/pick", b'{"id":"p1","pick":"b"}') == 200
    assert ab.score(ab.load(p("pairs.json")), ab.load(p("answers.json"))) == (1, 1)
    s.shutdown()
print("ALL TESTS PASSED")
