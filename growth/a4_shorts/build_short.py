"""A4: build one Short from an A3 long video using picks.json.

Caption words come from the SCRIPT (Kokoro sentence timings), not from ASR: Whisper word text
is not caption text ("roots" for routes). Inside a sentence each word gets time in proportion
to its length, plus a little for a trailing comma/semicolon, where Kokoro pauses.

Runs make_short_a4.py (C8 layout, pace 0.98, loudnorm -14) at BelowNormal priority, only with
>= 5 GB free commit (owner rule after the WinError 1455 live crash).

usage: build_short.py <slug> [<slug> ...]
"""
import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
A3 = Path("E:/a3work")
BELOW_NORMAL = 0x00004000


def free_commit_gb() -> float:
    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = MS()
    m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPageFile / 2**30


def sentence_words(sent: dict) -> list[dict]:
    """One sentence {text, s, e} -> [{w, s, e}] by length share. PURE."""
    toks = sent["text"].split()
    weights = [len(t) + (3 if t[-1:] in ",;:" else 0) + 1 for t in toks]
    total = sum(weights)
    span = sent["e"] - sent["s"]
    out, t = [], sent["s"]
    for tok, wt in zip(toks, weights):
        d = span * wt / total
        out.append({"w": tok, "s": round(t, 3), "e": round(t + d, 3)})
        t += d
    return out


def main():
    picks = json.loads((HERE / "picks.json").read_text(encoding="utf-8"))
    for slug in sys.argv[1:]:
        p = picks[slug]
        tl = json.loads((HERE / f"{slug}.timeline.json").read_text(encoding="utf-8"))
        sents = [x for x in tl if x["ch"] == p["ch"] and p["first_k"] <= x["k"] <= p["last_k"]]
        words = [w for s in sents for w in sentence_words(s)]
        wj = HERE / f"{slug}.words.json"
        wj.write_text(json.dumps(words, indent=0), encoding="utf-8")
        while free_commit_gb() < 5.0:
            print(f"{slug}: waiting for 5 GB free commit (now {free_commit_gb():.1f})", flush=True)
            time.sleep(30)
        out = HERE / f"{slug}_short.mp4"
        r = subprocess.run([sys.executable, str(HERE / "make_short_a4.py"), slug,
                            str(A3 / slug / f"{slug}.mp4"), str(wj), str(sents[0]["s"]),
                            str(sents[-1]["e"]), p["hook"], str(out)],
                           capture_output=True, text=True, creationflags=BELOW_NORMAL)
        print(r.stdout.strip() or r.stderr[-1500:], flush=True)


if __name__ == "__main__":
    main()
