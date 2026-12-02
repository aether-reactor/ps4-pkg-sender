import os
import tkinter as tk

from ui.theme import ACCENT_H, BG, CARD, LINE, MUTED, OK, TEXT, WARN, WHITE, blend
from ui.widgets import Button, Popup

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
COPIED_MS = 1500
QR_ZOOM = 5
QR_MODULES = 41
DONATE_ADDRESSES = (
    ("Bitcoin", "Bitcoin network", "bc1p634prcx38r25df4jnyvjn7fxt72vv46m70l4qad2rdrn5r2agllqdsz3k3"),
    ("Ethereum", "Ethereum network", "0x6c2082e62536d35d07247A8C6CD3b3c5730b4079"),
    ("Solana", "Solana network", "2Uzn99Nf4GxLrfGpPzcWwh17KL5aSq4FQTmbjX3Ak4gX"),
)
COIN_TONE = {"Bitcoin": WARN, "Ethereum": ACCENT_H, "Solana": OK}


class SupportWindow(Popup):
    def __init__(self, root, ctx, log_message):
        super().__init__(root, ctx, "Support PS4 PKG Sender")
        self.log_message = log_message
        self.qr_images = []
        self.build()
        self.present()

    def build(self):
        ctx, body = self.ctx, self.body
        tk.Label(body, text="Support the project", bg=BG, fg=TEXT,
                 font=ctx.fonts["display"]).pack(anchor="w")
        tk.Label(body, text="Send only on the network shown under each code. "
                            "Crypto transfers cannot be reversed.",
                 bg=BG, fg=MUTED, font=ctx.fonts["body"]).pack(anchor="w")
        cards = tk.Frame(body, bg=BG)
        cards.pack(pady=(ctx.space("lg"), 0))
        for n, (coin, network, address) in enumerate(DONATE_ADDRESSES):
            self.build_card(cards, coin, network, address).pack(
                side="left", fill="y", padx=(0 if n == 0 else ctx.space("lg"), 0))

    def build_card(self, parent, coin, network, address):
        ctx, tone = self.ctx, COIN_TONE[coin]
        outer = tk.Frame(parent, bg=CARD, highlightthickness=1,
                         highlightbackground=blend(LINE, tone, 0.4))
        tk.Frame(outer, bg=tone, height=ctx.scaled(3)).pack(fill="x")
        card = tk.Frame(outer, bg=CARD, padx=ctx.space("lg"), pady=ctx.space("lg"))
        card.pack(fill="both", expand=True)
        tk.Label(card, text=coin, bg=CARD, fg=tone, font=ctx.fonts["title"]).pack(anchor="w")
        tk.Label(card, text=network, bg=CARD, fg=MUTED,
                 font=ctx.fonts["caption"]).pack(anchor="w")
        image = tk.PhotoImage(file=os.path.join(ASSETS_DIR, f"qr_{coin.lower()}.png"))
        zoom = ctx.scaled(QR_ZOOM)
        image = image.zoom(zoom)
        self.qr_images.append(image)
        side = QR_MODULES * zoom
        tile = tk.Canvas(card, width=side, height=side, bg=WHITE, highlightthickness=0)
        tile.create_image(side / 2, side / 2, image=image)
        tile.pack(pady=(ctx.space("md"), ctx.space("md")))
        tk.Label(card, text=address, bg=CARD, fg=TEXT, font=ctx.fonts["mono"],
                 wraplength=side, justify="center").pack(fill="x")
        copy_btn = Button(card, ctx, "Copy address", None, icon="copy", tone=tone)
        copy_btn.command = lambda: self.copy_address(copy_btn, coin, address)
        copy_btn.pack(side="bottom", pady=(ctx.space("md"), 0))
        return outer

    def copy_address(self, button, coin, address):
        self.clipboard_clear()
        self.clipboard_append(address)
        button.restyle(text="Copied")
        self.after(COPIED_MS,
                   lambda: button.winfo_exists() and button.restyle(text="Copy address"))
        self.log_message(f"Copied {coin} address", notify=False)
