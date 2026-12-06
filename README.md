# tdcq-skills

个人 Claude skill 合集，以 Claude 插件 marketplace 形式发布。

| 插件 | 说明 |
|---|---|
| literature-review-workflow | SCI 综述论文的分阶段写作流程：选题、检索策略、筛选建库、证据矩阵、批判性分析、搭框架、分章写作和引用核查 |

## 安装

Claude 应用：Plugins → Add → Add marketplace → Add from a repository → `TDCQ-Forks/tdcq-skills`，打开 Sync automatically，然后安装插件。

## Fork 同步模板

`templates/sync-upstream.yml` 是 TDCQ-Forks 下各个 skill fork（只为了能装进 Claude 而 fork 的仓库）共用的上游同步 Action。它每 3 天取一次上游最新版本，再重新套上 fork 自己的改动（`OVERLAY` / `RENAME` / `PRUNE`），不做合并，所以不会冲突。新建 fork 时复制过去，填好开头的变量即可。目前在用：`TDCQ-Forks/nature-skills`、`TDCQ-Forks/ppt-master`。
