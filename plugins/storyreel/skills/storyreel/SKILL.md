---
name: "storyreel"
description: "用户想做沙雕短剧动画时使用：今日副本、人生副本、脑洞日常、社死故事这类抖音 / B站搞笑短视频。先写口播稿 script.md 供审核，审核通过后用纯代码（SVG 逐帧，不用 AI 生图）做成带配音、音效、字幕的视频，出双版封面和发布简介。用户给出副本主题或梗概、改稿、说「稿子定了」「直接出渲染」，或要改某期某一段时也用。科普类视频用 kepu-video，不用这个。"
---

# StoryReel：从一个梗到成片

纯代码驱动的 Q 版粗描边搞笑动画，和 SciReel 是同一套做法：先审稿，再按配音的实际时间排动画，看过关键帧才渲染全片。画面、音效、BGM 都由代码生成，配音用 edge-tts（免费，要联网）。

## 文件在哪

下文的 `<skill>` 指本文件所在的文件夹。

| 要做什么 | 读哪个 |
|---|---|
| 写稿、改稿 | `references/script_format.md`，样例 `examples/new-year/script.md` |
| 做画面 | `references/style_guide.md`、`references/engine.md`，样例 `examples/new-year/scenes.js` |
| 审关键帧和成片 | `references/review.md` |
| 写发布简介 | `references/publish.md`，样例 `examples/new-year/发布简介.md` |
| 脚本报错、画面异常 | `references/pitfalls.md` |

每期一个文件夹 `YYYYMMDD-主题名/`，放在用户指定的系列文件夹里；没指定就放在当前工作文件夹的 `StoryReel/` 下，并告诉用户。系列文件夹里有 `CLAUDE.md` 或笔记时先读，和本文件冲突时听它们的。

## 期号和水印

- **不标期号**：画面、封面、文件名、发布文字里都不写「第 X 期」「EP X」，文件夹用日期区分。`check_episode.py` 会查。
- **作者水印默认不加**。接口是 `src/episode.json` 的 `watermark.text`，留空就不显示；用户说要加并给出署名时才填，别自己编，也别拿 SciReel 的署名来用。

## 三个停下来等用户的地方

1. **稿子写完**：等用户说「稿子定了」「可以做了」。
2. **关键帧和封面出完**：等用户说「直接出渲染」。
3. **删用户的文件之前**。本期的 `.tmp/`、`__pycache__` 和中间 WAV 是脚本生成的，可以直接删。

用户一开始就说「直接渲染」「不用审」，前两处就不停，做完一起交。

## 阶段一：写稿

用户没说的用默认值，不逐项追问。没有主题时，先给 3 个选题（标题 + 3 句梗概 + 核心笑点）让用户挑。

- 时长：短的 45–90 秒（200–400 字，5–8 段）；完整副本 2–3 分钟（550–850 字，10–15 段）
- 画幅：横屏 16:9，抖音横屏和 B站通用。引擎目前只支持这一种
- 配音：`zh-CN-YunxiNeural`，语速 +16%，每秒约 4.5–5 字

写法：

- 一段 = 一个笑点或一个场景，25–65 字。每段至少一个**看得见的**笑点（滑跪冒火星、灵魂出窍、暴起青筋），不能只靠嘴说。
- 五拍结构：反差钩子（前 6 秒）→ 装帅铺垫 → 冲突爆发 → 冷场后反转 → 甩梗，立刻结束。结尾不总结、不升华、不加片尾卡。
- 短句、口语、动作动词。不写「值得注意的是」「不禁让人思考」这类书面腔。
- 【画面】只写矢量图能画好的：谁、什么表情、什么动作、什么道具、镜头怎么动。不写写实光影和复杂人群。
- 笑点落在处境和反差上，不拿真实的人、群体、疾病或灾难取乐；故事里的人物都是虚构的，不写用户本人和身边人的信息。

按 `references/script_format.md` 存成本期文件夹里的 `script.md`。回复里说清：一句话钩子、预计时长、核心笑点、要新画的角色和道具。然后停下等审稿。

## 阶段二：做视频

以下命令都在本期文件夹根目录运行。

**0. 环境**（新机器第一次）：Python 3.10+，装 `playwright`、`pillow`、`edge-tts`（装进虚拟环境，不装全局）；有 Chrome 或 Edge；有 ffmpeg，Windows 没装时自动用 WSL 里的。PowerShell 先设：

```powershell
$env:PYTHONIOENCODING = 'utf-8'; $env:TEMP = $env:TMP = "$PWD\.tmp"; mkdir .tmp -Force | Out-Null
```

**1. 建工程**

```text
python <skill>/scripts/new_episode.py --dest <本期文件夹> --title "本期标题"
```

按 `script.md` 填 `src/episode.json`（字段见 `references/engine.md`）。

**2. 配音和混音**

```text
python src/tts_mix.py
```

生成每段配音、混音、时间轴和 SRT。改了稿子再跑一次，只重配改过的段。只调音效加 `--mix-only`。

**3. 画动画**：在 `src/scenes.js` 里每段写一个 `segNN(t, dur, talking, seg)`，再写 `renderCover`。关键动作挂在口播短语上：`A.when(seg, '红包', 兜底秒数)`，别手填秒数。角色先用库里现成的，新角色写进 `src/episode_chars.js`。

**4. 预览、关键帧和自检**

```text
python src/render.py --preview
python src/render.py --keyframes
python <skill>/scripts/make_overview.py
python <skill>/scripts/check_episode.py
```

`--preview` 不渲视频，每 0.75 秒拼一帧到 `.tmp/preview/`，用来查关键帧照不到的地方：笑点有没有提前露出来、切镜头对不对、背景有没有盖满（自动列出「露边」「透底」的秒数和位置，拼图里没盖住的地方显示成品红）。「必须改」「露边」「透底」要清零，「请确认」逐条看。

**5. 审图**：按 `references/review.md` 看完预览图和每张关键帧，改完只重出那几段（`--preview --only seg01,seg04`，`--keyframes` 同理），直到没有问题。

**6. 给用户看** `output/keyframes_overview.jpg` 和两版封面，说明段数、总时长、审图时改了什么。停下等「直接出渲染」。

**7. 渲染和质检**

```text
python src/render.py --video
python <skill>/scripts/qc_video.py
```

全片渲染放后台跑。质检全部通过后，打开 `.tmp/qc/sheet_1.jpg`、`sheet_2.jpg`……（每秒一帧）看一遍。

**8. 发布简介**：按 `references/publish.md` 写 `output/发布简介.md`，再跑 `check_episode.py --stage final`。回复里也按同样的代码块贴出来。

**9. 交付**：删掉 `.tmp/`、`src/__pycache__`、`assets/audio/bgm_sfx.wav`、`assets/audio/full_mix.wav`。交付物都在 `output/`：成片 MP4、SRT、`cover_16x9.png`、`cover_3x4.png`、总览图、发布简介。告诉用户验证了什么、没验证什么。Claude 听不到声音，配音语气、音效和 BGM 的音量要请用户自己听一遍。

## 改已经交付的视频

- **只改画面**：改 `scenes.js` → 重出那段关键帧 → `python src/render.py --patch-segments 3` → `qc_video.py`。没重渲的段会多压缩一次，同一个成片补过两三次后就重渲全片。
- **只改音效或 BGM**：改 `episode.json` → `tts_mix.py --mix-only` → `--patch-segments` 补任意一段，声音会一起换成新的。
- **改口播**：改 `script.md` → `tts_mix.py` → 重出关键帧 → `--video` 重渲全片（时长变了不能局部补，脚本会拦住）→ 更新简介里的时长和时间戳。

## 攒素材

某期新画的角色或背景，用户说好用时，把函数从那期的 `episode_chars.js` 搬进 `<skill>/assets/engine/src/characters.js`，并在 `references/engine.md` 补一行说明，以后各期都能用。已经做完的期不受影响，它们用的是自己文件夹里的副本。
