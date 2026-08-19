#!/bin/bash
# DeepSeek 鲸鱼娘桌宠 · Mac 一键打包成 .app
# 完成后 App 在 dist/ 文件夹里，可拷给其他 Mac 同学直接双击使用
# 运行过程会记录到「打包日志.txt」，失败时把该文件发给开发者排查
cd "$(dirname "$0")"

LOG="打包日志.txt"
echo "==> 开始打包 $(date '+%Y-%m-%d %H:%M:%S')" | tee "$LOG"

echo "==> 系统信息：" | tee -a "$LOG"
sw_vers 2>/dev/null | tee -a "$LOG"
echo "架构: $(uname -m)" | tee -a "$LOG"

echo "==> 检查 Python..." | tee -a "$LOG"
if ! command -v python3 >/dev/null 2>&1; then
    echo "[错误] 未检测到 python3，请先安装：https://www.python.org/downloads/" | tee -a "$LOG"
    read -n 1 -s -r -p "按任意键退出..."
    exit 1
fi
python3 --version 2>&1 | tee -a "$LOG"

echo "==> 检查 Xcode 命令行工具（打包必需）..." | tee -a "$LOG"
if ! xcode-select -p >/dev/null 2>&1; then
    echo "[错误] 未安装 Xcode 命令行工具，打包需要它。" | tee -a "$LOG"
    echo "        请在终端执行下面命令安装（约几分钟，需联网）：" | tee -a "$LOG"
    echo "        xcode-select --install" | tee -a "$LOG"
    echo "        装完后再双击本脚本即可。" | tee -a "$LOG"
    read -n 1 -s -r -p "按任意键退出..."
    exit 1
fi
echo "    OK: $(xcode-select -p)" | tee -a "$LOG"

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

echo "==> 检查依赖与打包工具..." | tee -a "$LOG"
if ! python -c "import PyInstaller, PyQt5, PIL" >/dev/null 2>&1; then
    echo "==> 安装依赖与打包工具（约 2~5 分钟，需联网）..." | tee -a "$LOG"
    pip install --quiet --timeout 120 PyInstaller PyQt5 Pillow >>"$LOG" 2>&1
    if [ $? -ne 0 ]; then
        echo "[错误] 首次安装失败，自动重试一次..." | tee -a "$LOG"
        pip install --quiet --timeout 120 PyInstaller PyQt5 Pillow >>"$LOG" 2>&1
        if [ $? -ne 0 ]; then
            echo "[错误] 依赖安装失败，请检查网络后重试（详情见 $LOG）" | tee -a "$LOG"
            read -n 1 -s -r -p "按任意键退出..."
            exit 1
        fi
    fi
    echo "    安装完成" | tee -a "$LOG"
fi

echo "==> 开始打包（约 2~5 分钟，请勿关闭窗口）..." | tee -a "$LOG"
python build_mac.py 2>&1 | tee -a "$LOG"
RESULT=${PIPESTATUS[0]}
if [ $RESULT -ne 0 ]; then
    echo "[失败] 打包未成功，请把「打包日志.txt」发给开发者排查。" | tee -a "$LOG"
    read -n 1 -s -r -p "按任意键退出..."
    exit 1
fi

echo
echo "完成！App 在 dist/鲸鱼娘桌宠.app"
echo "（拷给别人时把 .app 拖走即可，对方无需安装 Python）"
echo "（完整过程已记录在 $LOG）"
read -n 1 -s -r -p "按任意键打开所在文件夹..."
open "dist" 2>/dev/null || true
