import math
import tkinter as tk

from ui import winapi
from ui.context import Ticker, draw_rounded_rect
from ui.theme import (ACCENT, ACCENT_H, ACCENT_P, BAD, BG, CARD, CARD2, EDGE, FAINT, HOVER,
                      ICONS, LINE, MUTED, OK, RADIUS, TEXT, WHITE, blend)


class Button(tk.Canvas):
    def __init__(self, parent, ctx, text, command, kind="secondary", icon=None, tip=None,
                 tone=MUTED):
        self.surface = parent["bg"]
        super().__init__(parent, bg=self.surface, highlightthickness=0, cursor="hand2")
        self.ctx = ctx
        self.command = command
        self.kind = kind
        self.palette = self.build_palette(kind, tone)
        self.label_font = ctx.fonts["strong" if kind == "primary" else "body"]
        self.icon_font = ctx.icons.get(10)
        self.glyph = ICONS.get(icon) if ctx.icons else None
        self.tip = tip
        self.text = text
        self.enabled, self.compact, self.active, self.badge = True, False, False, 0
        self.hovered = self.pressed = False
        self.fill, self.edge = self.current_colors()[:2]
        self.height_px = self.label_font.metrics("linespace") + ctx.scaled(16)
        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
        self.bind("<ButtonPress-1>", self.on_press)
        self.bind("<ButtonRelease-1>", self.on_release)
        self.redraw()

    def build_palette(self, kind, tone):
        s = self.surface
        if kind == "primary":
            return {"fill": (ACCENT, ACCENT_H, ACCENT_P),
                    "edge": (blend(ACCENT, WHITE, 0.15), ACCENT_H, ACCENT_P),
                    "text": (WHITE, WHITE), "icon": (WHITE, WHITE)}
        if kind == "secondary":
            return {"fill": (blend(CARD2, tone, 0.08), blend(CARD2, tone, 0.2),
                             blend(CARD2, tone, 0.3)),
                    "edge": (blend(LINE, tone, 0.3), blend(LINE, tone, 0.75),
                             blend(LINE, tone, 0.9)),
                    "text": (TEXT, TEXT), "icon": (blend(tone, TEXT, 0.25), tone)}
        return {"fill": (s, blend(s, tone, 0.14), blend(s, tone, 0.24)),
                "edge": (s, blend(s, tone, 0.4), blend(s, tone, 0.55)),
                "text": (MUTED, TEXT), "icon": (blend(tone, MUTED, 0.35), tone)}

    def current_colors(self):
        p = self.palette
        if not self.enabled:
            fill = self.surface if self.kind == "ghost" else CARD2
            return fill, fill, FAINT, FAINT
        if self.pressed and self.hovered:
            n = 2
        elif self.hovered or self.active:
            n = 1
        else:
            n = 0
        lit = min(n, 1)
        return p["fill"][n], p["edge"][n], p["text"][lit], p["icon"][lit]

    def visible_label(self):
        if self.glyph and (self.compact or not self.text):
            return None
        return self.text or self.tip or ""

    def content_width(self, label):
        if label is None:
            return self.height_px
        width = self.ctx.space("lg") * 2 + self.label_font.measure(label)
        if self.glyph:
            width += self.icon_font.measure(self.glyph) + self.ctx.space("sm")
        return width

    def redraw(self):
        self.delete("all")
        label, h = self.visible_label(), self.height_px
        _, _, text_colour, icon_colour = self.current_colors()
        w = self.content_width(label)
        self.config(width=w, height=h)
        y = h / 2 + (self.ctx.scaled(1) if self.pressed and self.hovered else 0)
        draw_rounded_rect(self, 0, 0, w - 1, h - 1, self.ctx.scaled(RADIUS["md"]),
                          fill=self.fill, outline=self.edge, tags="bg")
        if label is None:
            self.create_text(w / 2, y, text=self.glyph, font=self.icon_font, fill=icon_colour,
                             tags="icon")
        else:
            self.draw_label(label, text_colour, icon_colour, y)
        if self.badge:
            self.draw_badge(w)

    def draw_label(self, label, text_colour, icon_colour, y):
        x = self.ctx.space("lg")
        if self.glyph:
            self.create_text(x, y, text=self.glyph, font=self.icon_font, fill=icon_colour,
                             anchor="w", tags="icon")
            x += self.icon_font.measure(self.glyph) + self.ctx.space("sm")
        self.create_text(x, y, text=label, font=self.label_font, fill=text_colour, anchor="w",
                         tags="text")

    def draw_badge(self, width):
        r = self.ctx.scaled(8)
        self.create_oval(width - 2 * r, 0, width, 2 * r, fill=ACCENT, outline="")
        self.create_text(width - r, r, text=str(min(self.badge, 99)),
                         font=self.ctx.fonts["badge"], fill=WHITE)

    def animate_colors(self):
        fill_goal, edge_goal, text_colour, icon_colour = self.current_colors()
        self.itemconfig("text", fill=text_colour)
        self.itemconfig("icon", fill=icon_colour)
        fill_start, edge_start = self.fill, self.edge

        def step(t):
            self.fill = blend(fill_start, fill_goal, t)
            self.edge = blend(edge_start, edge_goal, t)
            self.itemconfig("bg", fill=self.fill, outline=self.edge)
        self.ctx.animate((str(self), "fill"), 0.16, step)

    def on_enter(self, event):
        self.hovered = True
        self.animate_colors()
        hint = self.tip or (self.text if self.visible_label() is None else None)
        if hint:
            self.ctx.show_tip(self, hint)

    def on_leave(self, event):
        self.hovered = False
        self.animate_colors()
        self.ctx.hide_tip()

    def on_press(self, event):
        self.ctx.hide_tip()
        if not self.enabled:
            return
        self.pressed = True
        self.redraw()
        self.animate_colors()

    def on_release(self, event):
        was_pressed, self.pressed = self.pressed, False
        if not was_pressed:
            return
        self.redraw()
        self.animate_colors()
        if self.hovered and self.enabled:
            self.command()

    def restyle(self, **changes):
        if all(getattr(self, k) == v for k, v in changes.items()):
            return
        for k, v in changes.items():
            setattr(self, k, v)
        if "enabled" in changes:
            self.config(cursor="hand2" if self.enabled else "arrow")
        self.ctx.cancel((str(self), "fill"))
        self.fill, self.edge = self.current_colors()[:2]
        self.redraw()


class ProgressBar(tk.Canvas):
    def __init__(self, parent, ctx, thickness):
        super().__init__(parent, bg=parent["bg"], height=ctx.scaled(thickness),
                         highlightthickness=0)
        self.ctx = ctx
        self.thickness = ctx.scaled(thickness)
        self.value, self.colour, self.phase = 0.0, ACCENT, 0.0
        self.busy = self.shimmer = False
        self.ticker = Ticker(self, 24, self.advance)
        self.bind("<Configure>", lambda e: self.redraw())

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.thickness
        r = h / 2
        if w <= h:
            return
        span = w - h
        self.create_line(r, r, w - r, r, width=h, capstyle="round",
                         fill=blend(CARD2, self.colour, 0.12))
        if self.busy:
            eased = (1 - math.cos(math.pi * self.phase)) / 2
            seg = span * 0.3
            x = -seg + (span + seg) * eased + r
            self.draw_segment(x - seg * 0.6, x, blend(CARD2, self.colour, 0.45), r, w - r)
            self.draw_segment(x, x + seg, self.colour, r, w - r)
        elif self.value > 0.002:
            end = r + span * min(self.value, 1.0)
            self.create_line(r, r, end, r, width=h, capstyle="round", fill=self.colour)
            if self.shimmer:
                seg = max(h * 4, (end - r) * 0.25)
                x = r - seg + (end - r + seg) * self.phase
                self.draw_segment(x, x + seg, blend(self.colour, WHITE, 0.35), r, end)

    def draw_segment(self, x1, x2, colour, lo, hi):
        x1, x2, y = max(lo, x1), min(hi, x2), self.thickness / 2
        if x2 > x1:
            self.create_line(x1, y, x2, y, width=self.thickness, capstyle="round", fill=colour)

    def advance(self):
        self.phase = (self.phase + (0.018 if self.busy else 0.014)) % 1
        self.redraw()

    def update_ticker(self):
        if self.busy or self.shimmer:
            self.ticker.start()
        else:
            self.ticker.stop()

    def set_value(self, value, colour):
        start, start_colour = self.value, self.colour
        if abs(value - start) < 0.001 and colour == start_colour:
            self.redraw()
            return

        def step(t):
            self.value = start + (value - start) * t
            self.colour = blend(start_colour, colour, t)
            self.redraw()
        self.ctx.animate((str(self), "value"), 0.45, step)

    def set_shimmer(self, shimmer):
        if shimmer != self.shimmer:
            self.shimmer = shimmer
            self.update_ticker()
            self.redraw()

    def set_busy(self, busy, colour=None):
        if colour:
            self.colour = colour
        if busy == self.busy:
            return
        self.busy = busy
        if busy:
            self.ctx.cancel((str(self), "value"))
            self.value = 0.0
        self.phase = 0.0
        self.update_ticker()
        self.redraw()


class Field(tk.Frame):
    def __init__(self, parent, ctx, label, var, width, validator):
        super().__init__(parent, bg=CARD)
        self.ctx, self.var, self.validator, self.focused = ctx, var, validator, False
        self.border = EDGE
        tk.Label(self, text=label, bg=CARD, fg=MUTED,
                 font=ctx.fonts["caption"]).pack(anchor="w", pady=(0, ctx.space("xs")))
        self.shell = tk.Frame(self, bg=CARD2, highlightthickness=1, highlightbackground=EDGE)
        self.shell.pack(fill="x")
        self.entry = tk.Entry(self.shell, textvariable=var, width=width, bg=CARD2, fg=TEXT,
                              insertbackground=TEXT, relief="flat", bd=0,
                              font=ctx.fonts["body"], highlightthickness=0)
        self.entry.pack(fill="x", padx=ctx.space("sm"), pady=ctx.scaled(7))
        self.entry.bind("<FocusIn>", lambda e: self.set_focused(True))
        self.entry.bind("<FocusOut>", lambda e: self.set_focused(False))
        trace = var.trace_add("write", lambda *_: self.is_valid())
        self.bind("<Destroy>", lambda e: e.widget is self and var.trace_remove("write", trace))
        self.is_valid()

    def set_focused(self, value):
        self.focused = value
        self.is_valid()

    def is_valid(self):
        ok = self.validator(self.var.get())
        goal = ACCENT if self.focused and ok else EDGE if ok else BAD

        def apply(c):
            self.border = c
            self.shell.config(highlightbackground=c)
        self.ctx.fade((str(self), "border"), self.border, goal, 0.15, apply)
        return ok


class Popup(tk.Toplevel):
    def __init__(self, root, ctx, title, on_close=None, resizable=False):
        super().__init__(root, bg=BG)
        self.withdraw()
        self.ctx, self.on_close = ctx, on_close
        self.title(title)
        self.resizable(resizable, resizable)
        self.transient(root)
        self.body = tk.Frame(self, bg=BG, padx=ctx.space("xl"), pady=ctx.space("xl"))
        self.body.pack(fill="both", expand=True)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())

    def present(self):
        root = self.master
        self.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - self.winfo_reqwidth()) // 2
        y = root.winfo_rooty() + (root.winfo_height() - self.winfo_reqheight()) // 3
        x, y, rise = max(0, x), max(0, y), self.ctx.scaled(12)
        self.geometry(f"+{x}+{y + rise}")
        self.attributes("-alpha", 0.0)
        self.deiconify()
        winapi.style_title_bar(self, BG)
        self.focus_set()

        def step(t):
            self.attributes("-alpha", t)
            self.geometry(f"+{x}+{y + round(rise * (1 - t))}")
        self.ctx.animate((str(self), "enter"), 0.2, step)

    def close(self):
        if self.on_close:
            self.on_close()
        self.destroy()


class StatusPill(tk.Canvas):
    def __init__(self, parent, ctx, command, tip):
        super().__init__(parent, bg=parent["bg"], highlightthickness=0, cursor="hand2")
        self.ctx, self.tip = ctx, tip
        self.reachable, self.label_text, self.phase, self.hovered = (
            None, "Checking PS4...", 0.0, False)
        self.ticker = Ticker(self, 40, self.advance)
        self.bind("<Enter>", lambda e: self.set_hovered(True))
        self.bind("<Leave>", lambda e: self.set_hovered(False))
        self.bind("<Button-1>", lambda e: (ctx.hide_tip(), command()))
        self.redraw()

    def redraw(self):
        ctx, font = self.ctx, self.ctx.fonts["body"]
        self.delete("all")
        h = font.metrics("linespace") + ctx.scaled(16)
        cx, cy = ctx.scaled(22), h / 2
        w = cx + ctx.space("lg") + font.measure(self.label_text) + ctx.space("lg")
        self.config(width=w, height=h)
        colour = {True: OK, False: BAD}.get(self.reachable, MUTED)
        surface = blend(CARD, colour, 0.14 if self.hovered else 0.06)
        draw_rounded_rect(self, 0, 0, w - 1, h - 1, h / 2 - 1, fill=surface,
                          outline=blend(LINE, colour, 0.6 if self.hovered else 0.35))
        if self.reachable:
            r = ctx.scaled(4) + ctx.scaled(6) * self.phase
            self.create_oval(cx - r, cy - r, cx + r, cy + r, width=ctx.scaled(2),
                             outline=blend(colour, surface, self.phase))
        d = ctx.scaled(4)
        self.create_oval(cx - d, cy - d, cx + d, cy + d, fill=colour, outline="")
        self.create_text(cx + ctx.space("lg"), cy, text=self.label_text, font=font, fill=TEXT,
                         anchor="w")

    def advance(self):
        self.phase = (self.phase + 0.03) % 1
        self.redraw()

    def set_reachable(self, reachable, host):
        self.label_text = (f"PS4 online · {host}" if reachable
                           else f"PS4 not reachable · {host}")
        self.reachable = reachable
        self.redraw()
        if reachable:
            self.ticker.start()
        else:
            self.ticker.stop()

    def set_hovered(self, value):
        self.hovered = value
        self.redraw()
        if value:
            self.ctx.show_tip(self, self.tip)
        else:
            self.ctx.hide_tip()


class DropZone(tk.Canvas):
    def __init__(self, parent, ctx):
        super().__init__(parent, bg=CARD, highlightthickness=0)
        self.ctx, self.phase = ctx, 0.0
        self.ticker = Ticker(self, 33, self.advance)
        self.bind("<Configure>", lambda e: self.redraw())

    def redraw(self):
        ctx = self.ctx
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 40 or h < 40:
            return
        m = ctx.space("lg")
        wave = math.sin(self.phase * 2 * math.pi)
        draw_rounded_rect(self, m, m, w - m, h - m, ctx.scaled(RADIUS["md"]) * 2, fill="",
                          outline=blend(HOVER, ACCENT, 0.35 + 0.2 * wave), dash=(6, 4),
                          dashoffset=int(self.phase * 50) % 10)
        cx, cy = w / 2, h / 2 - ctx.scaled(30)
        self.draw_tray_icon(cx, cy, wave * ctx.scaled(4))
        self.create_text(cx, cy + ctx.scaled(46), text="Drop .pkg files or folders here",
                         font=ctx.fonts["title"], fill=TEXT)
        self.create_text(cx, cy + ctx.scaled(70), font=ctx.fonts["caption"], fill=MUTED,
                         width=w - 4 * m, justify="center",
                         text="or use Add files. Split games such as Game_0.pkg and "
                              "Game_1.pkg are grouped automatically.")

    def draw_tray_icon(self, cx, cy, offset):
        s, lw = self.ctx.scaled, self.ctx.scaled(3)
        self.create_line(cx, cy - s(22) + offset, cx, cy + s(4) + offset, width=lw,
                         fill=ACCENT_H, capstyle="round")
        self.create_line(cx - s(10), cy - s(6) + offset, cx, cy + s(4) + offset,
                         cx + s(10), cy - s(6) + offset, width=lw, fill=ACCENT_H,
                         capstyle="round", joinstyle="round")
        self.create_line(cx - s(20), cy + s(4), cx - s(20), cy + s(16),
                         cx + s(20), cy + s(16), cx + s(20), cy + s(4),
                         width=lw, fill=MUTED, capstyle="round", joinstyle="round")

    def advance(self):
        self.phase = (self.phase + 0.02) % 1
        self.redraw()

    def show(self):
        self.place(x=0, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(self)
        self.ticker.start()

    def hide(self):
        self.place_forget()
        self.ticker.stop()
