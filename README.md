# tdcq-skills

个人 Claude skill 合集，以 Claude 插件 marketplace 形式发布。

| 插件 | 说明 |
|---|---|
| literature-review-workflow | SCI 综述论文的分阶段写作流程：选题、检索策略、筛选建库、证据矩阵、批判性分析、搭框架、分章写作和引用核查 |
| kepu-video | SciReel 科普视频：写口播稿 → 审稿 → 配音、代码动画、字幕、三版封面、B站/抖音发布简介；工作流主文档和各期补充在 `references/` 里 |
| project-obsidian-notes | 项目 Obsidian 笔记：在项目文件夹里多步工作时，开工先读 `_笔记/00-总览.md`，过程中用双链笔记记录做了什么、为什么、结果和概念之间的联系 |

## 安装

Claude 应用：Plugins → Add → Add marketplace → Add from a repository → `TDCQ-Forks/tdcq-skills`，打开 Sync automatically，然后安装插件。

`kepu-video` 的 plugin.json 不写 `version`，每次提交都算一次更新，改了规则推上来两个账号就会同步，不用改版本号。

## Fork 同步模板

`templates/sync-upstream.yml` 是 TDCQ-Forks 下各个 skill fork（只为了能装进 Claude 而 fork 的仓库）共用的上游同步 Action。它每 3 天取一次上游最新版本，再重新套上 fork 自己的改动（`OVERLAY` / `RENAME` / `PRUNE`），不做合并，所以不会冲突。新建 fork 时复制过去，填好开头的变量即可。目前在用：`TDCQ-Forks/nature-skills`、`TDCQ-Forks/ppt-master`。
