> **2026-12-13 迁移说明**：本文写于旧目录时期，原样保留作为历史。文中的 `E:\Cage_data\SciReel\`（WSL `/mnt/e/Cage_data/SciReel/`）现在对应 `E:\Claude_work\SciReel\`；`.venv` 在 `E:\Claude_work\SciReel\.venv`；新一期用 `tools\new_episode.py` 从 `templates\` 开，不再从上一期复制 src；device_* / 云端预览 / Antigravity 相关做法不适用于本机 Claude Code。和 `CLAUDE.md` 冲突时以 `CLAUDE.md` 为准。

# SciReel 工作流补充（工具分享 · Orcanvas 推广，2026-12-03）

和「科普视频工作流」及各期补充配合看。不排期号的工具分享视频：《ORCA 也有一站式图形界面了》，15 段，成片 3:40（220.3 s，6608 帧）。文件夹 `E:\Cage_data\SciReel\kepu-videos\Orcanvas推广\`。用户直接给定稿 script.md 和 19 张软件真实截图（`E:\Cage_data\CC_Study\Orcanvas_promo\`），口播、画面、事实以 script.md 为准；截图只能裁切、放大、加框，不改文字和数值。

## 工具分享类视频的固定做法（沿用 CP2K_BondDOS推广）
- 片头胶囊「工具分享」，封面品牌胶囊「SciReel」+「工具分享」，片尾卡「SciReel · 工具」+「链接见简介」；不排期号。
- 模板从 `CP2K_BondDOS推广\src\` 复制（截图打包 `build_assets.py` → `assets_data.js`，`render.py` 会等 `__assetsReady`）；build_srt.py 用第 13 期版本（TTS_RESTORE、SPLIT_HINTS、无 CJK-数字空格）。
- 截图版式：左侧截图卡（x 80，宽 1300，16:9，高 736），右侧要点栏（x 1420，宽 420，逐条出现并点亮当前项）。
- 本片新增 `scenes/primitives_orc.js`（`SciReelOrc`）：`phase()` 段内多画面淡入淡出；`cropAt()` 关键帧推近/平移裁切；`noteColumn()` 右侧要点栏；`cornerTag()` 截图角标；`windowFrame()` 代码画空白窗口；本机/WSL/超算图标；`revealMask()` 白色遮罩从左到右揭开（“依次画出”能量图，不改截图）；`clipTo()` 把框线裁在截图卡内。

## 新踩的坑
- **非 16:9 截图（对话框）按原比例放会太小**：用 16:9 的裁切框（如 [0,40,1000,562]）放大局部，卡片保持 1300 宽；推近时裁切框长宽比要始终一致，否则卡片会变形。
- **推近后框线会画到卡片外**：框线用 `clipTo(shot, ...)` 包起来。
- **框旁的说明标签别压住截图里的数据**（如 GOAT 表的 ΔE 列）：放不下就把说明挪到右侧要点栏。
- **截图里状态不一致要提醒用户**：本片 04_振动动画 选中的是 13 号模式（1041 cm⁻¹，红外强度 0），和“点最高峰（约 3683 cm⁻¹）”对不上，画面里没有去高亮那一行，交付时请用户考虑重截。
- **edge-tts 在替换词两侧插入半角逗号**（“是,奥卡。”）：build_srt.py 的 clean_sentence_text 先把 “,” 换成空格再做 TTS_RESTORE。
- **device_commit_files 传 PNG 后 md5 会变**（文本文件不变）：云端渲染的封面和关键帧只用于审稿，最终的封面和关键帧在用户电脑上重新渲染。

## 配音读音（本片，用户试听后改过一次）
`tts.py` 的 TTS_SUBS：
- DLPNO-CCSD(T) → “D L P N O，C C S D T”：不念“括号”，因为 CCSD-T 本来就是 CCSD(T) 的通行写法（Gaussian 手册也这么写）。
- RIJCOSX → “R I J，C O S X”：按 RI-J + COSX 分两组念。
- “输入一行”→“一航”：edge-tts 把“一行”念成 xíng，**多音字“行”（行=háng，例如“一行代码”“这一行”）要用同音字替换**，字幕再还原。
- TD-DFT、QM/QM2 拆字母；Orcanvas → 奥卡凡斯；ORCA → 奥卡；0.6.0 → 零点六点零；1 mol/L → 一摩尔每升；Hartree → 哈特里。
- 字幕由 build_srt.py 的 TTS_RESTORE 还原。
- 改读音后只重配受影响的段（`tts.py ... 3,11`）；时长变了就要重跑 build_srt.py 并整片重渲染，简介里的时间戳也要跟着核对。
