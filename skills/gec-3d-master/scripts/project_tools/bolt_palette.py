# Палитра болтов: каждому типоразмеру (диаметр × длина) свой цвет. Общий для render_manual.py и build_manual_pdf.py
import re
SIZES = ["M2x6", "M2x8", "M2x10", "M2x12", "M3x6", "M3x8", "M3x10", "M3x12", "M3x16", "M3x20", "M3x25", "M3x40", "M4x8", "M4x10", "M4x12", "M4x16", "M4x20", "M4x50", "grub_M3x4", "grub_M3x8", "grub_M4x6"]
HEX = ["#e6194b", "#3cb44b", "#ffe119", "#4363d8", "#911eb4", "#46f0f0", "#f032e6", "#bcf60c", "#008080", "#9a6324", "#800000", "#000075", "#ff9ec4", "#808000", "#00c853", "#ff6d00", "#7c4dff", "#00b8d4", "#6d4c41", "#c0ca33", "#ad1457"]
COLOR = dict(zip(SIZES, HEX))
def norm(key):
    """ключ детали -> метка размера (M3x16 / grub_M3x4) или None"""
    m = re.match(r"^(?:ee_)?screw_(M\d)x(\d+)", key)
    if m: return "%sx%s" % (m.group(1), m.group(2))
    m = re.match(r"^(?:ee_)?grub_(M\d)x(\d+)", key)
    if m: return "grub_%sx%s" % (m.group(1), m.group(2))
    return None
def rgba(label):
    h = COLOR[label].lstrip("#"); return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)) + (1.0,)
def pretty(label):
    return ("Установочный %s×%s" % tuple(label[5:].split("x"))) if label.startswith("grub") else ("Винт %s×%s" % tuple(label.split("x")))
