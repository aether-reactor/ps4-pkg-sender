<div align="center">

# <img src="assets/icon.png" height="32" alt="PS4 PKG Sender logo"> PS4 PKG Sender

</div>

A Windows app that sends `.pkg` files from your PC to a jailbroken PS4 over your local network. Drop files in, press send, and the PS4 installs them.

![PS4 PKG Sender](assets/screenshot.png)

## What it does

- Queue of packages with a progress bar per file. Add files or whole folders, or drag them onto the window.
- Split games (`Game_0.pkg`, `Game_1.pkg`, ...) are grouped and sent together.
- **Send all**, **Send selected**, or **Send selected as one game**.
- Status pill in the header shows whether the PS4 is reachable.
- **Install via GoldHEN** (the green lightning icon in the header) copies the bundled PS4 PKG Installer straight into GoldHEN's package folder over FTP. This is the first-setup step: no USB stick, and no app needed on the console yet.

![Install via GoldHEN](assets/screenshot-goldhen.png)

## Requirements

- Windows 10 or 11.
- A PS4 on GoldHEN, on the same local network as the PC.
- PS4 PKG Installer running on the console (the app can install it for you, see below).

## First setup

1. Run `PS4 PKG Sender.exe`.
2. Open **Connection settings** (the gear icon) and enter the PS4's IP address.
3. Click the green lightning icon in the header to open **Install via GoldHEN**, then press **Send PS4 PKG Installer**. The package is copied to `/data/pkg` on the console over FTP (port 2121, anonymous login). This only sends the file; it is installed in the next step.
4. On the PS4, install it from GoldHEN's own Package Installer: **Settings > Debug Settings > Package Installer**, set **Package Source** to `Hdd [hdd:/data/pkg/]`, select the package and press X.
5. Start PS4 PKG Installer from the home screen and leave it running.

The window lists the same PS4-side steps under "On the PS4, once a transfer finishes". After that, the regular **Send** buttons work.

## Sending packages

With PS4 PKG Installer running, drag `.pkg` files or folders into the window and press **Send all** or **Send selected**.

The app serves the files from your PC over HTTP and tells the installer on the console (port 12801) where to download them. The PC and the PS4 must be able to reach each other on the network, and Windows Firewall must allow the app to listen on its server port.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| PS4 IP address | 192.168.1.100 | Address of the console. |
| PS4 port | 12801 | Port PS4 PKG Installer listens on. |
| Server port | 8000 | Port this app serves files on. |
| Delay between sends (s) | 1.0 | Pause between starting transfers. |
| Max concurrent transfers | 1 | How many packages install at once. 1 matches the PS4's own installer. |

Settings are saved to `.pkg_sender.json` in your user folder.

## Building from source

Python 3.12 and PyInstaller are needed to build. The app itself uses only the standard library.

```bash
pip install pyinstaller
python build_exe.py
```

This writes `dist/PS4 PKG Sender.exe`. The installer package and fonts under `assets/` are embedded in the exe.

`assets/PS4 PKG Installer.pkg` is built from the PS4 PKG Installer project (OpenOrbis toolchain). To update it, build the installer and copy the new `.pkg` over that file before running `build_exe.py`.

## Credits

[Inter](https://github.com/rsms/inter) and [JetBrains Mono](https://www.jetbrains.com/lp/mono/) (SIL Open Font License 1.1) for text, and Google's [Material Symbols](https://github.com/google/material-design-icons) (Apache License 2.0, subset to the icons used) for icons. Each license file is in `assets/fonts/`.

PS4 PKG Installer is a fork of [njzydark/PS4RPI](https://github.com/njzydark/PS4RPI), built on [flatz/ps4_remote_pkg_installer](https://github.com/flatz/ps4_remote_pkg_installer).

## License

MIT, see `LICENSE`. The bundled installer package keeps the licenses of its own sources.

Use this only with your own console and your own software.
