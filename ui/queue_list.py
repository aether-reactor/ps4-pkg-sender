import math
import os
import tkinter as tk
from tkinter import ttk

from core.ps4 import split_part_index
from core.transfer import (DONE, DOWNLOADING, FAILED, QUEUED, SENDING, WAITING, SpeedMeter,
                           can_move)
from ui.context import Ticker, draw_rounded_rect, format_size, truncate_to_width
from ui.theme import (ACCENT, ACCENT_H, BAD, CARD, ICONS, LINE, MUTED, OK, RADIUS, ROW_HOVER,
                      ROW_SEL, TEXT, WARN, blend)
from ui.widgets import DropZone, ProgressBar

STATE_LABEL = {
    QUEUED: "Queued",
    SENDING: "Sending to PS4...",
    WAITING: "Waiting for PS4",
    DOWNLOADING: "Downloading...",
    DONE: "Transferred",
    FAILED: "Failed",
}
STATE_COLOR = {QUEUED: MUTED, SENDING: WARN, WAITING: WARN,
               DOWNLOADING: ACCENT_H, DONE: OK, FAILED: BAD}
STATE_ICON = {QUEUED: "package", SENDING: "send", WAITING: "clock",
              DOWNLOADING: "download", DONE: "done", FAILED: "failed"}
BUSY_STATES = {SENDING, WAITING}
FINISHED_STATES = {DONE, FAILED}
MOVING_STATES = {SENDING, DOWNLOADING}


class Row:
    def __init__(self, queue, path, size):
        self.queue, self.ctx = queue, queue.ctx
        self.path, self.size = path, size
        self.title = os.path.basename(path)
        self.state, self.file_id = QUEUED, None
        self.selected = self.hovered = False
        self.speed = SpeedMeter()
        self.badge_colour = None
        self.badge_phase = self.badge_flash = 0.0
        self.background = blend(CARD, ACCENT, 0.3)
        self.build_layout()
        self.badge_ticker = Ticker(self.badge, 40, self.advance_badge)
        self.bind_events()
        self.show_state(QUEUED)
        self.repaint(0.8)

    def build_layout(self):
        ctx, parent = self.ctx, self.queue.inner
        self.frame = tk.Frame(parent, bg=CARD, padx=ctx.space("lg"), pady=ctx.space("md"))
        self.frame.pack(fill="x")
        self.divider = tk.Frame(parent, bg=LINE, height=1)
        self.divider.pack(fill="x", padx=ctx.space("lg"))
        self.badge = tk.Canvas(self.frame, width=ctx.scaled(36), height=ctx.scaled(36), bg=CARD,
                               highlightthickness=0)
        self.badge.pack(side="left", anchor="n", padx=(0, ctx.space("md")))
        body = tk.Frame(self.frame, bg=CARD)
        body.pack(side="left", fill="x", expand=True)
        self.top_line = tk.Frame(body, bg=CARD)
        self.top_line.pack(fill="x")
        self.status = tk.Label(self.top_line, text="", bg=CARD, font=ctx.fonts["caption"])
        self.status.pack(side="right")
        self.name = tk.Label(self.top_line, text=self.title, bg=CARD, fg=TEXT,
                             font=ctx.fonts["strong"], anchor="w")
        self.name.pack(side="left", fill="x", expand=True)
        details = tk.Label(body, text=self.details_text(), bg=CARD, fg=MUTED,
                           font=ctx.fonts["caption"], anchor="w")
        details.pack(fill="x")
        self.bar = ProgressBar(body, ctx, 4)
        self.bar.pack(fill="x", pady=(ctx.space("sm"), 0))
        self.widgets = [self.frame, self.badge, body, self.top_line, self.status, self.name,
                        details, self.bar]

    def details_text(self):
        part = split_part_index(self.path)
        return format_size(self.size) + (f" · part {part + 1}" if part is not None else "")

    def bind_events(self):
        self.top_line.bind("<Configure>", lambda e: self.fit_name())
        for w in self.widgets:
            w.bind("<Button-1>", lambda e: self.queue.click(self, e))
            w.bind("<Enter>", lambda e: self.on_enter())
            w.bind("<Leave>", lambda e: self.on_leave())

    def fit_name(self):
        room = self.top_line.winfo_width() - self.status.winfo_reqwidth() - self.ctx.space("md")
        if room > 0:
            self.name.config(text=truncate_to_width(self.ctx.fonts["strong"], self.title, room))

    def draw_badge(self):
        ctx, c, colour = self.ctx, self.badge, self.badge_colour
        s = ctx.scaled(36)
        c.delete("all")
        draw_rounded_rect(c, 0, 0, s - 1, s - 1, ctx.scaled(RADIUS["md"]),
                          fill=blend(CARD, colour, 0.18 + 0.4 * self.badge_flash),
                          outline=blend(CARD, colour, 0.35))
        wave = math.sin(self.badge_phase * 2 * math.pi) * ctx.scaled(2)
        dx, dy = (wave, 0) if self.state == SENDING else (0, wave)
        if ctx.icons:
            c.create_text(s / 2 + dx, s / 2 + dy, text=ICONS[STATE_ICON[self.state]],
                          font=ctx.icons[13], fill=colour)
        else:
            d = ctx.scaled(4)
            c.create_oval(s / 2 - d, s / 2 - d, s / 2 + d, s / 2 + d, fill=colour, outline="")

    def set_state(self, state, text=None, fraction=0.0):
        if not can_move(self.state, state):
            raise ValueError(f"{self.title}: cannot go from {self.state} to {state}")
        self.show_state(state, text, fraction)

    def show_state(self, state, text=None, fraction=0.0):
        self.state = state
        colour = STATE_COLOR[state]
        busy = state in BUSY_STATES
        self.bar.set_busy(busy, colour)
        if not busy:
            self.bar.set_value(1.0 if state in FINISHED_STATES else fraction, colour)
        self.bar.set_shimmer(state == DOWNLOADING)
        if state in MOVING_STATES:
            self.badge_ticker.start()
        else:
            self.badge_ticker.stop()
            self.badge_phase = 0.0
        self.status.config(text=text or STATE_LABEL[state], fg=colour)
        self.fit_name()
        self.animate_badge(colour)
        if state == DONE:
            self.flash_badge()

    def advance_badge(self):
        self.badge_phase = (self.badge_phase + 0.04) % 1
        self.draw_badge()

    def flash_badge(self):
        def step(t):
            self.badge_flash = 1 - t
            self.draw_badge()
        self.ctx.animate((id(self), "flash"), 0.6, step)

    def animate_badge(self, colour):
        start = self.badge_colour or colour
        if start == colour:
            self.badge_colour = colour
            self.draw_badge()
            return

        def apply(c):
            self.badge_colour = c
            self.draw_badge()
        self.ctx.fade((id(self), "badge"), start, colour, 0.3, apply)

    def repaint(self, duration=0.12):
        goal = ROW_SEL if self.selected else ROW_HOVER if self.hovered else CARD

        def apply(c):
            self.background = c
            for w in self.widgets:
                w.config(bg=c)
        self.ctx.fade((id(self), "bg"), self.background, goal, duration, apply)

    def set_selected(self, value):
        if self.selected != value:
            self.selected = value
            self.repaint()

    def on_enter(self):
        if not self.hovered:
            self.hovered = True
            self.repaint()

    def on_leave(self):
        root = self.ctx.root
        x, y = root.winfo_pointerxy()
        under = str(root.tk.call("winfo", "containing", x, y))
        path = str(self.frame)
        if under != path and not under.startswith(path + "."):
            self.hovered = False
            self.repaint()

    def destroy(self):
        self.ctx.cancel_owner(id(self))
        self.badge_ticker.stop()
        self.bar.set_busy(False)
        self.bar.set_shimmer(False)
        self.divider.destroy()
        frame, h = self.frame, self.frame.winfo_height()
        frame.pack_propagate(False)
        frame.config(height=h)
        self.ctx.animate((id(self), "out"), 0.2,
                         lambda t: frame.config(height=max(1, int(h * (1 - t)))), frame.destroy)


class Queue(tk.Frame):
    def __init__(self, parent, ctx, notify_change):
        super().__init__(parent, bg=CARD)
        self.ctx, self.notify_change = ctx, notify_change
        self.rows, self.anchor_row = [], None
        self.canvas = tk.Canvas(self, bg=CARD, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=CARD)
        self.window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.update_scrollbar())
        self.canvas.bind("<Configure>", self.on_resize)
        self.canvas.bind("<Button-1>", lambda e: self.select_all(False))
        ctx.root.bind_all("<MouseWheel>", self.on_wheel)
        self.drop_zone = DropZone(self, ctx)
        self.update_empty_state()

    def on_resize(self, event):
        self.canvas.itemconfig(self.window_id, width=event.width)
        self.update_scrollbar()

    def update_scrollbar(self):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        overflows = self.inner.winfo_reqheight() > self.canvas.winfo_height()
        if overflows and not self.scrollbar.winfo_manager():
            self.scrollbar.pack(side="right", fill="y", before=self.canvas)
        elif not overflows and self.scrollbar.winfo_manager():
            self.scrollbar.pack_forget()
            self.canvas.yview_moveto(0)

    def on_wheel(self, event):
        if self.inner.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def selected(self):
        return [r for r in self.rows if r.selected]

    def rows_in(self, states, selected_only=False):
        return [r for r in self.rows
                if r.state in states and (r.selected or not selected_only)]

    def click(self, row, event):
        ctrl, shift = event.state & 0x4, event.state & 0x1
        if shift and self.anchor_row in self.rows:
            a, b = self.rows.index(self.anchor_row), self.rows.index(row)
            lo, hi = min(a, b), max(a, b)
            for n, r in enumerate(self.rows):
                r.set_selected(lo <= n <= hi)
        elif ctrl:
            row.set_selected(not row.selected)
            self.anchor_row = row
        else:
            for r in self.rows:
                r.set_selected(r is row)
            self.anchor_row = row
        self.notify_change()

    def select_all(self, value):
        for r in self.rows:
            r.set_selected(value)
        self.notify_change()

    def collect_pkg_files(self, paths):
        for p in paths:
            p = os.path.abspath(p)
            if os.path.isdir(p):
                self.collect_pkg_files(sorted(os.path.join(p, n) for n in os.listdir(p)))
                continue
            if not p.lower().endswith(".pkg") or any(r.path == p for r in self.rows):
                continue
            try:
                size = os.path.getsize(p)
            except OSError:
                continue
            self.rows.append(Row(self, p, size))

    def add(self, paths):
        before = len(self.rows)
        self.collect_pkg_files(paths)
        self.update_empty_state()
        self.notify_change()
        return len(self.rows) - before

    def remove(self, rows):
        for r in rows:
            self.rows.remove(r)
            r.destroy()
        self.update_empty_state()
        self.notify_change()

    def update_empty_state(self):
        if self.rows:
            self.drop_zone.hide()
        else:
            self.drop_zone.show()
