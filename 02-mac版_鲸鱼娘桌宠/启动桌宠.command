#!/bin/bash
# DeepSeek 鲸鱼娘桌宠 · Mac 启动脚本
# 首次运行会自动创建环境并安装依赖（需联网），之后秒开
# 运行过程会记录到「运行日志.txt」，异常时把该文件发给开发者排查
cd "$(dirname "$0")"

LOG="运行日志.txt"
echo "==> 启动鲸鱼娘桌宠 $(date '+%Y-%m-%d %H:%M:%S')" | tee "$LOG"

echo "==> 检查 Python..." | tee -a "$LOG"
if ! command -v python3 >/dev/null 2>&1; then
    echo "[错误] 未检测到 python3，请先安装：https://www.python.org/downloads/" | tee -a "$LOG"
    read -n 1 -s -r -p "按任意键退出..."
    exit 1
fi
python3 --version 2>&1 | tee -a "$LOG"

if [ ! -d ".venv" ]; then
    echo "==> 首次运行：创建虚拟环境..." | tee -a "$LOG"
    python3 -m venv .venv >>"$LOG" 2>&1
    if [ $? -ne 0 ]; then
        echo "[错误] 创建虚拟环境失败（详情见 $LOG）" | tee -a "$LOG"
        read -n 1 -s -r -p "按任意键退出..."
        exit 1
    fi
fi
source .venv/bin/activate

echo "==> 检查依赖..." | tee -a "$LOG"
if ! python -c "import PyQt5, PIL" >/dev/null 2>&1; then
    echo "==> 首次运行：安装依赖（约 2~5 分钟，需联网）..." | tee -a "$LOG"
    pip install --quiet --timeout 120 PyQt5 Pillow >>"$LOG" 2>&1
    if [ $? -ne 0 ]; then
        echo "[错误] 首次安装失败，自动重试一次..." | tee -a "$LOG"
        pip install --quiet --timeout 120 PyQt5 Pillow >>"$LOG" 2>&1
        if [ $? -ne 0 ]; then
            echo "[错误] 依赖安装失败，请检查网络后重试（详情见 $LOG）" | tee -a "$LOG"
            read -n 1 -s -r -p "按任意键退出..."
            exit 1
        fi
    fi
    echo "    安装完成" | tee -a "$LOG"
fi

echo "==> 启动鲸鱼娘桌宠~（关闭本窗口即退出桌宠）" | tee -a "$LOG"
python pet.py 2>&1 | tee -a "$LOG"
RESULT=${PIPESTATUS[0]}
if [ $RESULT -ne 0 ]; then
    echo "[失败] 桌宠意外退出，请把「运行日志.txt」发给开发者排查。" | tee -a "$LOG"
    read -n 1 -s -r -p "按任意键退出..."
fi
