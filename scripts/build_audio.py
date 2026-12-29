#!/usr/bin/env python3
"""
DaoYan Video Director · 广播级金融人声响度标准化 + 克制音效与抽空呼吸混音器
用法:
  python scripts/build_audio.py --timeline ./build/timeline.json --out ./build/master_audio.wav
"""

import argparse
import json
import math
import os
import struct
import subprocess
import wave

SR = 48000


def read_wav_stereo(path: str):
    with wave.open(path, "rb") as w:
        assert w.getframerate() == SR and w.getnchannels() == 2 and w.getsampwidth() == 2
        frames = w.readframes(w.getnframes())
    n = len(frames) // 2
    samples = struct.unpack(f"<{n}h", frames)
    return [samples[i] / 32768.0 for i in range(0, n, 2)], [samples[i + 1] / 32768.0 for i in range(0, n, 2)]


def write_wav_stereo(path: str, left, right):
    n = len(left)
    out = bytearray(n * 4)
    for i in range(n):
        lv = max(-1.0, min(1.0, left[i]))
        rv = max(-1.0, min(1.0, right[i]))
        struct.pack_into("<hh", out, i * 4, int(lv * 32767), int(rv * 32767))
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(bytes(out))


def mix_add(buf_l, buf_r, start_sec: float, sig, gain: float = 1.0):
    i0 = int(round(start_sec * SR))
    n_total = len(buf_l)
    for k, v in enumerate(sig):
        idx = i0 + k
        if 0 <= idx < n_total:
            val = v * gain
            buf_l[idx] += val
            buf_r[idx] += val


def make_tick(freq=920.0, dur=0.036):
    n = int(SR * dur)
    return [
        (0.72 * math.sin(2 * math.pi * freq * (i / SR)) + 0.28 * math.sin(2 * math.pi * freq * 1.9 * (i / SR)))
        * math.exp(-(i / SR) * 105.0)
        * min(1.0, (i / SR) / 0.002)
        for i in range(n)
    ]


def make_snap(dur=0.065):
    n = int(SR * dur)
    out = []
    for i in range(n):
        t = i / SR
        env = math.exp(-t * 70.0) * min(1.0, t / 0.0015)
        out.append((0.55 * math.sin(2 * math.pi * 1320 * t) + 0.45 * math.sin(2 * math.pi * 310 * t)) * env)
    return out


def make_thump(f0=74.0, f1=36.0, dur=0.38):
    n = int(SR * dur)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SR
        freq = f0 + (f1 - f0) * (1 - math.exp(-(t / dur) * 4.5))
        phase += 2 * math.pi * freq / SR
        env = math.exp(-t * 8.8) * min(1.0, t / 0.006)
        out.append(math.sin(phase) * env)
    return out


def make_chime(f=440.0, dur=0.44):
    n = int(SR * dur)
    return [
        (0.68 * math.sin(2 * math.pi * f * (i / SR)) + 0.32 * math.sin(2 * math.pi * f * 1.5 * (i / SR)))
        * math.exp(-(i / SR) * 6.5)
        * min(1.0, (i / SR) / 0.005)
        for i in range(n)
    ]


def build(timeline_path: str, out_wav: str, bed_level: float = 0.022):
    base_dir = os.path.dirname(os.path.abspath(timeline_path))
    with open(timeline_path, encoding="utf-8") as f:
        tl = json.load(f)

    total_sec = float(tl["total_duration"])
    n_total = int(round(total_sec * SR))
    voice_l, voice_r = [0.0] * n_total, [0.0] * n_total
    sfx_l, sfx_r = [0.0] * n_total, [0.0] * n_total

    sfx_bank = {
        "tick": (make_tick(900.0, 0.036), 0.11),
        "tick_hi": (make_tick(1260.0, 0.032), 0.12),
        "snap": (make_snap(), 0.12),
        "thump": (make_thump(), 0.30),
        "chime": (make_chime(), 0.16),
    }

    drop_windows = []
    for seg in tl["segments"]:
        wav_path = os.path.join(base_dir, seg["wav"].replace("/", os.sep))
        sl, sr = read_wav_stereo(wav_path)
        i0 = int(round(seg["start"] * SR))
        for k in range(len(sl)):
            idx = i0 + k
            if 0 <= idx < n_total:
                voice_l[idx] += sl[k]
                voice_r[idx] += sr[k]

        # Data-driven SFX cues defined in script JSON: {"type": "thump", "offset": 0.2, "gain": 0.32}
        for cue in seg.get("sfx", []):
            ctype = cue.get("type", "tick")
            if ctype in sfx_bank:
                sig, default_gain = sfx_bank[ctype]
                at = seg["start"] + float(cue.get("offset", 0.0))
                mix_add(sfx_l, sfx_r, at, sig, float(cue.get("gain", default_gain)))

        if seg.get("drop_bed"):
            drop_windows.append((seg["start"] - 0.25, seg["end"] + seg.get("pause_after", 0.4)))

    # Minimal warm low-frequency ambient bed, cleanly ducked on drop_bed windows
    bed_l, bed_r = [0.0] * n_total, [0.0] * n_total
    f1, f2, f3 = 65.41, 98.00, 146.83
    for i in range(n_total):
        t = i / SR
        env = min(1.0, t / 1.8) * min(1.0, max(0.0, (total_sec - t) / 2.0))
        for w0, w1 in drop_windows:
            if w0 <= t <= w1:
                d = min(min(1.0, (t - w0) / 0.35), min(1.0, (w1 - t) / 0.35))
                env *= 1.0 - 0.94 * d
        lfo = 0.80 + 0.20 * math.sin(2 * math.pi * 0.10 * t)
        s = (
            0.52 * math.sin(2 * math.pi * f1 * t)
            + 0.30 * math.sin(2 * math.pi * f2 * t)
            + 0.18 * math.sin(2 * math.pi * f3 * t)
        ) * bed_level * env * lfo
        bed_l[i] = s
        bed_r[i] = s

    os.makedirs(os.path.dirname(os.path.abspath(out_wav)), exist_ok=True)
    voice_raw = out_wav + ".tmp_voice.wav"
    fx_raw = out_wav + ".tmp_fx.wav"
    write_wav_stereo(voice_raw, voice_l, voice_r)
    write_wav_stereo(fx_raw, [sfx_l[i] + bed_l[i] for i in range(n_total)], [sfx_r[i] + bed_r[i] for i in range(n_total)])

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            voice_raw,
            "-i",
            fx_raw,
            "-filter_complex",
            "[0:a]loudnorm=I=-16:TP=-1.5:LRA=8[v];[v][1:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[out]",
            "-map",
            "[out]",
            "-ar",
            str(SR),
            "-ac",
            "2",
            out_wav,
        ],
        check=True,
    )
    os.remove(voice_raw)
    os.remove(fx_raw)
    print(f"Master audio written: {out_wav} ({total_sec:.2f}s)")


def main():
    parser = argparse.ArgumentParser(description="Mix broadcast-normalized voice, SFX cues, and breathing ambient bed")
    parser.add_argument("--timeline", required=True, help="Path to timeline.json")
    parser.add_argument("--out", required=True, help="Output master WAV path")
    parser.add_argument("--bed-level", type=float, default=0.022, help="Ambient bed amplitude (default 0.022)")
    args = parser.parse_args()
    build(args.timeline, args.out, args.bed_level)


if __name__ == "__main__":
    main()
