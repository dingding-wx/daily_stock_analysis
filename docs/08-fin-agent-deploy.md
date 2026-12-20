# 08 · Fin-Agent 部署文档（方案 B 完整原稿）

> 对应 [07-方案对比.md](07-方案对比.md) 中的**方案 B｜Fin-Agent 成品框架**。
> 本篇是完整可执行的部署原稿，按顺序照做即可。

---

## 一、前置依赖

- Python >= 3.8
- 已装好 Ollama（并能 `curl http://127.0.0.1:11434/api/tags` 通）
- git、pip

---

## 二、安装

### 方式一：pip 一键安装（最简单）

```bash
pip install -U fin-agent
```

启动：

```bash
fin-agent
```

首次启动会引导配置大模型与数据源（AkShare 免费，Tushare 可选）。

> 若报 `command not found: fin-agent`，把 `~/.local/bin` 加入 PATH：
> ```bash
> echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
> source ~/.bashrc
> ```

### 方式二：源码部署（推荐，方便修改）

```bash
rm -rf fin-agent
git clone https://github.com/YUHAI0/fin-agent.git
cd fin-agent
git pull

python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

清除旧配置（默认配置路径 `~/.config/fin-agent/.env`）：

```bash
fin-agent --clear-token
```

启动：

```bash
fin-agent
```

---

## 三、对接本地 Ollama（配置页填写）

启动后进入配置页，按如下填写：

| 项 | 值 |
|---|---|
| LLM 提供商 | `ollama` |
| 地址 | `http://127.0.0.1:11434` |
| 模型名 | `qwen2.5:7b-instruct-q4_K_M`（或 `qwen2.5:14b-instruct`） |
| API Key | 留空 |
| 数据源 | 优先 `akshare`（免费，无需 token） |

---

## 四、.env 配置文件

在 fin-agent 项目根目录新建 `.env`：

```env
# LLM 配置
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:7b-instruct
LLM_API_KEY=

# 数据源：akshare 免费不用密钥
DATA_SOURCE=akshare
TUSHARE_TOKEN=

# 服务器端口
SERVER_HOST=0.0.0.0
SERVER_PORT=8008
```

> ⚠️ `TUSHARE_TOKEN` 属于个人凭证，**不要写死在这里、不要提交 git**。
> 需要时用环境变量注入，或确保 `.env` 已加入 `.gitignore`。

---

## 五、启动与使用

```bash
cd fin-agent
source .venv/bin/activate
fin-agent
```

访问地址：

- 本机：`http://127.0.0.1:8008`
- 局域网：`http://服务器IP:8008`

命令行测试连通：

```bash
fin-agent run "查询贵州茅台最新财报"
```

---

## 六、托管为 systemd 服务（开机自启）

### 6.1 启动脚本

```bash
sudo nano /home/dingding/fin-agent/start.sh
```

```bash
#!/bin/bash
cd /home/dingding/fin-agent
source .venv/bin/activate
exec fin-agent --worker
```

```bash
sudo chmod a+x /home/dingding/fin-agent/start.sh
```

### 6.2 服务文件

```bash
sudo nano /etc/systemd/system/fin-agent.service
```

```ini
[Unit]
Description=Fin-Agent Service
After=network.target

[Service]
User=dingding
WorkingDirectory=/home/dingding/fin-agent
Environment="PATH=/home/dingding/fin-agent/.venv/bin:/usr/bin:/bin"
Environment="HOME=/home/dingding"
ExecStart=/home/dingding/fin-agent/start.sh
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### 6.3 加载、开机自启、启动

```bash
sudo systemctl daemon-reload
sudo systemctl enable fin-agent
sudo systemctl start fin-agent

# 防火墙（端口必须与 SERVER_PORT 一致 = 8008）
sudo ufw allow 8008/tcp
sudo ufw reload

# 常用控制
sudo systemctl stop fin-agent
sudo systemctl status fin-agent
journalctl -u fin-agent -f
```

> ⚠️ 原稿此处写的是 `8000/tcp`，与 `.env` 中 `SERVER_PORT=8008` 不一致，已按 8008 修正。

---

## 七、验证与排错

| # | 检查项 | 命令 / 说明 |
|---|---|---|
| 1 | Ollama 连通 | `curl http://127.0.0.1:11434/api/tags` |
| 2 | 检查 `.env` | 确认含 `OLLAMA_BASE_URL`、模型名、`DATA_SOURCE=akshare` |
| 3 | akshare 单独可用 | `python -c "import akshare as ak; print(ak.stock_zh_a_spot_em())"` |
| 4 | `command not found` | 把 `~/.local/bin` 加入 PATH |
| 5 | Ollama 连不上 | 确认 ollama server 正常，防火墙放行 11434 |
| 6 | 依赖冲突 | 全程在 venv 虚拟环境内操作，不动系统 Python |

---

## 八、与方案 A（自研脚本）的关系

| | 方案 A 自研脚本 | 方案 B Fin-Agent |
|---|---|---|
| 报告模板 | 完全自定义（六章节） | 跟随框架 |
| 容错策略 | 自写重试/熔断/缓存 | 框架内置，改动成本高 |
| 界面 | 命令行交互 | Web 页面 + CLI |
| 部署 | `python finance_agent_interactive.py` | systemd + 端口服务 |
| 适合 | 精细控制深度报告 | 快速可用、通用问答 |

建议：**两者可并行部署，注意端口不冲突**（方案 A 是纯命令行，无端口占用）。

> （注：部分内容由豆包 AI 生成）