"""
DeepSeek 鲸鱼娘 桌宠
===================
使用 PyQt5 实现的一个透明、可拖拽、带动画和台词气泡的桌面宠物。
图片使用工作目录下的 Windows养Deepseek鲸鱼娘.png。

作者: CodeBuddy
依赖: PyQt5, Pillow, numpy（可选，仅加速去白底；缺失时自动回退 PIL）
运行: python pet.py
说明: 图片预处理（去白底）结果缓存在 pet_cache/，之后启动/改大小瞬时完成
"""
from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path

from PIL import Image
from PyQt5.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    pyqtProperty,
)

from image_pipeline import prepare_at_height, purge_stale_cache
from PyQt5.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QGraphicsDropShadowEffect,
    QLabel,
    QMenu,
    QWidget,
)

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------
def _app_dir() -> Path:
    """程序所在目录：源码运行时是脚本目录；打包成 exe 后是 exe 所在目录。

    onefile 模式下 sys.executable 指向临时解压目录，必须用 sys.argv[0]
    才能拿到用户真正双击的那个 exe 的路径。
    """
    if getattr(sys, "frozen", False):
        return Path(sys.argv[0]).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = _app_dir()
# 优先使用去白底的版本；找不到时回退到原图
DEFAULT_IMAGE = BASE_DIR / "pet_transparent.png"
FALLBACK_IMAGE = BASE_DIR / "Windows养Deepseek鲸鱼娘.png"

# 台词池
SAYINGS = [
    "今天也请多关照~",
    "鯨魚娘 ～ 准备好干活啦！",
    "DeepSeek 永不眠 ♡",
    "别忘了喝水哦~",
    "Ī·là·là, 主人盯着我看？",
    "饭饭要趁热吃哟 🍚",
    "代码报错了吗？让我看看~",
    "右边靠边站，我的位置！",
    "需要我陪你聊天吗？",
    "喵喵喵？（我是鲸鱼）",
    "困了想打盹……zzZ",
    "主人辛苦了～",
    "摸摸头会力量满满哒！",
    "可以从这里拖动我到处走哦",
    "右键鼠标可以退出哦♪",
]

# 闲置时偶尔冒出的短句
IDLE_SAYINGS = [
    "嗯哼～",
    "游啊游～",
    "想摸鱼……",
    "……",
    "咕噜咕噜~",
]


def _search_dirs() -> list[Path]:
    """图片搜索目录，按优先级排列。

    - 打包后：优先 PyInstaller 解压目录（图片内嵌进 exe/.app），
      再回退到 exe 旁边（Windows 外置图片场景）。
    - 源码运行：脚本目录。
    """
    dirs: list[Path] = [BASE_DIR]
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            dirs.insert(0, Path(meipass))
    seen: set[str] = set()
    out: list[Path] = []
    for d in dirs:
        key = str(d)
        if key not in seen:
            seen.add(key)
            out.append(d)
    return out


def find_pet_images() -> list[Path]:
    """扫描目录，找出所有候选图片（按文件名排序）。

    优先找已去白底的 pet_transparent.png；其次扫描
    Windows养Deepseek鲸鱼娘*.png 系列图。
    """
    for d in _search_dirs():
        if not d.is_dir():
            continue
        transparent = d / "pet_transparent.png"
        if transparent.exists():
            return [transparent]
    names: list[Path] = []
    for d in _search_dirs():
        if d.is_dir():
            names.extend(sorted(d.glob("Windows养Deepseek鲸鱼娘*.png")))
    if names:
        return names
    # 最后兜底：搜索目录下任何 png
    names = []
    for d in _search_dirs():
        if d.is_dir():
            names.extend(sorted(d.glob("*.png")))
    return names


def _bubble_font() -> QFont:
    """台词气泡字体：Windows 用微软雅黑，Mac 用苹方。"""
    if sys.platform == "darwin":
        return QFont("PingFang SC", 12, QFont.Bold)
    return QFont("Microsoft YaHei", 11, QFont.Bold)


def pil_to_pixmap(img: Image.Image) -> QPixmap:
    """PIL RGBA 图 -> QPixmap（用 bytes 直接构造，避免 ImageQt 兼容问题）。"""
    data = img.tobytes("raw", "RGBA")
    qimg = QImage(data, img.width, img.height, img.width * 4, QImage.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())  # copy 保证 data 安全


def _in_out_sine(t: float) -> float:
    """QEasingCurve.InOutSine：与原摇摆/呼吸动画完全一致的缓动曲线。"""
    return (1.0 - math.cos(math.pi * t)) / 2.0


class SpeechBubble(QLabel):
    """台词气泡：白色圆角说话框 + 底部三角尾巴，指向说话的角色。"""

    _MARGIN = 16   # 文字到窗口边缘的留白
    _TAIL_H = 12   # 尾巴高度
    _TAIL_W = 16   # 尾巴宽度

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setText("")
        self.setFont(_bubble_font())
        self.setAlignment(Qt.AlignCenter)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(16)
        shadow.setOffset(0, 2)
        shadow.setColor(QColor(0, 0, 0, 140))
        self.setGraphicsEffect(shadow)
        self.hide()

    def sizeHint(self) -> QSize:
        sh = super().sizeHint()
        return QSize(
            sh.width() + self._MARGIN * 2,
            sh.height() + self._MARGIN * 2 + self._TAIL_H,
        )

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        m = self._MARGIN
        box = QRectF(m, m, self.width() - 2 * m, self.height() - 2 * m - self._TAIL_H)
        cx = self.width() / 2.0
        tail_left = QPointF(cx - self._TAIL_W / 2, box.bottom())
        tail_right = QPointF(cx + self._TAIL_W / 2, box.bottom())
        tail_tip = QPointF(cx, box.bottom() + self._TAIL_H)

        fill = QColor(255, 255, 255, 250)
        pen = QPen(QColor(200, 200, 212), 1.4)

        # 主体 + 尾巴填充
        p.setPen(Qt.NoPen)
        p.setBrush(fill)
        p.drawRoundedRect(box, 10, 10)
        p.drawPolygon([tail_left, tail_right, tail_tip])
        # 描边（尾巴与框底共用一条边）
        p.setBrush(Qt.NoBrush)
        p.setPen(pen)
        p.drawRoundedRect(box, 10, 10)
        p.drawLine(tail_left, tail_tip)
        p.drawLine(tail_right, tail_tip)

        # 文字
        p.setPen(QColor(45, 45, 66))
        p.setFont(self.font())
        text_rect = QRectF(
            box.left() + 6, box.top() + 5, box.width() - 12, box.height() - 10
        )
        p.drawText(text_rect, Qt.AlignCenter, self.text())

    def show_text(self, text: str, anchor: QPoint) -> None:
        """以 anchor 为气泡尾巴尖位置显示台词。"""
        self.setText(text)
        self.adjustSize()
        # 调一个合适的位置：左上角在 anchor 之上
        x = anchor.x() - self.width() // 2
        y = anchor.y() - self.height() - 30
        self.move(x, y)
        self.show()
        self.raise_()
        # 出现时淡入
        self.setWindowOpacity(0.0)
        QTimer.singleShot(0, lambda: self._fade_in())

    def _fade_in(self) -> None:
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(180)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.start(QPropertyAnimation.DeleteWhenStopped)

    def fade_out(self) -> None:
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(260)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.finished.connect(self.hide)
        anim.start(QPropertyAnimation.DeleteWhenStopped)


class DesktopPet(QWidget):
    """主桌宠窗口。"""

    DEFAULT_HEIGHT = 192  # 默认高度（像素），大尺寸

    def __init__(
        self,
        image_paths: list[Path] | Path,
        target_height: int = DEFAULT_HEIGHT,
        rotate_interval_ms: int = 20000,
    ) -> None:
        super().__init__()
        if isinstance(image_paths, Path):
            image_paths = [image_paths]
        self.image_paths = [p for p in image_paths if p.exists()]
        if not self.image_paths:
            raise FileNotFoundError("没有可用的图片")
        self.target_height = target_height
        self.rotate_interval_ms = rotate_interval_ms
        self._current_idx = 0
        self._switching = False

        # 启动时随机选一张，然后一次性预缓存所有图（之后切换秒开）
        if len(self.image_paths) > 1:
            self._current_idx = random.randrange(len(self.image_paths))
        self._preload_all()
        self._load_pixmap()

        # 窗口设置
        # SubWindow + Tool：避免在任务栏出现，独立浮窗
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.SubWindow
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)

        # 尺寸
        self.resize(self.base_pixmap.size())

        # 拖拽状态
        self._drag_pos: QPoint | None = None
        self._dragging = False

        # 摇摆 + 呼吸动画：合并为单个 30fps 定时器，按时间戳复现
        # 原来的两条无限 QPropertyAnimation 以 60fps 重绘，观感一致且开销减半
        self._sway_offset = 0.0
        self._breath = 1.0
        self._sway_amp = max(6.0, self.height() * 0.25)
        self._anim_start = time.monotonic()
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(33)
        self._anim_timer.timeout.connect(self._tick_animations)
        self._anim_timer.start()

        # 台词气泡
        self.bubble = SpeechBubble()

        # 气泡自动消失定时器（单发：每次说话重置，避免连续说话时
        # 多个 fade_out 排队，把刚出现的新气泡提前隐藏）
        self._bubble_hide_timer = QTimer(self)
        self._bubble_hide_timer.setSingleShot(True)
        self._bubble_hide_timer.timeout.connect(self.bubble.fade_out)

        # 闲置时偶尔冒泡
        self.idle_timer = QTimer(self)
        self.idle_timer.setInterval(15000)  # 15s
        self.idle_timer.timeout.connect(self._idle_speak)
        self.idle_timer.start()

        # 随机轮播换装（图片已在启动时预缓存）
        if len(self.image_paths) > 1:
            self.rotate_timer = QTimer(self)
            self.rotate_timer.setInterval(self.rotate_interval_ms)
            self.rotate_timer.timeout.connect(self.rotate_random)
            self.rotate_timer.start()

        # 放在右下角
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(
            screen.right() - self.width() - 40,
            screen.bottom() - self.height() - 40,
        )

    # ------------------------------------------------------------------
    # 动画相关属性
    # ------------------------------------------------------------------
    def get_sway(self) -> float:
        return self._sway_offset

    def set_sway(self, v: float) -> None:
        self._sway_offset = v
        self.update()

    swayOffset = pyqtProperty(float, fget=get_sway, fset=set_sway)

    def get_breath(self) -> float:
        return self._breath

    def set_breath(self, v: float) -> None:
        self._breath = v
        self.update()

    breath = pyqtProperty(float, fget=get_breath, fset=set_breath)

    def _tick_animations(self) -> None:
        """30fps 驱动摇摆与呼吸：周期 1.8s / 2.4s，InOutSine 往返。"""
        now = time.monotonic() - self._anim_start
        sway_t = (now % 1.8) / 1.8
        breath_t = (now % 2.4) / 2.4
        self._sway_offset = _in_out_sine(sway_t) * self._sway_amp
        self._breath = 0.98 + _in_out_sine(breath_t) * 0.04
        self.update()

    # ------------------------------------------------------------------
    # 资源
    # ------------------------------------------------------------------
    def _preload_all(self) -> None:
        """启动时预处理并缓存所有图片。

        去白底结果走磁盘缓存（pet_cache/），之后切换、改大小都是瞬时操作。
        """
        purge_stale_cache(self.image_paths)
        self._prepared: list[QPixmap] = []
        for i, path in enumerate(self.image_paths, 1):
            pix = pil_to_pixmap(prepare_at_height(path, self.target_height))
            self._prepared.append(pix)
            print(f"[加载图片] {i}/{len(self.image_paths)} {path.name}")

    def _load_pixmap(self) -> None:
        """从缓存里取当前索引的图。"""
        self.base_pixmap = self._prepared[self._current_idx]
        if self.base_pixmap.isNull():
            raise FileNotFoundError(f"无法加载图片: {self.image_paths[self._current_idx]}")

    # ------------------------------------------------------------------
    # 绘制
    # ------------------------------------------------------------------
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        # 计算呼吸缩放
        sw = self.base_pixmap.width() * self._breath
        sh = self.base_pixmap.height() * self._breath
        x = (self.width() - sw) / 2.0
        y = (self.height() - sh) / 2.0 + self._sway_offset * 0.3

        p.drawPixmap(QPointF(x, y), self.base_pixmap)

    # ------------------------------------------------------------------
    # 鼠标交互
    # ------------------------------------------------------------------
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            self._dragging = True
            event.accept()
        elif event.button() == Qt.RightButton:
            self._show_menu(event.globalPos())
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._dragging and self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._dragging = False
            self._drag_pos = None

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.speak_random()
            event.accept()

    def enterEvent(self, event) -> None:
        self.setCursor(Qt.OpenHandCursor)
        super().enterEvent(event)

    # ------------------------------------------------------------------
    # 菜单
    # ------------------------------------------------------------------
    def _show_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        # 样式
        menu.setStyleSheet(
            """
            QMenu {
                background-color: #fff;
                border: 1px solid #d8d8d8;
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                padding: 6px 18px;
                border-radius: 6px;
            }
            QMenu::item:selected {
                background-color: #ffe9e9;
                color: #315;
            }
            """
        )

        act_say = QAction("说话给我听", self)
        act_say.triggered.connect(self.speak_random)
        menu.addAction(act_say)

        act_scare = QAction("吓你一跳！", self)
        act_scare.triggered.connect(self._jump)
        menu.addAction(act_scare)

        if len(self.image_paths) > 1:
            # 当前第几张（只读提示）
            info = QAction(f"当前：第 {self._current_idx + 1}/{len(self.image_paths)} 张", self)
            info.setEnabled(False)
            menu.addAction(info)
            act_next = QAction("换一张", self)
            act_next.triggered.connect(self.next_image)
            menu.addAction(act_next)

        menu.addSeparator()

        # 大小：只保留大
        act = QAction("大小：大 (192)", self)
        act.triggered.connect(lambda _=False: self._set_height(192))
        menu.addAction(act)

        menu.addSeparator()

        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self._quit)
        menu.addAction(act_quit)

        menu.exec_(global_pos)

    # ------------------------------------------------------------------
    # 行为
    # ------------------------------------------------------------------
    def _head_anchor(self) -> QPoint:
        """角色头顶位置（用于台词气泡尾巴）。"""
        return self.mapToGlobal(QPoint(self.width() // 2, int(self.height() * 0.15)))

    def speak_random(self) -> None:
        text = random.choice(SAYINGS)
        self.bubble.show_text(text, self._head_anchor())
        self._bubble_hide_timer.start(3600)

    def _idle_speak(self) -> None:
        if not self.bubble.isVisible() and not self._dragging:
            text = random.choice(IDLE_SAYINGS)
            self.bubble.show_text(text, self._head_anchor())
            self._bubble_hide_timer.start(2200)

    def _jump(self) -> None:
        """快速上下跳一下。"""
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(360)
        start = self.pos()
        jump_h = max(20, int(self.height() * 0.9))
        anim.setStartValue(start)
        anim.setKeyValueAt(0.5, QPoint(start.x(), start.y() - jump_h))
        anim.setEndValue(start)
        anim.setEasingCurve(QEasingCurve.OutBounce)
        anim.start(QPropertyAnimation.DeleteWhenStopped)
        QTimer.singleShot(0, lambda: self.speak_random())

    def rotate_random(self) -> None:
        """随机切换到另一张图（带淡出淡入效果）。"""
        if len(self.image_paths) <= 1 or self._switching:
            return
        old_idx = self._current_idx
        while self._current_idx == old_idx:
            self._current_idx = random.randrange(len(self.image_paths))
        self._fade_switch()

    def next_image(self) -> None:
        """切换到下一张图（手动触发）。"""
        if len(self.image_paths) <= 1 or self._switching:
            return
        self._current_idx = (self._current_idx + 1) % len(self.image_paths)
        self._fade_switch()

    def _fade_switch(self) -> None:
        """切换图片：淡出 -> 换图 -> 淡入。

        用兜底定时器复位 _switching，不依赖动画信号——
        避免信号丢失导致轮播永远卡死在第一张。
        """
        self._switching = True
        self.setWindowOpacity(0.0)
        # 换图（从预缓存取，瞬时完成）
        self._load_pixmap()
        old_center = self.frameGeometry().center()
        self.resize(self.base_pixmap.size())
        self.move(old_center.x() - self.width() // 2, old_center.y() - self.height() // 2)
        # 淡入
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity")
        self._fade_anim.setDuration(220)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.finished.connect(self._finish_switch)
        self._fade_anim.start(QPropertyAnimation.DeleteWhenStopped)
        # 兜底：即使 finished 信号丢失，也强制复位（幂等）
        QTimer.singleShot(700, self._finish_switch)

    def _finish_switch(self) -> None:
        self._switching = False

    def _set_height(self, height: int) -> None:
        old_center = self.frameGeometry().center()
        self.target_height = height
        self._preload_all()
        self._load_pixmap()
        self.resize(self.base_pixmap.size())
        # 更新摇摆幅度
        self._sway_amp = max(6.0, self.height() * 0.25)
        # 保持中心位置不变
        new_x = old_center.x() - self.width() // 2
        new_y = old_center.y() - self.height() // 2
        self.move(new_x, new_y)

    def _quit(self) -> None:
        self.bubble.close()
        QApplication.instance().quit()


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    image_paths = find_pet_images()
    if not image_paths:
        print("找不到任何图片，请把 PNG 图片放到脚本目录下。", file=sys.stderr)
        return 1
    print(f"发现 {len(image_paths)} 张图片，随机轮播中…")

    pet = DesktopPet(image_paths)
    pet.show()
    pet.speak_random()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
