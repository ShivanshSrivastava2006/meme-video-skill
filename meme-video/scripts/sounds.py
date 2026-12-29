#!/usr/bin/env python3
"""A few original stings, made from scratch so anyone may use them. usage: sounds.py OUTDIR  -> boom, ding, whoosh, wrong (.wav)"""
import os, sys
from stitch import ff

STINGS = {
    "boom": "aevalsrc='0.9*sin(2*PI*(90*t-30*t*t))*exp(-3.5*t)':d=1.2",                       # falling bass hit
    "ding": "aevalsrc='0.4*(sin(2*PI*1568*t)+0.5*sin(2*PI*2349*t))*exp(-6*t)':d=0.8",        # notification
    "whoosh": "anoisesrc=color=pink:amplitude=0.8:d=0.6,bandpass=f=1200:w=1500,volume=40,afade=t=in:d=0.3,afade=t=out:st=0.3:d=0.3",
    "wrong": "aevalsrc='0.35*(gt(sin(2*PI*110*t),0)*2-1)*(1-between(t,0.25,0.33))':d=0.65",   # buzzer
}

def make(outdir):
    os.makedirs(outdir, exist_ok=True)
    for name, source in STINGS.items():
        ff("-f", "lavfi", "-i", source, "-ar", "44100", "-ac", "2", os.path.join(outdir, name + ".wav"))
    return sorted(STINGS)

if __name__ == "__main__":
    print("made", ", ".join(make(sys.argv[1])))
