# 🐋 鲸鱼娘桌宠 · DeepSeek Whale Girl Desktop Pet

一个用 **PyQt5** 写成的透明、可拖拽、自带动画和台词气泡的桌面宠物。
她会在你的桌面上游来游去、眨眼睛，偶尔冒出几句 DeepSeek 味儿的吐槽。

> 源码基于 `pet.py` 开发，Windows / macOS 通用，已做跨平台适配。

![鲸鱼娘](Windows养Deepseek鲸鱼娘%20(1).png)

## ✨ 功能

- 🪟 **透明无边框窗口**：贴边悬浮、不遮挡工作区，可自由拖拽到桌面任意位置
- 🎬 **待机动画**：自动播放待机帧动画（走路/呼吸/眨眼等），帧图放在 `pet_cache/` 自动缓存
- 💬 **台词气泡**：随机冒出 DeepSeek 风格台词，右键菜单可切换台词 / 动画 / 退出
- 🧹 **智能去白底**：floodfill 边缘法只删除与图片边缘连通的近白像素，角色内部的白（眼白、高光）完整保留
- ⚡ **磁盘缓存**：去白底结果按源图 `大小+mtime` 缓存，之后启动 / 改大小瞬时完成

## 📁 项目结构

```
├── 01-win版_鲸鱼娘桌宠/        Windows 成品（双击 exe 即玩）
├── 02-mac版_鲸鱼娘桌宠/        Mac 专用（双击 .command 脚本运行/打包）
├── pet.py                      主程序（win/mac 通用源码）
├── image_pipeline.py           图片处理共享模块（去白底 + 缓存）
├── make_transparent.py         批量去白底工具（结果输出到 out_transparent/）
├── smoke_test.py               冒烟测试
├── 启动桌宠.bat                Windows 源码一键启动
└── Windows养Deepseek鲸鱼娘*.png  桌宠形象原图（9 帧动画素材）
```

## 🚀 快速开始

### 源码运行（推荐开发用）

```bash
# 1. 安装依赖（Python 3.8+）
python -m pip install PyQt5 Pillow numpy

# 2. 启动
python pet.py
```

> `numpy` 可选：仅用于加速去白底，缺失时自动回退到纯 PIL 实现。

### Windows 成品

下载 `01-win版_鲸鱼娘桌宠/` 目录，双击 `鲸鱼娘桌宠.exe`，把 exe 和 `Windows养Deepseek鲸鱼娘*.png` 图片放在同一个文件夹即可。

### macOS

在 Mac 上双击 `02-mac版_鲸鱼娘桌宠/启动桌宠.command` 运行；
双击 `打包成App.command` 可打包成 `.app`。

## 📦 自行打包（Windows）

```bash
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name 鲸鱼娘桌宠 pet.py
```

打包完成后，把 exe 与 `Windows养Deepseek鲸鱼娘*.png` 图片放同一文件夹。

## 🛠 图片处理工具

```bash
# 把 9 张素材图批量去白底，结果输出到 out_transparent/
python make_transparent.py
```

## ⚖️ License

[MIT](LICENSE)

---

*本项目为 AI 生成的趣味桌宠项目，欢迎 Star、提 Issue 或提交 PR。*
