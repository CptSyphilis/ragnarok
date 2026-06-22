"""Loading splash screen shown while the main GUI window initializes.

Displays the background image (gui.png) in a small rounded, fading
panel with a neon inner glow and a bottom disclaimer, then hands off
to the main UI via the provided callback.
"""
from pathlib import Path

try:
    import tkinter as tk
    HAVE_TK = True
except Exception:
    tk = None  # type: ignore
    HAVE_TK = False

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

BG_DARK = '#020308'
SPLASH_W, SPLASH_H = 680, 420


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
        img = Image.open(str(self.bg_image_path)).convert('RGBA').resize((W, H), Image.Resampling.LANCZOS)

        overlay = Image.new('RGBA', (W, H), (0, 0, 0, 140))
        img = Image.alpha_composite(img, overlay)

        radius = 28
        mask = Image.new('L', (W, H), 0)
        d = ImageDraw.Draw(mask)
        d.rounded_rectangle([(0, 0), (W, H)], radius=radius, fill=255)
        img.putalpha(mask)

        glow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        for inset, alpha in ((2, 90), (5, 60), (8, 30)):
            gd.rounded_rectangle([(inset, inset), (W - inset, H - inset)],
                                 radius=max(12, radius - inset),
                                 outline=(94, 167, 255, alpha), width=2)
        glow = glow.filter(ImageFilter.GaussianBlur(radius=6))
        img = Image.alpha_composite(img, glow)

        draw = ImageDraw.Draw(img)
        try:
            sub_font = ImageFont.truetype("arial.ttf", 16)
            tiny_font = ImageFont.truetype("arial.ttf", 13)
        except Exception:
            sub_font = tiny_font = None

        version_text = "Version: v1"
        creator_text = "Creator: CptSyphilis"
        disclaimer = "Warning: Encryption can permanently alter files. Ensure backups before proceeding."

        def _draw_text_center(y, text, font, fill=(230, 237, 243, 255)):
            draw.text((W // 2, y), text, font=font, fill=fill, anchor='mm')

        pad = 16
        if sub_font:
            draw.text((pad, pad), version_text, font=sub_font, fill=(200, 208, 220, 235))
            try:
                r_w = draw.textlength(creator_text, font=sub_font)
            except Exception:
                r_w = len(creator_text) * 7
            draw.text((W - pad - r_w, pad), creator_text, font=sub_font, fill=(200, 208, 220, 235))

        _draw_text_center(H - 22, disclaimer, tiny_font, fill=(248, 81, 73, 220))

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
