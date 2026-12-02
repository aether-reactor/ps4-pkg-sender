import os
import sys

import PyInstaller.__main__

ROOT = os.path.dirname(os.path.abspath(__file__))
BUNDLED_ASSETS = ("icon.ico", "qr_bitcoin.png", "qr_ethereum.png", "qr_solana.png",
                  "PS4 PKG Installer.pkg")
BUNDLED_FONTS = ("Inter.ttf", "Inter-OFL.txt", "JetBrainsMono.ttf", "JetBrainsMono-OFL.txt",
                 "MaterialSymbolsOutlined.ttf", "MaterialSymbols-LICENSE.txt")


def build():
    args = [os.path.join(ROOT, "main.py"), "--name", "PS4 PKG Sender", "--onefile", "--windowed",
            "--noconfirm", "--clean", "--icon", os.path.join(ROOT, "assets", "icon.ico"),
            "--distpath", os.path.join(ROOT, "dist"),
            "--workpath", os.path.join(ROOT, "build"), "--specpath", os.path.join(ROOT, "build")]
    for name in BUNDLED_ASSETS:
        args += ["--add-data", f"{os.path.join(ROOT, 'assets', name)}{os.pathsep}assets"]
    for name in BUNDLED_FONTS:
        args += ["--add-data",
                 f"{os.path.join(ROOT, 'assets', 'fonts', name)}{os.pathsep}assets/fonts"]
    PyInstaller.__main__.run(args + sys.argv[1:])


if __name__ == "__main__":
    build()
