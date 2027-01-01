# tdcq-skills

个人 Claude skill 合集，以 Claude 插件 marketplace 形式发布。

| 插件 | 说明 |
|---|---|
| literature-review-workflow | SCI 综述论文的分阶段写作流程：选题、检索策略、筛选建库、证据矩阵、批判性分析、搭框架、分章写作和引用核查 |
| kepu-video | SciReel 科普视频：写口播稿 → 审稿 → 配音、代码动画、字幕、三版封面、B站/抖音发布简介；工作流主文档和各期补充在 `references/` 里 |
| storyreel | StoryReel 沙雕短剧动画（今日副本 / 人生副本）：写口播稿 → 审稿 → 配音、音效和 BGM、代码动画、字幕、双版封面、抖音/B站发布简介；自带渲染引擎、质检脚本和第 01 期样例。也能装进 Gemini（Antigravity），见下文 |
| project-obsidian-notes | 项目 Obsidian 笔记：session 开在大文件夹上，每个子文件夹是一个任务；根目录 `_笔记/00-索引.md` 列出所有子项目，各子项目有自己的 `_笔记/`，概念笔记全库共用 |
| battery-test-methods | 电池 / 电化学测试程序：读懂和编写新威 BTS 工步文件（.xml、.ndax）、蓝电 LAND 方案（读 .spi / .cex，写成 LANDProc 可导入的 JSON）、辰华 CHI 宏（.mcr）、东华方法（.xml）；附 Python 标准库脚本（读成步骤表、从 YAML 生成、逐字段比较）和常用程序样例（化成循环、倍率、GITT、多扫速 CV、原位 EIS）。也能装进 Codex 和 Gemini（Antigravity），见下文 |
| multi-account-collab | 多账号协同：两个 Claude 账号（taiyujin0816 / tyjin0816）在桌面 App 里各开独立 worktree 同时做同一个项目；分工写进 `CLAUDE.md`，实时状态放仓库外的 `<项目>-shared/TASKS.md` 和 `HANDOFF.md`，每轮结束由一个不开 worktree 的会话合并 |

## 安装

Claude 应用：Plugins → Add → Add marketplace → Add from a repository → `TDCQ-Forks/tdcq-skills`，打开 Sync automatically，然后安装插件。

`kepu-video` 和 `storyreel` 的 plugin.json 不写 `version`，每次提交都算一次更新，改了规则推上来两个账号就会同步，不用改版本号。

## 在 Codex / Gemini 里用 battery-test-methods

skill 文件夹（`plugins/battery-test-methods/skills/battery-test-methods/`）不用改就能装进 Codex 和 Gemini（Antigravity）。电脑上要有 Python 3.9 或更新版本。

- **Codex**：在 Codex 输入框里发：

  ```text
  用 $skill-installer 从 GitHub 安装这个 skill：
  https://github.com/TDCQ-Forks/tdcq-skills/tree/main/plugins/battery-test-methods/skills/battery-test-methods
  ```

  装好后重启 Codex。用的时候打 `$battery-test-methods`，后面接要求，例如“读这个文件，列出工步表：D:\data\样品1.ndax”。
- **Gemini（Antigravity）**：把这个文件夹复制到 `%USERPROFILE%\.gemini\config\skills\`，新开对话就能用。

## 在 Gemini（Antigravity）里用 storyreel

把 `plugins/storyreel/skills/storyreel/` 整个文件夹复制到 `%USERPROFILE%\.gemini\config\skills\`，新开对话就能用。电脑上要有 Python 3.10 或更新版本（装 `playwright`、`pillow`、`edge-tts`）、Chrome 或 Edge，以及 ffmpeg（Windows 上没有时用 WSL 里的）。

## Fork 同步模板

`templates/sync-upstream.yml` 是 TDCQ-Forks 下各个 skill fork（只为了能装进 Claude 而 fork 的仓库）共用的上游同步 Action。它每 3 天取一次上游最新版本，再重新套上 fork 自己的改动（`OVERLAY` / `RENAME` / `PRUNE`），不做合并，所以不会冲突。新建 fork 时复制过去，填好开头的变量即可。目前在用：`TDCQ-Forks/nature-skills`、`TDCQ-Forks/ppt-master`。
