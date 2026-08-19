"""简单的烟雾测试: 验证 pet.py 可以导入并初始化，但不进入事件循环。"""
import os
import sys

# 避免进入事件循环
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PyQt5.QtWidgets import QApplication

import pet  # noqa: E402

app = QApplication(sys.argv)
p = pet.DesktopPet(pet.find_pet_images())
p.show()
print("OK 窗口尺寸:", p.width(), "x", p.height())
print("OK 位置:", p.pos())
# 触发一次台词
p.speak_random()
print("OK 台词气泡文本:", repr(p.bubble.text()))
# 关掉
p._quit()
print("SMOKE TEST PASSED")