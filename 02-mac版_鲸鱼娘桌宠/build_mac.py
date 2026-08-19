# -*- coding: utf-8 -*-
"""Mac 打包脚本：把桌宠打包成单个 .app（图片内嵌，无需外置图片）。

用法（在 Mac 上）：双击「打包成App.command」即可，本脚本由它调用。
"""
from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from pathlib import Path

import PyInstaller.__main__
from PIL import Image

from image_pipeline import prepare_at_height

BASE = Path(__file__).resolve().parent
APP_NAME = "鲸鱼娘桌宠"


def env_info() -> None:
    """打印环境信息，方便排查打包问题。"""
    print("---- 环境信息 ----")
    print(f"系统: {platform.system()} {platform.machine()} ({platform.version()})")
    print(f"Python: {sys.version.split()[0]}")
    try:
        print(f"PyInstaller: {PyInstaller.__version__}")
    except Exception:
        print("PyInstaller: 无法读取版本")
    try:
        import PyQt5
        print(f"PyQt5: {PyQt5.QtCore.PYQT_VERSION_STR}")
    except Exception:
        print("PyQt5: 未安装或导入失败")
    try:
        import PIL
        print(f"Pillow: {PIL.__version__}")
    except Exception:
        print("Pillow: 未安装")
    print("------------------")

    # PyInstaller 对过新 Python 版本支持滞后，给出提示
    major, minor = sys.version_info[:2]
    if (major, minor) >= (3, 14):
        print("[警告] Python 3.14+ 可能不被当前 PyInstaller 支持。")
        print("       如果打包失败，请安装 Python 3.12 或 3.13 后重试：")
        print("       https://www.python.org/downloads/")


def make_icns() -> Path | None:
    """用第一张鲸鱼娘图片生成 .icns 应用图标。"""
    names = sorted(BASE.glob("Windows养Deepseek鲸鱼娘*.png"))
    if not names:
        return None
    img = prepare_at_height(names[0], 1024)
    canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    canvas.paste(img, ((1024 - img.width) // 2, (1024 - img.height) // 2), img)
    iconset = BASE / "pet.iconset"
    if iconset.exists():
        shutil.rmtree(iconset)
    iconset.mkdir()
    for s in (16, 32, 128, 256, 512):
        canvas.resize((s, s), Image.LANCZOS).save(iconset / f"icon_{s}x{s}.png")
        canvas.resize((s * 2, s * 2), Image.LANCZOS).save(iconset / f"icon_{s}x{s}@2x.png")
    icns = BASE / f"{APP_NAME}.icns"
    try:
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(icns)], check=True)
        shutil.rmtree(iconset, ignore_errors=True)
        return icns
    except Exception as exc:  # iconutil 缺失时降级，不阻塞打包
        print("提示：生成图标失败，跳过（不影响打包）：", exc)
        shutil.rmtree(iconset, ignore_errors=True)
        return None


def main() -> None:
    imgs = sorted(BASE.glob("Windows养Deepseek鲸鱼娘*.png"))
    if not imgs:
        print("错误：没有找到鲸鱼娘图片（Windows养Deepseek鲸鱼娘*.png）")
        sys.exit(1)
    env_info()
    icns = make_icns()

    args = [
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", APP_NAME,
        "--distpath", str(BASE / "dist"),
        "--workpath", str(BASE / "build"),
        "--specpath", str(BASE),
    ]
    if icns:
        args += ["--icon", str(icns)]
    # 图片内嵌进 .app（Mac 上用冒号分隔源与目标）
    for img in imgs:
        args += ["--add-data", f"{img}:."]
    args.append(str(BASE / "pet.py"))

    print("开始打包，请耐心等待（约 2~5 分钟）...")
    try:
        PyInstaller.__main__.run(args)
    except SystemExit as exc:
        code = exc.code
        # PyInstaller 成功时退出码为 0，失败为非 0
        if code not in (0, None):
            print("\n[失败] 打包中断（退出码 %s）。请把本窗口所有文字/「打包日志.txt」发给开发者排查。" % code)
        raise
    except Exception as exc:
        print("\n[失败] 打包出现异常：", repr(exc))
        print("请把本窗口所有文字/「打包日志.txt」发给开发者排查。")
        sys.exit(1)

    app = BASE / "dist" / (APP_NAME + ".app")
    if app.is_dir():
        print(f"\n打包完成：{app}")
        print("把整个 .app 拖给同学即可，对方双击直接玩，无需装 Python。")
    else:
        print("\n[失败] 未找到打包产物，请把本窗口所有文字发回排查。")
        sys.exit(1)


if __name__ == "__main__":
    main()
