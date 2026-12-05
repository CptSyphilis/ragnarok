from pathlib import Path

try:
    import tkinter as tk
    HAVE_TK = True
except Exception:
    tk = None
    HAVE_TK = False

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageTk
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

BG_DARK = '#020308'
SPLASH_W, SPLASH_H = 720, 405
RADIUS = 24
VERSION_TEXT = 'Version: v1'
CREATOR_TEXT = 'Creator: CptSyphilis'
WARNING = 'Cleaning and encryption change files for good. Keep backups.'
FONT_FILES = (
    '/usr/share/fonts/opentype/fira/FiraSans-Regular.otf',
    '/run/host/fonts/opentype/fira/FiraSans-Regular.otf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/run/host/fonts/truetype/dejavu/DejaVuSans.ttf',
)


def text_font(size):
    for path in FONT_FILES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def build_image(bg_image_path):
    W, H = SPLASH_W, SPLASH_H
    img = Image.open(str(bg_image_path)).convert('RGBA').resize((W, H), Image.Resampling.LANCZOS)

    mask = Image.new('L', (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (W, H)], radius=RADIUS, fill=255)
    img.putalpha(mask)

    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for inset, alpha in ((2, 80), (5, 50), (8, 24)):
        gd.rounded_rectangle([(inset, inset), (W - inset, H - inset)], radius=max(12, RADIUS - inset),
                             outline=(230, 120, 50, alpha), width=2)
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(radius=6)))

    draw = ImageDraw.Draw(img)
    small = text_font(14)
    tiny = text_font(12)
    pad = 16
    draw.text((pad, pad), VERSION_TEXT, font=small, fill=(220, 208, 196, 235))
    draw.text((W - pad, pad), CREATOR_TEXT, font=small, fill=(220, 208, 196, 235), anchor='ra')
    draw.text((W // 2, H - 16), WARNING, font=tiny, fill=(248, 110, 90, 230), anchor='mm')
    img.putalpha(ImageChops.darker(img.getchannel('A'), mask))
    return img


class Splash:
    def __init__(self, parent, bg_image_path: Path, settings: dict | None = None):
        self.parent = parent
        self.bg_image_path = Path(bg_image_path)
        self.settings = settings or {}

    def show_and_then_init(self, callback):
        if not HAVE_TK or not HAVE_PIL or not self.bg_image_path.exists():
            callback()
            return

        try:
            self._show(callback)
        except Exception:
            callback()

    def _show(self, callback):
        W, H = SPLASH_W, SPLASH_H
        img = build_image(self.bg_image_path)
        splash_img = ImageTk.PhotoImage(img)

        splash = tk.Toplevel(self.parent)
        splash.overrideredirect(True)
        splash.config(bg=BG_DARK)
        try:
            splash.attributes('-topmost', True)
        except Exception:
            pass

        sw = splash.winfo_screenwidth()
        sh = splash.winfo_screenheight()
        x = (sw - W) // 2
        y = (sh - H) // 2
        splash.geometry(f"{W}x{H}+{x}+{y}")

        lbl = tk.Label(splash, image=splash_img, bg=BG_DARK)
        lbl.image = splash_img
        lbl.pack(fill='both', expand=True)

        def _finalize():
            try:
                splash.destroy()
            except Exception:
                pass
            callback()

        def _fade_in(step=0.08):
            try:
                cur = float(splash.attributes('-alpha'))
            except Exception:
                _finalize()
                return
            if cur >= 1.0 - step:
                splash.attributes('-alpha', 1.0)
                splash.after(2400, _fade_out)
            else:
                splash.attributes('-alpha', cur + step)
                splash.after(30, _fade_in, step)

        def _fade_out(step=0.08):
            try:
                cur = float(splash.attributes('-alpha'))
            except Exception:
                _finalize()
                return
            if cur <= 0.0 + step:
                splash.attributes('-alpha', 0.0)
                _finalize()
            else:
                splash.attributes('-alpha', cur - step)
                splash.after(30, _fade_out, step)

        def _dismiss(*_):
            _fade_out()

        try:
            splash.attributes('-alpha', 0.0)
            _fade_in()
        except Exception:
            splash.after(2200, _finalize)

        lbl.bind('<Button-1>', _dismiss)
        splash.after(4200, _dismiss)
