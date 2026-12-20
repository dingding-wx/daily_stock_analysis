# 本地金融 Agent 项目文档（索引）

> 项目定位：在**纯 CPU 的 Ubuntu 机器**上，用本地大模型（Ollama + Qwen2.5）做 A 股行情查询与客观数据整理。
> 核心原则：**数据由脚本取，模型只渲染；不预测涨跌、不给买卖建议。**

---

## 一、运行环境（基线）

| 项目 | 配置 |
|---|---|
| 主板 | X99 HD3 v2.0 |
| CPU | Intel Xeon E5-2666 v3 |
| 内存 | 32 GB |
| 显卡 | AMD Radeon HD 5450（亮机卡，无 ROCm 加速能力，不参与推理） |
| 硬盘 | SemsoTai X400 NVMe 512 GB |
| 系统 | Ubuntu 24.04 |
| 模型 | `qwen2.5:14b-instruct-q4_K_M`（Ollama，100% CPU 推理） |
| 代码位置 | `~/stock-script/`，虚拟环境 `~/stock-ollama` |

**关键结论：机器没有可用 GPU，模型必须全部走 CPU + 内存推理。所有性能与超时相关的设计都以此为出发点。**

---

## 二、文档目录

| 文档 | 内容 |
|---|---|
| [01-路线选型.md](docs/01-路线选型.md) | 三条技术路线的定义、对比、选型结论 |
| [02-架构设计.md](docs/02-架构设计.md) | Fin-Agent 预取渲染架构、模块职责、数据流 |
| [03-数据源清单.md](docs/03-数据源清单.md) | 各数据源能力/稳定性矩阵、已知坑与替代方案 |
| [04-部署运维.md](docs/04-部署运维.md) | Ubuntu 环境配置、Ollama 调优、swap、systemd |
| [05-踩坑与决策记录.md](docs/05-踩坑与决策记录.md) | 按时间记录的故障、根因、修复（ADR 风格） |
| [06-待办与迭代.md](docs/06-待办与迭代.md) | 未完成项、优化方向、优先级 |
| [07-方案对比.md](docs/07-方案对比.md) | 自研脚本 vs Fin-Agent 成品框架：对比、选择建议 |
| [08-fin-agent-deploy.md](docs/08-fin-agent-deploy.md) | Fin-Agent 完整部署原稿：安装、.env、systemd、防火墙、排错 |
| [09-daily-stock-analysis.md](docs/09-daily-stock-analysis.md) | 路线 4｜DSA 一体化自动日报：定位、能力、四种部署形态 |

---

## 三、当前状态（一句话）

主线走**路线 1｜Fin-Agent 预取渲染**：单文件交互脚本 `finance_agent_interactive.py`，
已实现行情/估值/大盘/板块/对比/自选/深度报告，深度报告带固定模板、章节校验、违禁词过滤、缓存与多源重试。
主要遗留问题：**akshare 免费接口不稳定，超时与改名频繁**。

---

## 四、路线速查

- **路线 1｜Fin-Agent 预取渲染（Stock-Prefetch-Agent）** — 当前主线。脚本预先拉取 + 重试 + 降级 + 缓存 + 模板校验，LLM 只做渲染。可控性最强。
- **路线 2｜Ollama 原生函数调用（Ollama-Func-Tool）** — 轻量，模型自主决定何时取数。绑定 Ollama，跨客户端复用差。
- **路线 3｜MCP 标准化服务（Stock-MCP-Server）** — 独立 MCP Server，Open WebUI / Cursor / WorkBuddy 共用。现代解耦，但 akshare 稳定性问题依旧存在。
- **路线 4｜DSA 一体化自动日报（DSA-Auto-Report）** — 现成开源项目，定时拉数 → LLM 分析 → 生成日报 → 推送，自带 Web 工作台。解决「每天自动扫一批股票」而非「单只精细分析」。

> 另一维度看，落地形态主要是两套：**方案 A 自研脚本**（即路线 1 的自研实现）与 **方案 B Fin-Agent 成品框架**（现成项目开箱即用）。详见 [07-方案对比.md](docs/07-方案对比.md)。

**广度 + 深度搭配建议**：DSA（路线 4）每天扫一批股票出简报 → 发现异常后用手写脚本（路线 1）跑 `深度 代码` 细看。

> （注：部分内容由豆包 AI 生成）