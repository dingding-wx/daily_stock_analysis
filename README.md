本地 A 股金融 Agent 项目

> 
> 基于 Ubuntu + Ollama，提供三套可选方案，用于本地查询股票行情、财报、深度分析报告。
> 本项目仅为技术学习演示，**所有数据、AI 内容不构成任何投资建议**。

## 目录概览

```
stock-script/
├── README.md                          # 项目入口说明
├── finance_agent_interactive.py       # 路线2：自研交互主脚本
├── run.sh                             # 一键启动脚本
├── .gitignore                         # Git 忽略配置
├── .venv/                             # Python 虚拟环境
└── docs/
    ├── 01-方案总览.md
    ├── 02-路线1-fin-agent成品框架部署.md
    ├── 03-路线2-自研交互式脚本.md
    ├── 04-路线3-MCP接入方案.md
    ├── 05-环境依赖与准备.md
    ├── 06-VSCode+Git项目管理.md
    └── 07-排错清单.md
```

## 三条路线快速选择

表格

| 路线 | 说明 | 适合场景 |
| --- | --- | --- |
| 路线 1 | fin-agent 成品框架 | 快速验证、少写代码 |
| 路线 2 | 自研交互式 Python 脚本 | 高度自定义，主力迭代路线 |
| 路线 3 | MCP 标准服务 | 给 Open WebUI / Cursor 调用 |

## 快速上手

1. 先看环境准备：`docs/05-环境依赖与准备.md`，装好系统依赖、Ollama、Python 环境
2. 选型参考：`docs/01-方案总览.md`
3. 按选定路线对应的文档部署
4. 遇到报错优先查阅：`docs/07-排错清单.md`

## 基础前提

- 系统：Ubuntu（推荐 24.04）
- 大模型：Ollama，示例模型 `qwen2.5:14b-instruct`
- 数据源：AkShare（主力免费）、baostock 兜底备选
- 编辑器：VS Code + Git 管理代码与文档

## 路线 2（自研脚本）快速启动

```
cd ~/stock-script
# 激活虚拟环境
source .venv/bin/activate
# 运行
python finance_agent_interactive.py
# 或者一键脚本
./run.sh
```

支持命令：

```
600519                查看个股行情
分析 600519           行情+简要分析
估值 600519           估值指标
大盘 / 北向           大盘、北向资金
涨幅榜 / 跌幅榜
板块 白酒             板块查询
对比 600519 000858
自选添加 xxx / 自选列表 / 自选删除 xxx
深度 600519           多维度客观深度报告
exit / quit           退出
```

## 文档维护规范

- `docs/` 下编号顺序固定，新增文档顺延编号
- 代码、文档修改统一用 Git 提交
- 提交信息规范：`docs:` / `feat:` / `fix:` / `refactor:` / `chore:`

## 免责声明

本项目仅用于技术研究、本地大模型工具链学习。
股票数据存在延迟、接口变更风险；AI 输出可能存在偏差，不构成投资建议。

保存到项目根目录：`~/stock-script/README.md`

> （注：部分内容由豆包 AI 生成）