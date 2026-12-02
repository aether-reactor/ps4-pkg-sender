import ftplib
import os
import threading
import time
import tkinter as tk
import urllib.error
from tkinter import filedialog, ttk

from core.config import CONFIG_PATH, load_config, save_config
from core.ps4 import (GOLDHEN_FTP_PORT, GOLDHEN_PKG_DIR, group_split_parts, is_reachable,
                      local_ip_for, send_install, send_to_goldhen_folder)
from core.server import PkgServer
from core.transfer import (DONE, DOWNLOADING, FAILED, IN_FLIGHT, PENDING, REMOVABLE, SENDABLE,
                           SENDING, SERVED, WAITING)
from ui import fonts, winapi
from ui.context import UiContext, format_size, format_time_left
from ui.queue_list import Queue
from ui.support import SupportWindow
from ui.theme import (ACCENT, ACCENT_H, BAD, BG, CARD, CARD2, EDGE, FAINT, HOVER, LINE, MUTED,
                      OK, TEXT, WARN)
from ui.widgets import Button, Field, Popup, ProgressBar, StatusPill

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
ICON_PATH = os.path.join(ASSETS_DIR, "icon.ico")
INSTALLER_PKG_PATH = os.path.join(ASSETS_DIR, "PS4 PKG Installer.pkg")
COMPACT_WIDTH = 900
POLL_MS = 500
PING_SECONDS = 4
DROP_CHECK_MS = 120
CAPACITY_POLL_S = 0.25


def is_valid_host(v):
    return bool(v.strip()) and " " not in v.strip()


def is_valid_port(v, lowest=1):
    try:
        return lowest <= int(v) <= 65535
    except ValueError:
        return False


def is_valid_delay(v):
    try:
        return float(v) >= 0
    except ValueError:
        return False


def is_valid_concurrency(v):
    try:
        return int(v) >= 1
    except ValueError:
        return False


class App:
    def __init__(self):
        fonts.load_bundled(ASSETS_DIR)
        winapi.prepare_process()
        self.first_run = not os.path.exists(CONFIG_PATH)
        self.config = load_config()
        self.root = tk.Tk()
        self.ctx = UiContext(self.root)
        self.server = None
        self.drop_target = None
        self.popups = {}
        self.fields = []
        self.log = None
        self.log_lines = []
        self.unread = 0
        self.compact = False
        self.setup_window()
        self.build()
        self.bind_keys()

    def setup_window(self):
        root, ctx = self.root, self.ctx
        root.title("PS4 PKG Sender")
        try:
            root.iconbitmap(default=ICON_PATH)
        except tk.TclError:
            pass
        root.geometry(f"{ctx.scaled(980)}x{ctx.scaled(740)}")
        root.minsize(ctx.scaled(720), ctx.scaled(560))
        root.configure(bg=BG)
        winapi.style_title_bar(root, BG)
        style = ttk.Style(root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Vertical.TScrollbar", background=CARD2, troughcolor=CARD,
                        bordercolor=CARD, arrowcolor=MUTED, lightcolor=CARD2,
                        darkcolor=CARD2, relief="flat")
        style.map("Vertical.TScrollbar", background=[("active", HOVER)])

    def build(self):
        root, ctx = self.root, self.ctx
        self.host_var = tk.StringVar(value=str(self.config["ps4_host"]))
        self.port_var = tk.StringVar(value=str(self.config["ps4_port"]))
        self.server_port_var = tk.StringVar(value=str(self.config["server_port"]))
        self.delay_var = tk.StringVar(value=str(self.config["delay"]))
        self.concurrency_var = tk.StringVar(value=str(self.config["max_concurrent"]))
        self.setting_fields = (
            ("PS4 IP address", self.host_var, 18, is_valid_host),
            ("Installer port", self.port_var, 8, is_valid_port),
            ("PC server port", self.server_port_var, 8, lambda v: is_valid_port(v, 0)),
            ("Delay between sends (s)", self.delay_var, 8, is_valid_delay),
            ("Max concurrent transfers", self.concurrency_var, 8, is_valid_concurrency))
        self.queue_meta_var = tk.StringVar()
        self.summary_var = tk.StringVar()
        self.build_header()
        self.footer = tk.Frame(root, bg=BG)
        self.footer.pack(side="bottom", fill="x", padx=ctx.space("xl"),
                         pady=(ctx.space("lg"), ctx.space("xl")))
        self.build_queue()
        self.build_footer()
        self.build_header_controls()

    def build_header(self):
        ctx = self.ctx
        self.header = tk.Frame(self.root, bg=BG)
        self.header.pack(side="top", fill="x", padx=ctx.space("xl"),
                         pady=(ctx.space("xl"), ctx.space("lg")))
        brand = tk.Frame(self.header, bg=BG)
        brand.pack(side="left")
        title = tk.Frame(brand, bg=BG)
        title.pack(anchor="w")
        tk.Label(title, text="PS4", bg=BG, fg=ACCENT_H, font=ctx.fonts["display"]).pack(
            side="left")
        tk.Label(title, text="PKG Sender", bg=BG, fg=TEXT, font=ctx.fonts["display"]).pack(
            side="left", padx=(ctx.scaled(6), 0))
        tk.Label(brand, text="Send .pkg files to your PS4 over the local network",
                 bg=BG, fg=MUTED, font=ctx.fonts["body"]).pack(anchor="w")

    def build_header_controls(self):
        ctx = self.ctx
        self.status_pill = StatusPill(self.header, ctx, self.open_settings,
                                      "Connection settings")
        self.settings_btn = Button(self.header, ctx, None, self.open_settings, "ghost",
                                   "settings", "Connection settings", tone=WARN)
        self.log_btn = Button(self.header, ctx, None, self.open_log, "ghost", "log",
                              "Activity log  (Ctrl+L)", tone=ACCENT_H)
        self.goldhen_btn = Button(self.header, ctx, None, self.open_goldhen, "ghost", "goldhen",
                                  "Install via GoldHEN", tone=OK)
        self.donate_btn = Button(self.header, ctx, None, self.open_support, "ghost", "donate",
                                 "Support the project", tone=BAD)
        self.donate_btn.pack(side="right")
        self.settings_btn.pack(side="right", padx=(0, ctx.space("xs")))
        self.log_btn.pack(side="right", padx=(0, ctx.space("xs")))
        self.goldhen_btn.pack(side="right", padx=(0, ctx.space("xs")))
        self.status_pill.pack(side="right", padx=(0, ctx.space("md")))

    def open_popup(self, name, create):
        popup = self.popups.get(name)
        if popup and popup.winfo_exists():
            popup.lift()
            popup.focus_set()
            return
        self.popups[name] = create()

    def open_settings(self):
        self.open_popup("settings", self.build_settings_window)

    def build_settings_window(self):
        ctx = self.ctx
        popup = Popup(self.root, ctx, "Connection settings", self.on_settings_closed)
        tk.Label(popup.body, text="Connection", bg=BG, fg=TEXT,
                 font=ctx.fonts["display"]).pack(anchor="w")
        tk.Label(popup.body, text="Remote Package Installer must be running on the PS4",
                 bg=BG, fg=MUTED, font=ctx.fonts["body"]).pack(anchor="w")
        card = tk.Frame(popup.body, bg=CARD, padx=ctx.space("lg"), pady=ctx.space("lg"),
                        highlightthickness=1, highlightbackground=EDGE)
        card.pack(fill="x", pady=(ctx.space("lg"), 0))
        self.fields = []
        for n, (label, var, width, validator) in enumerate(self.setting_fields):
            field = Field(card, ctx, label, var, width, validator)
            field.grid(row=n // 2, column=n % 2, sticky="we",
                       padx=(0 if n % 2 == 0 else ctx.space("lg"), 0),
                       pady=(0 if n < 2 else ctx.space("md"), 0))
            self.fields.append(field)
        Button(popup.body, ctx, "Done", popup.close, "primary", "done").pack(
            anchor="e", pady=(ctx.space("lg"), 0))
        self.settings_btn.restyle(active=True)
        popup.present()
        return popup

    def on_settings_closed(self):
        self.settings_btn.restyle(active=False)
        self.fields = []
        if self.settings_valid():
            self.save_settings()

    def open_log(self):
        self.open_popup("log", self.build_log_window)

    def build_log_window(self):
        ctx = self.ctx
        popup = Popup(self.root, ctx, "Activity log", self.on_log_closed, resizable=True)
        self.log = tk.Text(popup.body, width=90, height=18, bg=CARD, fg=MUTED, relief="flat",
                           font=ctx.fonts["mono"], padx=ctx.space("md"), pady=ctx.space("sm"),
                           highlightthickness=1, highlightbackground=EDGE, wrap="word")
        self.log.pack(fill="both", expand=True)
        self.log.insert("end", "".join(self.log_lines))
        self.log.config(state="disabled")
        self.log.see("end")
        self.unread = 0
        self.log_btn.restyle(badge=0, active=True)
        self.set_show_log(True)
        popup.present()
        return popup

    def on_log_closed(self):
        self.log = None
        self.log_btn.restyle(active=False)
        self.set_show_log(False)

    def open_goldhen(self):
        self.open_popup("goldhen", self.build_goldhen_window)

    def build_goldhen_window(self):
        ctx = self.ctx
        popup = Popup(self.root, ctx, "Install via GoldHEN", self.on_goldhen_closed)
        tk.Label(popup.body, text="Install via GoldHEN", bg=BG, fg=TEXT,
                 font=ctx.fonts["display"]).pack(anchor="w")
        tk.Label(popup.body, text="Copies a package straight into GoldHEN's own package "
                 "folder over FTP - no PS4 PKG Installer app needed on the console.", bg=BG,
                 fg=MUTED, font=ctx.fonts["body"], wraplength=ctx.scaled(420),
                 justify="left").pack(anchor="w", pady=(ctx.space("xs"), 0))

        host = self.host_var.get().strip() or "?"
        tk.Label(popup.body, text=f"FTP  ·  {host}:{GOLDHEN_FTP_PORT}  ·  anonymous login  ·  "
                 f"{GOLDHEN_PKG_DIR}", bg=BG, fg=FAINT, font=ctx.fonts["caption"]).pack(
            anchor="w", pady=(ctx.space("sm"), 0))

        self.build_installer_section(popup.body)

        tk.Frame(popup.body, bg=LINE, height=1).pack(fill="x",
                                                      pady=(ctx.space("lg"), ctx.space("lg")))
        tk.Label(popup.body, text="On the PS4, once a transfer finishes", bg=BG, fg=TEXT,
                 font=ctx.fonts["title"]).pack(anchor="w")
        guide = ("1.  Settings -> Debug Settings -> Package Installer\n"
                 "2.  Package Source: Hdd [hdd:/data/pkg/]\n"
                 "3.  Select the package and press X to install\n"
                 "4.  Once it's done, press the PS button to return home")
        tk.Label(popup.body, text=guide, bg=BG, fg=MUTED, font=ctx.fonts["body"], justify="left",
                 anchor="w").pack(anchor="w", pady=(ctx.space("sm"), 0))

        self.goldhen_btn.restyle(active=True)
        popup.present()
        return popup

    def build_installer_section(self, parent):
        ctx = self.ctx
        card = tk.Frame(parent, bg=CARD, padx=ctx.space("lg"), pady=ctx.space("lg"),
                        highlightthickness=1, highlightbackground=EDGE)
        card.pack(fill="x", pady=(ctx.space("lg"), 0))
        tk.Label(card, text="PS4 PKG Installer", bg=CARD, fg=TEXT, font=ctx.fonts["strong"],
                 anchor="w").pack(anchor="w")
        tk.Label(card, text="Needed once, so Sender's regular Send buttons work on this console",
                 bg=CARD, fg=MUTED, font=ctx.fonts["caption"], anchor="w").pack(anchor="w")
        self.installer_status_var = tk.StringVar(value="Ready")
        tk.Label(card, textvariable=self.installer_status_var, bg=CARD, fg=MUTED,
                 font=ctx.fonts["caption"], wraplength=ctx.scaled(420), justify="left").pack(
            anchor="w", pady=(ctx.space("sm"), 0))
        self.installer_bar = ProgressBar(card, ctx, 4)
        self.installer_bar.pack(fill="x", pady=(ctx.space("xs"), 0))
        self.installer_send_btn = Button(card, ctx, "Install PS4 PKG Installer",
                                         self.send_installer_to_goldhen, "primary", "send")
        self.installer_send_btn.pack(anchor="e", pady=(ctx.space("md"), 0))

    def on_goldhen_closed(self):
        self.goldhen_btn.restyle(active=False)

    def send_installer_to_goldhen(self):
        self.start_goldhen_send([INSTALLER_PKG_PATH], self.installer_send_btn,
                                self.installer_status_var, self.installer_bar)

    def start_goldhen_send(self, paths, button, status_var, bar):
        host = self.host_var.get().strip()
        if not paths or not is_valid_host(host):
            status_var.set("Set a valid PS4 IP address in Connection settings first")
            return
        button.restyle(enabled=False)
        bar.set_busy(True, ACCENT)
        status_var.set(f"Connecting to {host}:{GOLDHEN_FTP_PORT}...")
        threading.Thread(target=self.run_goldhen_send, args=(host, paths, button, status_var, bar),
                         daemon=True).start()

    def run_goldhen_send(self, host, paths, button, status_var, bar):
        def progress(name, sent, total):
            self.run_on_ui_thread(status_var.set, f"Sending {name}  ·  {format_size(sent)} of "
                                                  f"{format_size(total)}")
        try:
            send_to_goldhen_folder(host, paths, progress_cb=progress)
        except ftplib.all_errors + (OSError,) as e:
            self.run_on_ui_thread(self.goldhen_send_done, False, str(e), button, status_var, bar)
        else:
            self.run_on_ui_thread(self.goldhen_send_done, True, None, button, status_var, bar)

    def goldhen_send_done(self, success, error, button, status_var, bar):
        if success:
            self.log_message("Sent package(s) to GoldHEN install folder", notify=False)
        else:
            self.log_message(f"GoldHEN send failed: {error}")
        if not button.winfo_exists():
            return
        bar.set_busy(False)
        bar.set_value(1.0 if success else 0.0, OK if success else BAD)
        status_var.set("Sent. Open Package Installer on the PS4 to install it." if success
                       else f"Failed: {error}")
        button.restyle(enabled=True)

    def set_show_log(self, value):
        self.config["show_log"] = value
        save_config(self.config)

    def toggle_log(self):
        popup = self.popups.get("log")
        if popup and popup.winfo_exists():
            popup.close()
        else:
            self.open_log()

    def build_queue(self):
        ctx = self.ctx
        self.queue_card = tk.Frame(self.root, bg=CARD, highlightthickness=1,
                                   highlightbackground=EDGE)
        self.queue_card.pack(side="top", fill="both", expand=True, padx=ctx.space("xl"))
        tk.Frame(self.queue_card, bg=ACCENT, height=ctx.scaled(2)).pack(fill="x")
        head = tk.Frame(self.queue_card, bg=CARD, padx=ctx.space("lg"), pady=ctx.space("md"))
        head.pack(fill="x")
        tk.Label(head, text="Queue", bg=CARD, fg=TEXT, font=ctx.fonts["title"]).pack(side="left")
        tk.Label(head, textvariable=self.queue_meta_var, bg=CARD, fg=MUTED,
                 font=ctx.fonts["caption"]).pack(side="left", padx=(ctx.space("sm"), 0),
                                                 pady=(ctx.scaled(3), 0))
        self.add_files_btn = Button(head, ctx, "Add files", self.add_files, icon="add",
                                    tone=ACCENT_H)
        self.add_folder_btn = Button(head, ctx, "Add folder", self.add_folder, icon="folder",
                                     tone=WARN)
        self.clear_btn = Button(head, ctx, "Clear completed", self.clear_completed, "ghost",
                                "clear", tone=OK)
        self.remove_btn = Button(head, ctx, "Remove", self.remove_selected, "ghost", "remove",
                                 tone=BAD)
        self.add_files_btn.pack(side="right")
        self.add_folder_btn.pack(side="right", padx=(0, ctx.space("sm")))
        tk.Frame(head, bg=LINE, width=1, height=ctx.scaled(20)).pack(side="right",
                                                                     padx=ctx.space("md"))
        self.clear_btn.pack(side="right")
        self.remove_btn.pack(side="right", padx=(0, ctx.space("xs")))
        tk.Frame(self.queue_card, bg=LINE, height=1).pack(fill="x")
        self.queue = Queue(self.queue_card, ctx, self.refresh_status)
        self.queue.pack(fill="both", expand=True)

    def build_footer(self):
        ctx = self.ctx
        self.total_bar = ProgressBar(self.footer, ctx, 6)
        self.total_bar.pack(fill="x")
        row = tk.Frame(self.footer, bg=BG)
        row.pack(fill="x", pady=(ctx.space("md"), 0))
        tk.Label(row, textvariable=self.summary_var, bg=BG, fg=MUTED,
                 font=ctx.fonts["caption"], anchor="w").pack(side="left")
        self.send_all_btn = Button(row, ctx, "Send all", lambda: self.send(False, False),
                                   "primary", "send")
        self.send_selected_btn = Button(row, ctx, "Send selected",
                                        lambda: self.send(True, False), tone=ACCENT_H)
        self.send_as_game_btn = Button(row, ctx, "Send selected as one game",
                                       lambda: self.send(True, True), icon="group",
                                       tone=ACCENT_H)
        self.send_all_btn.pack(side="right")
        self.send_selected_btn.pack(side="right", padx=(0, ctx.space("sm")))
        self.send_as_game_btn.pack(side="right", padx=(0, ctx.space("sm")))
        tk.Label(self.footer, text="Created by xVoyager", bg=BG, fg=FAINT,
                 font=ctx.fonts["caption"]).pack(anchor="w", pady=(ctx.space("sm"), 0))
        self.compact_buttons = (self.remove_btn, self.clear_btn, self.add_folder_btn,
                                self.send_as_game_btn)

    def bind_keys(self):
        root = self.root

        def outside_entry(fn):
            def handler(event):
                if not isinstance(event.widget, tk.Entry):
                    fn()
            return handler

        root.bind("<Configure>", self.on_resize, add="+")
        root.bind("<Delete>", outside_entry(self.remove_selected))
        root.bind("<Control-a>", outside_entry(lambda: self.queue.select_all(True)))
        root.bind("<Escape>", outside_entry(lambda: self.queue.select_all(False)))
        root.bind("<Control-o>", lambda e: self.add_files())
        root.bind("<Control-l>", lambda e: self.toggle_log())

    def run_on_ui_thread(self, fn, *args):
        self.root.after(0, lambda: fn(*args))

    def log_message(self, msg, notify=True):
        def write():
            line = time.strftime("%H:%M:%S  ") + msg + "\n"
            self.log_lines.append(line)
            if self.log is not None:
                self.log.config(state="normal")
                self.log.insert("end", line)
                self.log.see("end")
                self.log.config(state="disabled")
            elif notify:
                self.unread += 1
                self.log_btn.restyle(badge=self.unread)
        self.run_on_ui_thread(write)

    def open_support(self):
        self.open_popup("support", lambda: SupportWindow(self.root, self.ctx, self.log_message))

    def on_resize(self, event):
        if event.widget is not self.root:
            return
        compact = event.width < self.ctx.scaled(COMPACT_WIDTH)
        if compact != self.compact:
            self.compact = compact
            for b in self.compact_buttons:
                b.restyle(compact=compact)

    def flash_queue_card(self):
        self.ctx.fade(("queue", "flash"), ACCENT, EDGE, 0.7,
                      lambda c: self.queue_card.config(highlightbackground=c))

    def add_paths(self, paths):
        added = self.queue.add(paths)
        if added:
            self.log_message(f"Added {added} file(s)", notify=False)
        elif paths:
            self.log_message("No new .pkg files found in what was added")

    def on_drop(self, paths):
        self.flash_queue_card()
        self.add_paths(paths)

    def add_files(self):
        self.add_paths(filedialog.askopenfilenames(filetypes=[("PKG files", "*.pkg")]))

    def add_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.add_paths([folder])

    def remove_selected(self):
        self.queue.remove(self.queue.rows_in(REMOVABLE, selected_only=True))

    def clear_completed(self):
        self.queue.remove(self.queue.rows_in({DONE}))

    def settings_valid(self):
        for field in self.fields:
            field.is_valid()
        return all(validator(var.get()) for _, var, _, validator in self.setting_fields)

    def save_settings(self):
        settings = {"ps4_host": self.host_var.get().strip(), "ps4_port": int(self.port_var.get()),
                    "server_port": int(self.server_port_var.get()),
                    "delay": float(self.delay_var.get()),
                    "max_concurrent": int(self.concurrency_var.get())}
        self.config.update(settings)
        save_config(self.config)
        return settings

    def start_server(self, port):
        if self.server is None:
            try:
                self.server = PkgServer(port)
            except OSError as e:
                self.log_message(f"Could not start file server on port {port}: {e}")
                return None
            self.server.start()
            self.log_message(f"File server listening on port {self.server.port}", notify=False)
        elif port and port != self.server.port:
            self.log_message(f"File server is already running on port {self.server.port}. "
                             f"Restart the app to use port {port}.")
        return self.server

    def rows_to_send(self, selected_only):
        if selected_only:
            return self.queue.rows_in(SENDABLE, selected_only=True)
        return self.queue.rows_in(PENDING)

    def send(self, selected_only, as_one_game):
        rows = self.rows_to_send(selected_only)
        if not rows:
            return
        if not self.settings_valid():
            self.open_settings()
            self.log_message("Fix the highlighted connection settings, then send again")
            return
        settings = self.save_settings()
        for row in rows:
            row.speed.reset()
            row.set_state(SENDING)
        server = self.start_server(settings["server_port"])
        if server is None:
            for row in rows:
                row.set_state(FAILED)
        else:
            by_path = {r.path: r for r in rows}
            groups = [rows] if as_one_game else [
                [by_path[p] for p in g] for g in group_split_parts(list(by_path))]
            threading.Thread(target=self.send_groups, args=(server, groups, settings),
                             daemon=True).start()
        self.refresh_status()

    def send_groups(self, server, groups, settings):
        pc_ip = local_ip_for(settings["ps4_host"])
        for n, group in enumerate(groups, 1):
            self.wait_for_capacity(settings["max_concurrent"])
            self.send_group(server, pc_ip, group, f"[{n}/{len(groups)}]", settings)
            time.sleep(max(settings["delay"], 0))
        self.log_message("All tasks sent. Keep this window open until the PS4 finishes "
                         "downloading.", notify=False)

    def wait_for_capacity(self, max_concurrent):
        while len(self.queue.rows_in(IN_FLIGHT)) >= max_concurrent:
            time.sleep(CAPACITY_POLL_S)

    def send_group(self, server, pc_ip, group, counter, settings):
        name = os.path.basename(group[0].path)
        urls = []
        for row in group:
            row.file_id, url = server.publish(row.path, pc_ip)
            server.registry.reset_count(row.file_id)
            urls.append(url)
        try:
            reply = send_install(settings["ps4_host"], settings["ps4_port"], urls)
        except (urllib.error.URLError, OSError, ValueError) as e:
            self.set_states_later(group, FAILED)
            self.log_message(f"{counter} FAILED {name}: {e}")
            return
        self.set_states_later(group, WAITING)
        extra = f" (+{len(group) - 1} parts)" if len(group) > 1 else ""
        self.log_message(f"{counter} sent {name}{extra} -> {reply.strip()[:100]}", notify=False)

    def set_states_later(self, rows, state):
        for row in rows:
            self.run_on_ui_thread(row.set_state, state)

    def refresh_status(self):
        self.update_queue_meta()
        self.update_controls()
        self.update_summary()

    def update_queue_meta(self):
        rows, selected = self.queue.rows, self.queue.selected()
        if not rows:
            self.queue_meta_var.set("Empty")
            return
        meta = (f"{len(rows)} file{'' if len(rows) == 1 else 's'} · "
                f"{format_size(sum(r.size for r in rows))}")
        self.queue_meta_var.set(meta + (f" · {len(selected)} selected" if selected else ""))

    def update_controls(self):
        sendable = self.rows_to_send(selected_only=True)
        self.remove_btn.restyle(enabled=bool(self.queue.rows_in(REMOVABLE, selected_only=True)))
        self.clear_btn.restyle(enabled=bool(self.queue.rows_in({DONE})))
        self.send_as_game_btn.restyle(enabled=len(sendable) > 1)
        self.send_selected_btn.restyle(enabled=bool(sendable))
        self.send_all_btn.restyle(enabled=bool(self.rows_to_send(selected_only=False)))

    def update_summary(self):
        served = [r for r in self.queue.rows_in(SERVED) if r.file_id is not None]
        if not self.queue.rows or not served:
            self.summary_var.set("Ready to send" if self.queue.rows
                                 else "Add .pkg files to get started")
            self.total_bar.set_value(0, ACCENT)
            self.total_bar.set_shimmer(False)
            return
        sent = sum(min(self.server.registry.bytes_sent(r.file_id), r.size) for r in served)
        total = sum(r.size for r in served) or 1
        done = len([r for r in served if r.state == DONE])
        self.total_bar.set_value(sent / total, OK if done == len(served) else ACCENT)
        self.total_bar.set_shimmer(done < len(served))
        self.summary_var.set(f"{done} of {len(served)} transferred · "
                             f"{format_size(sent)} of {format_size(total)}")

    def poll_progress(self):
        if self.server is not None:
            now = time.time()
            for row in self.queue.rows_in(IN_FLIGHT):
                self.update_row_progress(row, self.server.registry.bytes_sent(row.file_id), now)
            self.refresh_status()
        self.root.after(POLL_MS, self.poll_progress)

    def update_row_progress(self, row, sent, now):
        rate = row.speed.update(sent, now)
        if sent >= row.size > 0:
            row.set_state(DONE)
        elif sent > 0:
            fraction = sent / max(row.size, 1)
            text = f"{fraction:.0%}"
            if rate > 1024:
                text += (f"  ·  {format_size(rate)}/s  ·  "
                         f"{format_time_left((row.size - sent) / rate)}")
            row.set_state(DOWNLOADING, text, fraction)

    def watch_ps4(self):
        while True:
            try:
                host, port = self.host_var.get().strip(), int(self.port_var.get())
                reachable = is_reachable(host, port)
            except ValueError:
                host, reachable = "?", False
            self.run_on_ui_thread(self.status_pill.set_reachable, reachable, host)
            time.sleep(PING_SECONDS)

    def drain_drops(self):
        while self.drop_target["pending"]:
            self.on_drop(self.drop_target["pending"].pop(0))
        self.root.after(DROP_CHECK_MS, self.drain_drops)

    def start(self):
        self.root.update_idletasks()
        self.drop_target = winapi.enable_file_drop(self.root)
        if self.drop_target:
            self.drain_drops()
        self.refresh_status()
        if self.config["show_log"]:
            self.open_log()
        if self.first_run or not self.settings_valid():
            self.open_settings()
        self.log_message("Ready. Drag .pkg files or folders onto the window, or use Add files."
                         if self.drop_target else
                         "Ready. Use Add files or Add folder to build the queue.", notify=False)
        threading.Thread(target=self.watch_ps4, daemon=True).start()
        self.root.after(POLL_MS, self.poll_progress)
        self.root.mainloop()


def run():
    App().start()
