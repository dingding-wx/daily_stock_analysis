#!/bin/bash
# 自动激活虚拟环境，启动金融Agent
VENV="./stock-ollama/bin/activate"

if [ -f "$VENV" ]; then
    source "$VENV"
else
    echo "虚拟环境 stock-ollama 不存在，请先建好"
    exit 1
fi

python finance_agent_interactive.py
