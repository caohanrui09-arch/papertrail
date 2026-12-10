# 把 Agent 实验台部署到 Modal（GPU + 令牌）

阅读站已经公开部署在 Render；Agent 实验台不能公开，因为万篇目录来自 Scholar Inbox（CC BY-NC-ND），且需要 1.5B 模型。Modal 提供按秒计费的 GPU，可以把实时实验台只给持有令牌的几个人用。

## 前置条件

- 一个 Modal 账号（有免费额度）；
- 本机 `pip install modal`（装到任意 Python 环境即可）；
- 实验台在本机能跑（`.cache`、`data`、`reports/stage15` 都在）。

## 步骤

### 1. 登录 Modal

```powershell
modal setup
```

浏览器授权，凭据写到 `~/.modal.toml`。

### 2. 创建卷并上传资产

```powershell
modal volume create papertrail-lab

# 在 source/ 目录下执行
modal volume put papertrail-lab data /data
modal volume put papertrail-lab reports /reports
modal volume put papertrail-lab .cache/stage17/replica /replica
```

说明：

- 模型权重**不在这里上传**：镜像构建时从 Hugging Face 下载 `Qwen/Qwen2.5-1.5B-Instruct` 到 `/app/.cache/models`；
- 卷里只有三样不能公开的东西：万篇目录/任务数据（`data`）、本地报告（`reports`）、重定位副本（`replica`）；
- `reports/stage13` 与 `reports/stage15` 是启动时读取的，必须上传；
- 万篇目录与模型只存私有卷/私有镜像层，不进入代码仓库、也不公开分发。

### 3. 创建令牌

```powershell
# 生成一个随机令牌
$token = -join ((48..57) + (97..122) | Get-Random -Count 32 | ForEach-Object { [char]$_ })
modal secret create papertrail-lab-token PAPERTRAIL_AGENT_TOKEN=$token
```

把 `$token` 记下来——访问时要用。

### 4. 部署

```powershell
modal deploy deploy/modal/agent_lab.py
```

首次构建镜像要装 CUDA 版 torch（约 2.5GB），几分钟；之后有缓存。

### 5. 访问

Modal 会给出一个 `https://<workspace>--papertrail-agent-lab-serve.modal.run` 地址。

第一次访问带上令牌：

```
https://<地址>/?token=<你的令牌>
```

服务端校验后写一个 HttpOnly cookie（`papertrail_lab`），之后同一浏览器直接打开即可。

## 成本与行为

- 按秒计费：T4 空闲 10 分钟后缩容（`scaledown_window=600`）；冷启动要加载 1.5B（约 40–90 秒）；
- 每次任务运行会拉起一个 worker 子进程（`research88.runner`），用于约束解码；
- 访客数据写在 `/assets/visitor`（卷），重启不丢。

## 安全边界

- 只有持有令牌的人能访问；令牌泄露等于实验台公开，需要换 secret 后重新部署；
- 不要把 `?token=` 链接发到公开渠道（会进浏览器历史与服务器日志）；
- 仍然不要公开万篇目录本体——服务可被查询不等于可以重分发。

## 已知未验证

- 这套配置**还没有真正部署过**（需要 Modal 账号）；
- 镜像里 torch 用 cu124 + T4，若 Modal 侧驱动不匹配，改 `gpu='A10G'` 或换 torch 版本；
- 启动脚本假设 `/assets` 下有三个目录，缺 `reports` 会在启动时报错——上传前先确认。
