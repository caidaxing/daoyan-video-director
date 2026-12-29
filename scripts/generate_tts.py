#!/usr/bin/env python3
"""
DaoYan Video Director · 分段金融播音 TTS 合成与精确时间轴生成器
用法:
  python scripts/generate_tts.py --script examples/demo_script.json --out-dir ./build
"""

import argparse
import asyncio
import json
import os
import subprocess
import edge_tts


def get_duration(path: str) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        text=True,
    ).strip()
    return float(out)


async def synth_one(seg: dict, audio_dir: str, voice: str, rate: str, pitch: str) -> tuple[str, float]:
    mp3_path = os.path.join(audio_dir, f"{seg['id']}.mp3")
    wav_path = os.path.join(audio_dir, f"{seg['id']}.wav")
    comm = edge_tts.Communicate(
        text=seg["tts"],
        voice=seg.get("voice", voice),
        rate=seg.get("rate", rate),
        pitch=seg.get("pitch", pitch),
    )
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            mp3_path,
            "-af",
            "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.06:start_threshold=-45dB,areverse",
            "-ar",
            "48000",
            "-ac",
            "2",
            wav_path,
        ],
        check=True,
    )
    return wav_path, get_duration(wav_path)


async def run(script_path: str, out_dir: str):
    with open(script_path, encoding="utf-8") as f:
        cfg = json.load(f)

    os.makedirs(out_dir, exist_ok=True)
    audio_dir = os.path.join(out_dir, "audio_segments")
    os.makedirs(audio_dir, exist_ok=True)

    voice = cfg.get("voice", "zh-CN-YunyangNeural")
    rate = cfg.get("rate", "+6%")
    pitch = cfg.get("pitch", "-2Hz")
    fps = int(cfg.get("fps", 30))
    width = int(cfg.get("width", 1080))
    height = int(cfg.get("height", 1920))
    cursor = float(cfg.get("lead_in", 0.35))

    timeline = []
    for seg in cfg["segments"]:
        wav_path, dur = await synth_one(seg, audio_dir, voice, rate, pitch)
        start = round(cursor, 3)
        end = round(cursor + dur, 3)
        pause = float(seg.get("pause_after", 0.30))
        item = {
            "id": seg["id"],
            "scene": seg["scene"],
            "tts": seg["tts"],
            "subtitle": seg.get("subtitle", seg["tts"]),
            "wav": os.path.relpath(wav_path, out_dir).replace("\\", "/"),
            "start": start,
            "end": end,
            "duration": round(dur, 3),
            "pause_after": pause,
            "drop_bed": bool(seg.get("drop_bed", False)),
            "sfx": seg.get("sfx", []),
        }
        timeline.append(item)
        print(f"{seg['id']:10s} | scene {seg['scene']} | {start:6.2f}s -> {end:6.2f}s ({dur:5.2f}s + {pause:.2f}s)")
        cursor = end + pause

    total_duration = round(cursor, 3)
    scenes = {}
    for item in timeline:
        sc = item["scene"]
        if sc not in scenes:
            scenes[sc] = {"scene": sc, "start": item["start"], "end": item["end"] + item["pause_after"]}
        else:
            scenes[sc]["end"] = item["end"] + item["pause_after"]

    scene_list = [scenes[k] for k in sorted(scenes.keys())]
    if scene_list:
        scene_list[0]["start"] = 0.0
        for i in range(1, len(scene_list)):
            scene_list[i]["start"] = round(scene_list[i - 1]["end"], 3)
        scene_list[-1]["end"] = total_duration

    out = {
        "voice": voice,
        "rate": rate,
        "pitch": pitch,
        "fps": fps,
        "width": width,
        "height": height,
        "total_duration": total_duration,
        "total_frames": int(round(total_duration * fps)),
        "scenes": scene_list,
        "segments": timeline,
    }
    tl_path = os.path.join(out_dir, "timeline.json")
    with open(tl_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(f"\nTimeline written: {tl_path}")
    print(f"Total: {total_duration:.2f}s ({out['total_frames']} frames @ {fps}fps)")


def main():
    parser = argparse.ArgumentParser(description="Synthesize financial TTS voiceover and exact timeline.json")
    parser.add_argument("--script", required=True, help="Path to script JSON file")
    parser.add_argument("--out-dir", default="./build", help="Output directory for audio_segments and timeline.json")
    args = parser.parse_args()
    asyncio.run(run(args.script, args.out_dir))


if __name__ == "__main__":
    main()
