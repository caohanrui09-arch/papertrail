# 阅读站部署（阶段99）

日期：2026-12-02。目标：把 167 篇论文的阅读站变成**可公开访问的在线服务**；Agent 实验台不部署（数据许可不允许）。

## 为什么只部署阅读站

| 组件 | 能否公开 | 原因 |
|---|---|---|
| 阅读站（167 篇 arXiv 元数据） | ✅ | 目录来自 arXiv，公开可分发；无模型、无用户数据 |
| Agent 实验台（万篇目录 + 画像） | ❌ | 万篇目录与训练画像来自 Scholar Inbox（CC BY-NC-ND 4.0），不可再分发 |
| 追问 / 本地模型 | ❌ | 需要 1.5B 权重与 GPU，免费托管跑不动 |

## 代码为什么几乎不用改

`deploy/stage66/trialsite/app.py` 本来就是按托管环境写的：

- 读取 `RENDER_EXTERNAL_URL` 作为站点 origin（Render 自动注入）；
- 监听 `0.0.0.0`，端口取 `PORT`（Render 默认 10000）；
- 访客数据写在 `PAPERTRAIL_DATA_DIR` 下，按浏览器凭据隔离。

## 新增文件

| 文件 | 作用 |
|---|---|
| `Dockerfile` | `python:3.12-slim` + 两份 lock + 仓库代码；健康检查打 `/api/health` |
| `.dockerignore` | 排除 `data/`、`reports/`、`.cache/`、`docs/`、`web/` 等，镜像只带运行所需 |
| `render.yaml` | Render Blueprint：Docker 运行时、免费层、新加坡区、健康检查 `/api/health` |

## 本地验证（已完成）

用部署模式（非 preview）跑通：

```
PAPERTRAIL_LOCAL_PREVIEW=0
PAPERTRAIL_ORIGIN=http://127.0.0.1:8799
PAPERTRAIL_DATA_DIR=.cache/deploy-test
PORT=8799
python -m scripts.run_research77_workbench

GET /api/health -> 200 {"status":"ready","release":"stage66","catalog":167,...}
GET /            -> 200
```

## 部署步骤（你自己点两下）

1. 打开 <https://render.com/deploy?repo=https://github.com/caohanrui09-arch/papertrail>；
2. 用 GitHub 登录并授权该仓库；
3. Render 会自动读 `render.yaml`，点 **Apply**；
4. 等 3–5 分钟（首次构建要装 numpy/scipy/scikit-learn，约 200MB）；
5. 拿到 `https://papertrail-reading.onrender.com` 之类的地址。

之后每次 push 到 `main` 会自动重新部署（`autoDeploy: true`）。

## 免费层的限制（要如实写在页面上）

- **15 分钟无访问会休眠**，冷启动约 30–60 秒；
- **无持久磁盘**：访客收藏/备份数据在重启或重新部署后清空（`/data` 是临时目录）；
- 只读目录：不能搜索万篇语料，也不能运行 Agent；
- 无模型：`llm_enabled: false`。

## 已知未验证

- Docker 镜像**没有在本机构建成功**（Docker Desktop 的 Linux 引擎未启动），所以 Render 首次构建是第一次真实构建；若失败，最可能是 lock 里某个包在 Linux 上不可用；
- 没有自定义域名（Render 子域名即可）。

## 回滚

删除 Render 服务即可；仓库里不需要保留任何秘密（没有 token、没有数据）。

## 修复记录（2026-12-09）

Render 首轮构建失败，用 GitHub Actions 在 Linux 上复现后逐个修掉：

| 现象 | 根因 | 修法 |
|---|---|---|
| `Catalog hash mismatch` | 仓库存 LF，`config.json` 的哈希按 CRLF 字节算 | `.gitattributes` 对 `catalog/**` 用 `-text`，按原始字节入库 |
| `Frozen SID diagnostic changed` | 同上，`sid-lab.json` 是 CRLF 字节 | `sid-lab.json` 加 `-text` |
| `Aggregate download changed` | 同上，`experiment-artifacts/*` 是 CRLF | 目录加 `-text` |
| `FileNotFoundError: resume-final.md` | 简历材料被 `.gitignore` 排除，但运行时会校验 | delivery 跳过缺失的个人材料，不再对外广告该下载 |
| uvicorn 只绑 `127.0.0.1` | 入口链 `run_research73_workbench.py` 强制 `PAPERTRAIL_LOCAL_PREVIEW=1` | 改为 `setdefault`，显式设为 0 时生效 |
| `Production requires 3.12.16+` | 基础镜像 `python:3.12-slim` 版本不够 | 改用 `python:3.12.16-slim` |
| 健康检查 400 | 生产模式只信任 `origin` 的 hostname | CI 冒烟请求带 `Host` 头；Render 的真实域名天然匹配 |

CI：`.github/workflows/docker.yml` 构建镜像 → 启动容器 → 带 Host 头请求 `/api/health`，**已通过（200）**。

容器内 `HEALTHCHECK` 已移除：它用 `127.0.0.1` 访问，会被生产模式的 Host 校验拒绝；Render 用自己的健康检查路径。
