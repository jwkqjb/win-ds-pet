@echo off
chcp 65001 >nul
title DeepSeek 鲸鱼娘 桌宠
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 python，请先安装 Python 3.9+ 并加入 PATH。
    pause
    exit /b 1
)
python pet.py
pause