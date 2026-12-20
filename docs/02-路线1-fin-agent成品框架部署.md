> 路线 1：fin-agent 成品框架（开箱即用，适合快速验证）
> 对比自研脚本：不用自己写行情拉取、提示词、重试逻辑；可直接对接 Ollama。缺点是自定义深度报告模板、过滤规则改动不如手写脚本灵活。

## 前置条件

- Ubuntu 系统
- Python >= 3.8
- 已安装并正常运行 Ollama，本地地址：`http://127.0.0.1:11434`
- 提前拉好模型：示例 `qwen2.5:14b-instruct`
- 已装好 git、pip

## 方式一：pip 一键安装（最简）

```
# 安装
pip install -U fin-agent

# 启动
fin-agent
```

首次启动会进入引导配置页，依次设置大模型、数据源：

- 数据源：AkShare（免费优先），Tushare 可选（需要 token）
- LLM 提供商：选择 `ollama`
- API 地址：默认 `http://127.0.0.1:11434`
- 模型名称填写：`qwen2.5:14b-instruct`

配置文件默认路径：
`~/.config/fin-agent/.env`

清除旧配置（需要重置时）

```
fin-agent --clear-token
```

## 方式二：源码部署（推荐，方便改源码）

适合你想微调框架内部逻辑、看原始实现

```
# 清理旧版本
rm -rf fin-agent

# 拉取源码
git clone https://github.com/YUHAI0/fin-agent.git
cd fin-agent

# 后续更新代码
git pull

# 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 本地可编辑模式安装
pip install -e .

# 启动
fin-agent
```

## 启动后配置流程（Ollama 对接）

1. LLM 提供商：`ollama`
2. 服务地址：`http://127.0.0.1:11434`
3. 模型名称：`qwen2.5:14b-instruct`
4. 数据源选择：AkShare
5. 保存配置，回到主界面，即可查询股票

## 常用命令

```
fin-agent                 # 启动交互终端
fin-agent --clear-token   # 清空配置、token
```

## 优缺点

✅ 优点

- 现成封装，不用从头写行情、财报、新闻拉取
- 自带交互命令，开箱就能查个股、估值、板块
- 原生支持 Ollama，配置简单

❌ 缺点

- 深度报告模板、违禁词过滤、重试缓存逻辑受框架约束，修改成本高于手写脚本
- 数据源降级、异常兜底逻辑由框架决定，不方便精细调整

## 常见排错

1. Ollama 连接失败：先确认 `ollama serve` 在运行，端口 11434 正常
2. 模型不存在：先 `ollama pull qwen2.5:14b-instruct`
3. 数据源报错：检查 akshare 版本，虚拟环境是否激活
4. 配置不生效：执行 `fin-agent --clear-token` 重新引导

## 和另外两条路线对照

- 路线 1：fin-agent 成品框架 → 快速验证，少写代码
- 路线 2：自研交互式脚本 → 完全可控，自由定制报告、过滤、缓存策略
- 路线 3：MCP 服务 → 标准化工具，给 Open WebUI / Cursor 调用

> 
> 风险提示：所有股票数据与 AI 输出仅供参考，不构成投资建议。