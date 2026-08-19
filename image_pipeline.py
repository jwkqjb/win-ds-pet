"""
桌宠图片处理管线（共享模块）
============================
- 去白底：floodfill 边缘法，只删与图片边缘连通的近白像素
- 磁盘缓存：处理结果按「源文件 大小+mtime」缓存到 pet_cache/，
  之后每次启动 / 改大小直接复用，不再重复 floodfill
- 被 pet.py（运行时）与 make_transparent.py（批处理）共用

依赖: Pillow
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

try:
    import numpy as np

    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False

# 判定为"白色背景"的最低亮度（r,g,b 均 >= 该值）
WHITE_BG_THRESHOLD = 240
# floodfill 色差容差，背景白~浅灰都能连片吞掉
WHITE_BG_TOLERANCE = 40
# floodfill 预处理的最大边长（大图先缩到这里再处理）
PREPROCESS_MAX_SIZE = 512
# 缓存目录名
CACHE_DIR_NAME = "pet_cache"


def remove_white_bg(img: Image.Image) -> None:
    """就地修改 RGBA 图：删除与边缘连通的近白像素。

    角色内部的白色（眼白、高光、白发）被轮廓线隔开，不会被误删。
    有 numpy 时走向量化 BFS（快几十倍），否则回退到 PIL 逐种子 floodfill。
    """
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    if HAVE_NUMPY:
        _remove_white_bg_np(img)
    else:
        _remove_white_bg_pil(img)


def _remove_white_bg_np(img: Image.Image) -> None:
    """numpy 加速版：与 PIL 逐种子 floodfill 逐像素等价。

    PIL 的判据：种子色 c 可填充像素 p 当且仅当各通道绝对差之和
    （含 alpha）≤ WHITE_BG_TOLERANCE，且与 c 4-连通。且第一个种子
    填完整个背景后，其余种子已变透明、直接跳过——等效于用「第一个
    合格种子」的颜色做一次连通填充。这里用同一规则 + 向量化 BFS。
    """
    arr = np.array(img)  # HxWx4
    w, h = img.size
    rgb = arr[..., :3].astype(np.int16)
    a = arr[..., 3].astype(np.int16)

    # 1) 按 PIL 的采样顺序找第一个合格种子
    seed: tuple[int, int] | None = None
    for x in range(0, w, 12):
        for y in (0, h - 1):
            if (
                a[y, x] > 0
                and rgb[y, x, 0] >= WHITE_BG_THRESHOLD
                and rgb[y, x, 1] >= WHITE_BG_THRESHOLD
                and rgb[y, x, 2] >= WHITE_BG_THRESHOLD
            ):
                seed = (x, y)
                break
        if seed:
            break
    if seed is None:
        for y in range(0, h, 12):
            for x in (0, w - 1):
                if (
                    a[y, x] > 0
                    and rgb[y, x, 0] >= WHITE_BG_THRESHOLD
                    and rgb[y, x, 1] >= WHITE_BG_THRESHOLD
                    and rgb[y, x, 2] >= WHITE_BG_THRESHOLD
                ):
                    seed = (x, y)
                    break
            if seed:
                break
    if seed is None:
        # 与 PIL 一致：无种子则只做腐蚀
        alpha = img.split()[3].filter(ImageFilter.MinFilter(5))
        img.putalpha(alpha)
        return

    # 2) 到种子色的 L1 距离 ≤ 容差的像素可填充
    c = arr[seed[1], seed[0]].astype(np.int16)
    dist = (
        np.abs(rgb[..., 0] - c[0])
        + np.abs(rgb[..., 1] - c[1])
        + np.abs(rgb[..., 2] - c[2])
        + np.abs(a - c[3])
    )
    fill_mask = dist <= WHITE_BG_TOLERANCE

    # 3) 从边缘做 4-连通 BFS（迭代膨胀）
    visited = fill_mask.copy()
    visited[1:-1, 1:-1] = False
    while True:
        grow = np.zeros_like(visited)
        grow[1:, :] |= visited[:-1, :]
        grow[:-1, :] |= visited[1:, :]
        grow[:, 1:] |= visited[:, :-1]
        grow[:, :-1] |= visited[:, 1:]
        new = grow & fill_mask & ~visited
        if not new.any():
            break
        visited |= new
    arr[visited, 3] = 0
    img.putalpha(Image.fromarray(arr[..., 3], "L"))

    # 4) 腐蚀残留的浅色孤岛/浅色边（与 PIL 版一致）
    alpha = img.split()[3].filter(ImageFilter.MinFilter(5))
    img.putalpha(alpha)


def _remove_white_bg_pil(img: Image.Image) -> None:
    """PIL 逐种子 floodfill（与旧版 pet.py 一致，仅作为无 numpy 时的回退）。"""
    w, h = img.size
    th = WHITE_BG_THRESHOLD

    # 沿四条边采样找白色种子点
    seeds: list[tuple[int, int]] = []
    for x in range(0, w, 12):
        for y in (0, h - 1):
            r, g, b, a = img.getpixel((x, y))
            if r >= th and g >= th and b >= th and a > 0:
                seeds.append((x, y))
    for y in range(0, h, 12):
        for x in (0, w - 1):
            r, g, b, a = img.getpixel((x, y))
            if r >= th and g >= th and b >= th and a > 0:
                seeds.append((x, y))
    seeds = list(dict.fromkeys(seeds))

    for seed in seeds:
        try:
            ImageDraw.floodfill(img, seed, (0, 0, 0, 0), thresh=WHITE_BG_TOLERANCE)
        except Exception:
            continue

    # 缩放插值会把背景白色切成小孤岛（floodfill 够不到），
    # 对 alpha 做一次腐蚀，把残留的白色孤岛/浅色边一起清掉。
    alpha = img.split()[3].filter(ImageFilter.MinFilter(5))
    img.putalpha(alpha)


def _cache_dir() -> Path:
    """缓存目录。

    - 源码运行：脚本目录下。
    - Windows 打包：exe 旁边，便于迁移。
    - Mac 打包：写入用户缓存目录（.app 内目录不可写）。
    """
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin":
            return Path.home() / "Library" / "Caches" / "DeepseekWhalePet" / CACHE_DIR_NAME
        return Path(sys.argv[0]).resolve().parent / CACHE_DIR_NAME
    return Path(__file__).resolve().parent / CACHE_DIR_NAME


def _source_key(path: Path) -> str:
    """按 文件大小+mtime 生成缓存 key，源文件被替换后自动失效。"""
    st = path.stat()
    raw = f"{st.st_size}:{st.st_mtime_ns}".encode("utf-8")
    return hashlib.md5(raw).hexdigest()[:12]


def _cache_path(src: Path) -> Path:
    return _cache_dir() / f"{src.stem}_{_source_key(src)}.png"


def purge_stale_cache(sources: list[Path]) -> None:
    """删除不再对应当前源文件的缓存，避免目录无限膨胀。"""
    cache = _cache_dir()
    if not cache.exists():
        return
    keep = {_cache_path(p).name for p in sources}
    for f in cache.glob("*.png"):
        if f.name not in keep:
            try:
                f.unlink()
            except OSError:
                pass


def prepare_source(path: Path) -> Image.Image:
    """源图 -> 去白底，返回 ≤PREPROCESS_MAX_SIZE 的透明图。

    结果缓存到 pet_cache/（按源文件 大小+mtime 失效），
    只有首次处理才需要执行慢速的 floodfill。
    """
    cache = _cache_dir()
    cache.mkdir(exist_ok=True)
    dst = _cache_path(path)
    if dst.exists():
        return Image.open(dst).convert("RGBA")

    img = Image.open(str(path)).convert("RGBA")
    if max(img.size) > PREPROCESS_MAX_SIZE:
        img.thumbnail((PREPROCESS_MAX_SIZE, PREPROCESS_MAX_SIZE), Image.LANCZOS)
    remove_white_bg(img)
    tmp = dst.with_name(dst.name + ".tmp")
    img.save(tmp, format="PNG")
    tmp.replace(dst)
    return img


def prepare_at_height(path: Path, target_height: int) -> Image.Image:
    """源图 -> 去白底（缓存）-> 等比缩放到目标高度。"""
    img = prepare_source(path)
    h = target_height
    w = max(1, round(img.width * h / img.height))
    return img.resize((w, h), Image.LANCZOS)