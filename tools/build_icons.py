"""从 FetchDeck SVG 母版导出桌面 ICO 和 Android 自适应图标。"""
from io import BytesIO
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
SVG = (ROOT / 'docs/assets/fetchdeck.svg').read_text(encoding='utf-8')


def render(source, size):
    icon = QSvgRenderer(source.encode())
    if not icon.isValid():
        raise ValueError('SVG 无效')
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    icon.render(painter)
    painter.end()
    output = QBuffer()
    output.open(QIODevice.WriteOnly)
    image.save(output, 'PNG')
    return Image.open(BytesIO(bytes(output.data()))).convert('RGBA')


def build():
    render(SVG, 1024).save(ROOT / 'app/icon.ico', sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    android = ROOT / 'android/app/src/main/res'
    mark = SVG[:SVG.index('<rect')] + SVG[SVG.index('<path'):]
    mark = mark.replace('viewBox="0 0 128 128"', 'viewBox="-26 -26 180 180"')
    for dpi, unit in [('mdpi', 1), ('hdpi', 1.5), ('xhdpi', 2), ('xxhdpi', 3), ('xxxhdpi', 4)]:
        folder = android / ('mipmap-' + dpi)
        size = int(108 * unit)
        render(SVG, int(48 * unit)).save(folder / 'ic_launcher.png')
        render(mark, size).save(folder / 'ic_launcher_foreground.png')
        render(mark.replace('url(#aqua)', '#ffffff').replace('#f4fcff', '#ffffff'), size).save(folder / 'ic_launcher_monochrome.png')
        Image.new('RGB', (size, size), '#10202d').save(folder / 'ic_launcher_background.png')


if __name__ == '__main__':
    build()
