BG = "#0e1116"
CARD = "#161a21"
CARD2 = "#1d222b"
HOVER = "#2a303b"
PRESS = "#343b48"
LINE = "#262c37"
EDGE = "#27384f"
TEXT = "#e6e9ef"
MUTED = "#8b93a1"
FAINT = "#545c69"
ACCENT = "#2f7bff"
ACCENT_H = "#4c8dff"
ACCENT_P = "#2464d6"
OK = "#35c46b"
WARN = "#f0b13a"
BAD = "#ef5b5b"
ROW_HOVER = "#1a1f28"
ROW_SEL = "#1f3358"
WHITE = "#ffffff"

SPACE = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24}
RADIUS = {"sm": 6, "md": 8}
TYPE = {
    "display": ("display", 20),
    "title": ("semibold", 12),
    "strong": ("semibold", 10),
    "body": ("regular", 10),
    "caption": ("regular", 9),
    "badge": ("semibold", 7),
}
FONTS = ("Inter",)
MONO_FONTS = ("JetBrains Mono",)
ICON_FONTS = ("Material Symbols Outlined",)
ICONS = {"add": "\ue145", "folder": "\ue2c8", "remove": "\ue92e", "clear": "\ue0b8",
         "send": "\ue163", "group": "\uea21", "log": "\ue8b3", "settings": "\ue8b8",
         "package": "\ue1a1", "clock": "\uefd6", "download": "\uf090", "done": "\uf0be",
         "failed": "\ue888",
         "donate": "\ue87e", "copy": "\ue14d", "goldhen": "\uea0b"}


def blend(a, b, t):
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))
