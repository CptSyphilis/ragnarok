BG_DARK = '#14171c'
BG_DARKER = '#0d0f13'
BG_PANEL = '#1b1f26'
BG_PANEL_HOVER = '#242932'
BORDER = '#2c313b'
ACCENT_RED = '#e2596b'
ACCENT_BLUE = '#5fd0c0'
ACCENT_GREEN = '#6cce85'
ACCENT_PURPLE = '#9d8cff'
ACCENT_YELLOW = '#e6c25a'
TEXT_PRIMARY = '#eef0f4'
TEXT_SECONDARY = '#8e95a3'
WARNING = '#f0ad4e'

ATTRS = {
    'bg_dark': BG_DARK,
    'bg_darker': BG_DARKER,
    'bg_panel': BG_PANEL,
    'bg_panel_hover': BG_PANEL_HOVER,
    'border_color': BORDER,
    'accent_red': ACCENT_RED,
    'accent_blue': ACCENT_BLUE,
    'accent_green': ACCENT_GREEN,
    'accent_purple': ACCENT_PURPLE,
    'text_primary': TEXT_PRIMARY,
    'text_secondary': TEXT_SECONDARY,
}


def apply_to(obj):
    for name, value in ATTRS.items():
        setattr(obj, name, value)


def button(parent, text, command, fg, *, primary_bg=None, **opts):
    import tkinter as tk
    bg = primary_bg or BG_PANEL
    style = dict(bg=bg, fg=fg, activebackground=primary_bg or BG_PANEL_HOVER, activeforeground=fg,
                 relief='flat', bd=0, padx=20, pady=10, font=('Fira Sans', 9, 'bold'), cursor='hand2')
    if not primary_bg:
        style.update(highlightbackground=BORDER, highlightthickness=1)
    style.update(opts)
    return tk.Button(parent, text=text, command=command, **style)
