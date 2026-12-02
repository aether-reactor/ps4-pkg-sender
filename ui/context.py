import time
import tkinter as tk
from tkinter import font as tkfont

from ui.theme import CARD2, FONTS, ICON_FONTS, LINE, MONO_FONTS, SPACE, TEXT, TYPE, blend


def draw_rounded_rect(canvas, x1, y1, x2, y2, r, **kw):
    pts = (x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1)
    return canvas.create_polygon(pts, smooth=True, **kw)


def truncate_to_width(font, text, width):
    if font.measure(text) <= width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if font.measure(text[:mid] + "...") <= width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "..."


def format_size(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def format_time_left(seconds):
    s = int(max(seconds, 0))
    if s < 60:
        return f"{s}s left"
    if s < 3600:
        return f"{s // 60}m {s % 60:02d}s left"
    return f"{s // 3600}h {(s % 3600) // 60:02d}m left"


class Ticker:
    def __init__(self, widget, interval_ms, step):
        self.widget, self.interval_ms, self.step = widget, interval_ms, step
        self.running, self.job = False, None

    def start(self):
        self.running = True
        if self.job is None:
            self.job = self.widget.after(self.interval_ms, self.tick)

    def stop(self):
        self.running = False
        if self.job is not None:
            self.widget.after_cancel(self.job)
            self.job = None

    def tick(self):
        self.job = None
        if not self.running or not self.widget.winfo_exists():
            return
        self.step()
        if self.running:
            self.job = self.widget.after(self.interval_ms, self.tick)


class UiContext:
    def __init__(self, root):
        self.root = root
        self.scale = root.winfo_fpixels("1i") / 96
        self.fonts, self.icons = self.load_fonts(root)
        self.animations = {}
        self.tip_window = None
        self.tip_job = None

    @staticmethod
    def load_fonts(root):
        families = set(tkfont.families(root))

        def pick(names):
            return next((f for f in names if f in families), None)

        regular = pick(FONTS) or "TkDefaultFont"
        mono = pick(MONO_FONTS) or "TkFixedFont"

        def make_font(kind, size):
            if kind == "regular":
                return tkfont.Font(root, family=regular, size=size)
            return tkfont.Font(root, family=regular, size=size, weight="bold")

        fonts = {name: make_font(kind, size) for name, (kind, size) in TYPE.items()}
        fonts["mono"] = tkfont.Font(root, family=mono, size=9)
        icon_family = pick(ICON_FONTS)
        icons = ({size: tkfont.Font(root, family=icon_family, size=size) for size in (10, 13)}
                 if icon_family else {})
        return fonts, icons

    def scaled(self, n):
        return max(1, int(round(n * self.scale)))

    def space(self, name):
        return self.scaled(SPACE[name])

    def animate(self, key, duration, step, done=None):
        self.cancel(key)
        start = time.perf_counter()

        def tick():
            p = min((time.perf_counter() - start) / duration, 1.0)
            try:
                step(1 - (1 - p) ** 3)
            except tk.TclError:
                self.animations.pop(key, None)
                return
            if p < 1:
                self.animations[key] = self.root.after(15, tick)
            else:
                self.animations.pop(key, None)
                if done:
                    done()
        tick()

    def fade(self, key, start, goal, duration, apply):
        self.animate(key, duration, lambda t: apply(blend(start, goal, t)))

    def cancel(self, key):
        job = self.animations.pop(key, None)
        if job:
            self.root.after_cancel(job)

    def cancel_owner(self, owner):
        for key in [k for k in self.animations if k[0] == owner]:
            self.cancel(key)

    def hide_tip(self):
        if self.tip_job:
            self.root.after_cancel(self.tip_job)
            self.tip_job = None
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None

    def show_tip(self, widget, text):
        self.hide_tip()
        self.tip_job = self.root.after(450, lambda: self.open_tip(widget, text))

    def open_tip(self, widget, text):
        self.tip_job = None
        if not widget.winfo_ismapped():
            return
        root = self.root
        win = tk.Toplevel(root, bg=LINE)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        tk.Label(win, text=text, bg=CARD2, fg=TEXT, font=self.fonts["caption"],
                 padx=self.space("sm"), pady=self.space("xs")).pack(padx=1, pady=1)
        win.update_idletasks()
        x = widget.winfo_rootx() + (widget.winfo_width() - win.winfo_reqwidth()) // 2
        x = min(x, root.winfo_rootx() + root.winfo_width() - win.winfo_reqwidth()
                - self.space("sm"))
        y = widget.winfo_rooty() + widget.winfo_height() + self.space("xs")
        win.geometry(f"+{x}+{y}")
        self.tip_window = win
