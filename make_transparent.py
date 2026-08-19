"""
批量把桌宠图片的白色背景变成透明（floodfill 边缘法）。
只删除与图片边缘连通的近白像素，角色内部的白色（眼白/高光）会保留。
处理逻辑复用 image_pipeline.remove_white_bg，与 pet.py 完全一致。

用法:
    python make_transparent.py
处理结果保存在同目录 out_transparent/ 下。
"""
from pathlib import Path

from PIL import Image

from image_pipeline import PREPROCESS_MAX_SIZE, remove_white_bg

BASE = Path(__file__).resolve().parent
OUT = BASE / "out_transparent"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    files = sorted(BASE.glob("Windows养Deepseek鲸鱼娘*.png"))
    if not files:
        raise SystemExit("没有找到 Windows养Deepseek鲸鱼娘*.png 图片")

    for src in files:
        img = Image.open(src).convert("RGBA")
        # 大图先缩小加速
        if max(img.size) > PREPROCESS_MAX_SIZE:
            img.thumbnail((PREPROCESS_MAX_SIZE, PREPROCESS_MAX_SIZE), Image.LANCZOS)
        remove_white_bg(img)
        dst = OUT / src.name
        img.save(dst)
        print(f"{src.name} -> {dst.name} ({img.size[0]}x{img.size[1]})")
    print("完成。结果在 out_transparent/ 目录。")


if __name__ == "__main__":
    main()