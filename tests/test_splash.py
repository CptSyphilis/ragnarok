import pytest

PIL = pytest.importorskip('PIL')
from PIL import Image, ImageStat

from backend.scr import splash
from backend.scr.pathmanager import ASSETS_DIR

ART = ASSETS_DIR / 'gui.png'


def test_splash_keeps_the_art_shape_and_rounds_corners():
    img = splash.build_image(ART)
    src_w, src_h = Image.open(ART).size
    assert img.size == (splash.SPLASH_W, splash.SPLASH_H)
    assert abs(img.size[0] / img.size[1] - src_w / src_h) < 0.01
    assert img.getpixel((0, 0))[3] == 0
    assert img.getpixel((img.size[0] // 2, img.size[1] // 2))[3] == 255


def test_splash_does_not_darken_the_art():
    img = splash.build_image(ART).convert('RGB')
    plain = Image.open(ART).convert('RGB').resize(img.size, Image.Resampling.LANCZOS)
    box = (img.size[0] // 4, img.size[1] // 4, img.size[0] * 3 // 4, img.size[1] // 2)
    built = sum(ImageStat.Stat(img.crop(box)).mean)
    source = sum(ImageStat.Stat(plain.crop(box)).mean)
    assert built > source * 0.95


def test_splash_text_font_always_loads(monkeypatch):
    monkeypatch.setattr(splash, 'FONT_FILES', ('/nope/missing.ttf',))
    font = splash.text_font(14)
    assert font.getlength('Version: v1') > 0


def test_splash_warning_covers_cleaning_and_encryption():
    assert 'clean' in splash.WARNING.lower() and 'encrypt' in splash.WARNING.lower()
