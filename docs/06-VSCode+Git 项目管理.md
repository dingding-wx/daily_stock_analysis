> 目标：使用 VS Code 管理 stock-script 项目，Git 做版本备份，方便回滚、对比改动

## 一、VS Code 安装（Ubuntu）

```
sudo apt update
sudo apt install -y code
```

或者从官网下载 `.deb` 包安装。

### 推荐插件（必装）

1. **Python**：代码提示、运行、虚拟环境识别
2. **Markdown All in One**：预览、格式化 md 文档（docs 文件夹）
3. **GitLens**：查看每一行提交记录
4. **Code Spell Checker**：文档拼写检查（可选）

## 二、在 VS Code 打开项目

1. 打开 VS Code → `文件 → 打开文件夹`
2. 选择 `~/stock-script`
3. 左下角选择解释器：选中 `.venv/bin/python`（stock-ollama 虚拟环境）

## 三、Git 初始化（首次）

进入项目根目录：

```
cd ~/stock-script
git init
```

### 配置 git 基础信息（只需要执行一次）

```
git config --global user.name "你的名字"
git config --global user.email "你的邮箱"
```

### .gitignore 内容

根目录 `~/stock-script/.gitignore`

```
# 虚拟环境
.venv/
venv/

# 缓存、日志
__pycache__/
*.pyc
*.log

# 临时文件
*.tmp
*.swp

# 本地私有配置
.env
*.env

# 系统文件
.DS_Store
```

## 四、提交流程

```
# 查看改动
git status

# 添加所有变更
git add .

# 提交，写清楚改动内容
git commit -m "docs: 补充 01~05 文档"
```

### 常用提交规范（统一风格）

- `docs:` 文档新增 / 修改
- `feat:` 新增功能
- `fix:` 修复 bug
- `refactor:` 重构代码，功能不变
- `chore:` 调整配置、脚本

### 版本回滚常用

```
# 查看历史记录
git log

# 回退到某个 commit
git checkout 提交哈希值
```

## 五、VS Code 内 Git 操作

- 左侧「源代码管理」图标，可视化查看变更
- 点加号暂存，填写提交信息，提交
- 对比文件改动：点击文件，左右对比

## 六、文档维护约定

- 所有 `docs/0x-*.md` 统一编号，顺序不要乱
- 修改文档后，和代码一起 commit
- 不要在提交里放虚拟环境、缓存、密钥

## 七、配套启动脚本 run.sh

放在项目根目录，方便一键启动脚本，示例：

```
#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$SCRIPT_DIR/.venv"

if [ ! -d "$VENV" ]; then
  echo "虚拟环境不存在，请先执行：python3 -m venv .venv"
  exit 1
fi

source "$VENV/bin/activate"
python finance_agent_interactive.py
```

赋予执行权限：

```
chmod +x run.sh
```

## 关联文档

- 总览：`01-方案总览.md`
- 环境准备：`05-环境依赖与准备.md`
- 排错：`07-排错清单.md`

> 
> 风险提示：所有股票数据、AI 输出仅为技术演示，不构成投资建议。

保存路径：`docs/06-VSCode+Git项目管理.md`