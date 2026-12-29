#!/usr/bin/env python3
"""
DaoYan Video Director · 确定性多进程 HTML/Canvas 视频渲染与门禁抽帧质检器
要求舞台 HTML 暴露 window.__BOOT_PROMISE__ 与 window.setFrame(frameIdx)

用法:
  # 门禁二：先抓取每幕关键静帧审片
  python scripts/render_video.py --html stage.html --timeline ./build/timeline.json --qa-only

  # 全片 4 进程并行渲染并混入主音轨
  python scripts/render_video.py --html stage.html --timeline ./build/timeline.json --audio ./build/master_audio.wav --out ./build/output.mp4 --workers 4
"""

import argparse
import concurrent.futures
import json
import os
import subprocess
import time
from playwright.sync_api import sync_playwright


def stage_url(html_path: str) -> str:
    abs_path = os.path.abspath(html_path).replace("\\", "/")
    return f"file:///{abs_path}?render=1"


def capture_qa_frames(html_path: str, tl: dict, qa_dir: str):
    os.makedirs(qa_dir, exist_ok=True)
    fps = int(tl["fps"])
    width, height = int(tl["width"]), int(tl["height"])
    url = stage_url(html_path)

    # Capture mid & end climax frame of every scene
    picks = []
    for sc in tl["scenes"]:
        s0, s1 = float(sc["start"]), float(sc["end"])
        picks.append((f"scene_{sc['scene']:02d}_mid", s0 + (s1 - s0) * 0.55))
        picks.append((f"scene_{sc['scene']:02d}_end", max(s0, s1 - 0.35)))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(url, wait_until="load")
        page.evaluate("() => window.__BOOT_PROMISE__")
        page.evaluate("() => document.fonts.ready")
        for name, sec in picks:
            fidx = min(int(tl["total_frames"]) - 1, max(0, int(round(sec * fps))))
            page.evaluate("(f) => window.setFrame(f)", fidx)
            out_png = os.path.join(qa_dir, f"{name}.png")
            page.screenshot(path=out_png, type="png")
            print(f"QA frame saved: {out_png} (t={sec:.2f}s, f={fidx})")
        browser.close()


def _render_chunk(args):
    idx, fs, fe, fps, width, height, url, seg_mp4, crf = args
    t0 = time.time()
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", str(crf), "-pix_fmt", "yuv420p",
        seg_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(url, wait_until="load")
        page.evaluate("() => window.__BOOT_PROMISE__")
        page.evaluate("() => document.fonts.ready")
        total = fe - fs
        for i, f in enumerate(range(fs, fe)):
            page.evaluate("(f) => window.setFrame(f)", f)
            proc.stdin.write(page.screenshot(type="png"))
            if (i + 1) % 250 == 0 or (i + 1) == total:
                rate = (i + 1) / max(0.01, time.time() - t0)
                print(f"[Worker {idx}] {i + 1}/{total} ({rate:.1f} fps)", flush=True)
        browser.close()
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on chunk {idx}")
    return seg_mp4


def render_full(html_path: str, tl: dict, audio_wav: str, out_mp4: str, workers: int = 4, crf: int = 17):
    total_frames = int(tl["total_frames"])
    fps = int(tl["fps"])
    width, height = int(tl["width"]), int(tl["height"])
    url = stage_url(html_path)

    out_dir = os.path.dirname(os.path.abspath(out_mp4))
    os.makedirs(out_dir, exist_ok=True)
    chunk = (total_frames + workers - 1) // workers
    jobs, seg_files = [], []
    for w in range(workers):
        fs, fe = w * chunk, min(total_frames, (w + 1) * chunk)
        if fs >= fe:
            continue
        sf = os.path.join(out_dir, f"_tmp_chunk_{w}.mp4")
        seg_files.append(sf)
        jobs.append((w, fs, fe, fps, width, height, url, sf, crf))

    t0 = time.time()
    print(f"Rendering {total_frames} frames ({width}x{height} @ {fps}fps) across {len(jobs)} workers...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=len(jobs)) as ex:
        list(ex.map(_render_chunk, jobs))

    concat_txt = os.path.join(out_dir, "_tmp_concat.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for sf in seg_files:
            f.write(f"file '{sf.replace(os.sep, '/')}'\n")

    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", concat_txt]
    if audio_wav and os.path.exists(audio_wav):
        cmd += ["-i", audio_wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    else:
        cmd += ["-c:v", "copy"]
    cmd += ["-movflags", "+faststart", out_mp4]
    subprocess.run(cmd, check=True)

    os.remove(concat_txt)
    for sf in seg_files:
        if os.path.exists(sf):
            os.remove(sf)

    mb = os.path.getsize(out_mp4) / (1024 * 1024)
    print(f"\nDONE! {out_mp4} ({mb:.2f} MB in {time.time() - t0:.1f}s)")


def main():
    parser = argparse.ArgumentParser(description="Deterministic HTML/Canvas video renderer with QA frame gate")
    parser.add_argument("--html", required=True, help="Stage HTML file")
    parser.add_argument("--timeline", required=True, help="Path to timeline.json")
    parser.add_argument("--audio", default="", help="Optional master WAV path")
    parser.add_argument("--out", default="./build/output.mp4", help="Output MP4 path")
    parser.add_argument("--qa-dir", default="./build/qa_frames", help="Directory for QA keyframes")
    parser.add_argument("--qa-only", action="store_true", help="Only capture QA frames (Gate 2)")
    parser.add_argument("--workers", type=int, default=4, help="Parallel Chromium workers")
    parser.add_argument("--crf", type=int, default=17, help="x264 CRF quality (lower = sharper)")
    args = parser.parse_args()

    with open(args.timeline, encoding="utf-8") as f:
        tl = json.load(f)

    capture_qa_frames(args.html, tl, args.qa_dir)
    if not args.qa_only:
        render_full(args.html, tl, args.audio, args.out, workers=args.workers, crf=args.crf)


if __name__ == "__main__":
    main()
