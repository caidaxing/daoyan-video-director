#!/usr/bin/env python3
"""
打包可一键解压安装到 ~/.agents/skills/ 的 Release 压缩包：daoyan-video-director.zip
用法:
  python scripts/package_release.py
"""

import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_NAME = "daoyan-video-director"
OUT_ZIP = os.path.join(ROOT, f"{SKILL_NAME}.zip")

INCLUDE_FILES = [
    "SKILL.md",
    "README.md",
    "LICENSE",
    "agents/openai.yaml",
    "references/narrative-and-script.md",
    "references/visual-and-motion.md",
    "references/audio-and-qa.md",
    "scripts/generate_tts.py",
    "scripts/build_audio.py",
    "scripts/render_video.py",
    "assets/finance-lab.html",
    "examples/demo_script.json",
]


def main():
    with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in INCLUDE_FILES:
            full = os.path.join(ROOT, rel.replace("/", os.sep))
            if not os.path.exists(full):
                raise FileNotFoundError(f"Missing required release file: {rel}")
            arcname = f"{SKILL_NAME}/{rel}"
            zf.write(full, arcname)
            print(f"  + {arcname}")
    size_kb = os.path.getsize(OUT_ZIP) / 1024
    print(f"\nRelease package ready: {OUT_ZIP} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
