# DaoYan Video Director · 金融场景视频导演 Skill

一套专为**基金、资管、券商、量化、FinTech 与金融 AI 深度内容**打造的 Agent Skill 与可执行视频渲染脚手架。

解决金融长文转视频最常见的三大痛点：**内容割裂像 PPT 拼贴、满屏圆角白框缺乏高级感、数据口径失真与 TTS 读音翻车**。

[下载最新版 Release](https://github.com/caidaxing/daoyan-video-director/releases/latest/download/daoyan-video-director.zip) · [阅读 SKILL.md](./SKILL.md) · [在线查看脚本示例](./examples/demo_script.json) · [历史版本](https://github.com/caidaxing/daoyan-video-director/releases)

---

## 为什么专门为金融场景做一套视频导演规范？

金融深度内容（机构横评、口径实测、策略归因、研报拆解）和泛娱乐短视频的底层逻辑完全不同：

- **尺幅必须诚实**：同一只基金测出 `−0.43` 与 `−35.75` 相差 80 多倍，一旦各自归一化拉满，视觉上就是在撒谎；
- **证据数字不能乱滚**：实测收益率、夏普、回撤与基金代码必须锐利直出（负号与小数点一眼可核对），只有体量累积与额度消耗才适合用加油机数字轮；
- **克制才有高级感**：去掉满屏封闭圆角方框和厚重黑底胶囊字幕，改用**暗场纵深光池 + 1px 精密刻度线 + 同一秒唯一焦点局域柔光**；
- **两道硬门禁防返工**：先过**五幕因果咬合脚本**（彻底消灭 PPT 切片割裂感）→ 再过**关键静帧审片**（零重叠、零安全区遮挡）→ 最后全片渲染。

### 离线交互实验室预览（[assets/finance-lab.html](./assets/finance-lab.html)）

![尺幅诚实与 180° 快门动态模糊对照](./assets/preview-scale.png)

![暗场去盒化与单焦点层级对照](./assets/preview-hierarchy.png)

---

## 快速安装（兼容 Antigravity / Codex / Claude Code / Cursor）

### 方式一：下载 Release 压缩包（推荐）
下载 [daoyan-video-director.zip](https://github.com/caidaxing/daoyan-video-director/releases/latest/download/daoyan-video-director.zip)，解压后保留整个 `daoyan-video-director` 目录，放入跨工具公共 Skills 目录：

- **macOS / Linux**：`~/.agents/skills/daoyan-video-director/`
- **Windows**：`C:\Users\<你的用户名>\.agents\skills\daoyan-video-director\`

### 方式二：Git 克隆安装
```bash
git clone https://github.com/caidaxing/daoyan-video-director.git ~/.agents/skills/daoyan-video-director
```

> 安装后新开一个对话即可自动生效。在 OpenAI Codex 中可直接输入 `$daoyan-video-director` 唤起。

---

## 怎么用

### 1. 让 AI 按规范把金融长文转成视频
把你的公众号文章、研报或实测数据发给 AI，直接说：

> 用 `$daoyan-video-director` 规范，先把我这篇文章拆出五幕因果主线并写出完整口播脚本和画面承接方案，等我确认脚本后再分段配音、抽帧审片并渲染成 9:16 竖屏成片。

### 2. 直接运行内置可执行渲染管线（可选）
本仓库不仅包含规范文档，还附带开箱即用的确定性渲染脚手架（依赖 Python 3.10+、`edge-tts`、`playwright`、`ffmpeg`）：

```bash
pip install edge-tts playwright
playwright install chromium

# 1. 分段合成金融播音配音并实测精确时间轴（timeline.json）
python scripts/generate_tts.py --script examples/demo_script.json --out-dir ./build

# 2. 广播级 -16 LUFS 响度标准化 + 克制音效与金句抽空呼吸混音
python scripts/build_audio.py --timeline ./build/timeline.json --out ./build/master_audio.wav

# 3. 门禁二：先抓取每幕关键静帧审片
python scripts/render_video.py --html your_stage.html --timeline ./build/timeline.json --qa-only

# 4. 审片通过后，4 进程并行渲染 1080×1920 30fps 成片
python scripts/render_video.py --html your_stage.html --timeline ./build/timeline.json --audio ./build/master_audio.wav --out ./build/output.mp4 --workers 4
```

---

## 仓库目录结构

| 路径 | 说明 |
| --- | --- |
| [SKILL.md](./SKILL.md) | 主规范入口：五条铁律、六步流水线（含两道硬门禁）、五幕因果与暗场视觉速查 |
| [agents/openai.yaml](./agents/openai.yaml) | Codex 展示元数据与默认唤起提示词 |
| [references/narrative-and-script.md](./references/narrative-and-script.md) | 5 类金融内容母题模板、幕间咬合句库、代码/负数/bp TTS 读音纠偏词表 |
| [references/visual-and-motion.md](./references/visual-and-motion.md) | 暗场精密研报（默认）与宣纸白底双套 Token、6 类金融动效组件、大表格拆解与平台安全区 |
| [references/audio-and-qa.md](./references/audio-and-qa.md) | 金融播音参数、4 类克制音效与抽空呼吸法、金融合规底线与 12 项逐帧验收清单 |
| [assets/finance-lab.html](./assets/finance-lab.html) | 零依赖离线交互实验室：一键对照「尺幅诚实与快门模糊」「去盒化单焦点」「证据直出 vs 数字轮」 |
| [scripts/](./scripts/) | 通用化 `generate_tts.py`、`build_audio.py`、`render_video.py` 与 `package_release.py` |
| [examples/demo_script.json](./examples/demo_script.json) | 脱敏金融横评五幕脚本与音效埋点示例 |

---

## License

本项目采用 **[非商用许可协议（Non-Commercial License v1.0）](./LICENSE)**：
- **允许**：个人学习、研究与自用（包括用本规范与脚本制作自己的视频）；
- **禁止**：未经作者书面授权，禁止将本 Skill、规范文档、交互页面或脚本（原样、修改或打包后）作为付费产品、付费课程附带品或商业服务对外销售与收费分发。商业授权请联系作者 `@caidaxing`。
