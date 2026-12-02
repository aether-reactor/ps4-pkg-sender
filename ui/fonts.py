import ctypes
import sys
from pathlib import Path

FILES = ("Inter.ttf", "JetBrainsMono.ttf", "MaterialSymbolsOutlined.ttf")
FR_PRIVATE = 0x10


def load_bundled(assets_dir: str) -> None:
    fonts_dir = Path(assets_dir) / "fonts"
    for name in FILES:
        path = fonts_dir / name
        if not path.exists():
            continue
        if sys.platform == "win32":
            _load_windows(path)
        elif sys.platform.startswith("linux"):
            _load_linux(path)


def _load_windows(path: Path) -> None:
    try:
        ctypes.windll.gdi32.AddFontResourceExW(str(path), FR_PRIVATE, 0)
    except (AttributeError, OSError):
        pass


def _load_linux(path: Path) -> None:
    try:
        fontconfig = ctypes.CDLL("libfontconfig.so.1")
        config = fontconfig.FcConfigGetCurrent()
        fontconfig.FcConfigAppFontAddFile(config, str(path).encode())
    except OSError:
        pass
