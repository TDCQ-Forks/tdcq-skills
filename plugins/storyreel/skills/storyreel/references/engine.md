# 引擎说明

模板在 `<skill>/assets/engine/src/`，`new_episode.py` 会复制到本期 `src/`。★ 是每期要改的。

```text
YYYYMMDD-主题名/
├── script.md              ★ 定稿口播
├── assets/audio/          每段配音、逐词时间缓存、混音
├── src/
│   ├── episode.json       ★ 本期配置
│   ├── scenes.js          ★ 每段动画 + renderCover
│   ├── episode_chars.js   ★ 本期新角色、道具、背景（挂在 window.StoryEP）
│   ├── characters.js        公用角色库（不改）
│   ├── index.html、tts_mix.py、render.py、ffutil.py   引擎（不改）
│   └── timeline.json、timeline_data.js                自动生成
└── output/                关键帧、封面、SRT、成片、简介
```

## episode.json

| 字段 | 说明 |
|---|---|
| `slug` | 成片和 SRT 的文件名，默认是文件夹名去掉日期 |
| `tts_voice` `tts_rate` `tts_pitch` | 配音角色、语速、音调 |
| `tts_subs` | 读音替换，`[["重来", "虫来"]]`，只影响配音 |
| `num_replacements` `num_protect` | 字幕数字替换；保护词里的字不替换、也不从中间断行 |
| `subtitle_merge_short` | 默认 `false`，字幕一句一条；`true` 时 2–3 个字的短句并到前一条（后一句的笑点可能提前露出来） |
| `bgm` | `enabled`、`bpm`、`gain`；`file` 填本地音乐路径则改用它（循环播放，末尾淡出） |
| `cover` | 两版封面的胶囊、主标题、副标题 |
| `watermark` | 作者水印，默认不加。`text` 留空不显示，填了就出现在全片和封面；`position`（`top-left` `top-right` `bottom-left` `bottom-right`）、`opacity`、`size`；`on_cover: false` 时封面不带 |
| `segments.segNN` | `kind`（hook / story / ending）、`pad_after`（段尾停顿秒数）、`sfx`、`keyframe_offsets` |

改完 `episode.json` 要再跑 `python src/tts_mix.py --mix-only`，画面才会读到。

时间可以写段内秒数，也可以写口播短语：

```json
"seg03": {
  "kind": "story",
  "pad_after": 0.45,
  "keyframe_offsets": [2.5, {"at": "爸", "offset": 0.35}],
  "sfx": [
    {"type": "whoosh", "at": "直接一个", "gain": 0.55},
    {"type": "impact", "at": "直接一个", "offset": 1.25, "gain": 0.8},
    {"file": "assets/sfx/crow.mp3", "offset": 6.0, "gain": 0.6}
  ]
}
```

内置音效（代码合成，没有版权问题）：`firework`、`impact`、`whoosh`、`ding`、`sparkle`、`wechat_ding`、`boing`、`wind`。外部音效和音乐要用能商用的。

## scenes.js

```js
(function () {
  const A = window.StoryArt;
  window.StoryScenes = {
    seg01(t, dur, talking, seg) {
      const tPack = A.when(seg, '红包', 3.0);     // 念到「红包」的时刻，3.0 是找不到时的兜底
      const p = A.prog(t, tPack - 0.2, tPack + 0.3);
      return `${A.drawNightPlazaBG(t)} ...`;       // 返回 SVG 字符串
    },
    renderCover(ratio, cov) {                      // ratio：'16x9' 或 '3x4'
      return `... ${A.coverTitles(ratio, cov)}`;
    },
  };
})();
```

`t` 是段内秒数，`dur` 段长，`talking` 是否正在念。画面只能由 `t` 决定，不用 `Math.random()` 和当前时间。短语写错时，出关键帧会打印「口播里找不到短语」。

## 角色库 `window.StoryArt`

- 时间：`when(seg, 短语, 兜底)`、`prog(t, t0, t1)`（缓动 0→1）、`lin(t, t0, t1)`（匀速 0→1）、`shake(t, t0, dur, amp)`（返回 `{x, y}`）、`clamp`、`lerp(a, b, p)`、`easeOut`、`easeInOut`
- 镜头：`camera(content, {zoom, cx, cy, sh})`。推近、平移、震屏都用它，把 `(cx, cy)` 放到画面中间，自动限位、不露边；`content` 里的背景铺满 1920×1080 就行。`sh` 传 `A.shake()` 的返回值，例：`A.camera(bg + people, { zoom: 1.2, cx: 700, cy: 560, sh: A.shake(t, tHit, 0.4, 18) })`
- 背景和特效：`drawNightPlazaBG(t, {cold, clockText, hideClock})`、`drawFirework(cx, cy, t, t0, color, maxR)`、`drawSpeedlines(cx, cy, t, color, opacity)`
- 角色：
  - `drawJiahao({x, y, scale, flip, expr, pose, t, talking, horns, glintP})`，`pose`：`stand` `push_glasses` `kneel_slide` `hold_phone`；`horns: false` 去掉恶魔角
  - `drawUncle({x, y, scale, flip, expr, pose, t, talking})`，`pose`：`stand` `offer_redpack`
  - `drawAuntie({x, y, scale, expr, t})`
  - `drawRoommate('orange' | 'curly' | 'navy', {x, y, scale, flip, expr, pose, half, t, talking, shoeColor})`，室友、同事、路人都能用，脚底在 `y + 192 × scale`；`pose`：`stand` `clap` `cheer` `point` `hold_laugh` `hold_phone`；`half: true` 只画上半身
- 表情 `expr`：`neutral` `happy` `smug` `shock` `jaw_drop` `white_eyes` `angry` `cry` `panic`
- 道具和符号：`drawQRPhone(x, y, scale, rot, 底部文字)`（二维码是假图案，扫不出来）、`drawSparkle(x, y, s, color, t)`、`drawAngerVein(x, y, s, t)`、`drawSweatDrop(x, y, t, s)`
- 文字：`drawHookTitle(行数组, color, scale, yBase)`、`coverTitles(ratio, cov)`；底部字幕由引擎自动加

## 命令

```text
python src/tts_mix.py                       配音 + 混音（只重配改过的段）
python src/tts_mix.py --only 3              强制重配第 3 段（--force 全部）
python src/tts_mix.py --mix-only            只重混音效和 BGM，不联网
python src/render.py --keyframes            关键帧 + 封面（--only seg01,seg03 只出几段）
python src/render.py --preview              每 0.75 秒一帧拼图 + 查露边和透底（--only、--step 可选）
python src/render.py --cover-only           只出封面
python src/render.py --video                全片
python src/render.py --patch-segments 3,5   只重渲几段拼回成片
python <skill>/scripts/make_overview.py     拼总览图
python <skill>/scripts/check_episode.py     检查漏项（交付前加 --stage final）
python <skill>/scripts/qc_video.py          成片质检
```

浏览器装在别处时，设环境变量 `STORYREEL_BROWSER` 指向 exe。
