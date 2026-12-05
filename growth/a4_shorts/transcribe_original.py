"""A4: transcribe the held Jupiter video's narration (original.txt) - CPU faster-whisper small.en.

The auto-runner did not keep its script, so the fix writer works from what was actually said.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

src, out = sys.argv[1], Path(sys.argv[2])
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                     capture_output=True, check=True).stdout
audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0
model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=4)
segs, _ = model.transcribe(audio, beam_size=5, vad_filter=True)
lines = [f"[{s.start:6.1f}] {s.text.strip()}" for s in segs]
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("done", len(lines))
