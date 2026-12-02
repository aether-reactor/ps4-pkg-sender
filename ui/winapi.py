import sys

WM_DROPFILES = 0x0233
WM_COPYDATA = 0x004A
WM_COPYGLOBALDATA = 0x0049
MSGFLT_ALLOW = 1
GWLP_WNDPROC = -4
DWMWA_DARK_MODE_OLD = 19
DWMWA_DARK_MODE = 20
DWMWA_CAPTION_COLOR = 35


def prepare_process():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PS4PKGSender")
    except (AttributeError, OSError):
        pass


def style_title_bar(root, colour):
    try:
        import ctypes
        root.update()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        caption = int(colour[5:7] + colour[3:5] + colour[1:3], 16)
        for attr, value in ((DWMWA_DARK_MODE, 1), (DWMWA_DARK_MODE_OLD, 1),
                            (DWMWA_CAPTION_COLOR, caption)):
            val = ctypes.c_int(value)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
    except (AttributeError, OSError):
        pass


def declare_drop_api(ctypes, wintypes):
    user32, shell32 = ctypes.windll.user32, ctypes.windll.shell32
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    user32.SetWindowLongPtrW.restype = ctypes.c_void_p
    user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                                       wintypes.WPARAM, wintypes.LPARAM]
    user32.CallWindowProcW.restype = ctypes.c_ssize_t
    user32.ChangeWindowMessageFilterEx.argtypes = [wintypes.HWND, wintypes.UINT,
                                                   wintypes.DWORD, ctypes.c_void_p]
    shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
    shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT,
                                       wintypes.LPWSTR, wintypes.UINT]
    shell32.DragQueryFileW.restype = wintypes.UINT
    shell32.DragFinish.argtypes = [ctypes.c_void_p]
    return user32, shell32


def read_dropped_paths(ctypes, shell32, hdrop):
    paths = []
    for i in range(shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)):
        n = shell32.DragQueryFileW(hdrop, i, None, 0) + 1
        buf = ctypes.create_unicode_buffer(n)
        shell32.DragQueryFileW(hdrop, i, buf, n)
        paths.append(buf.value)
    shell32.DragFinish(hdrop)
    return paths


def enable_file_drop(widget):
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    user32, shell32 = declare_drop_api(ctypes, wintypes)
    wndproc_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT,
                                      wintypes.WPARAM, wintypes.LPARAM)
    hwnd = widget.winfo_id()
    target = {"pending": []}

    def wndproc(h, msg, wparam, lparam):
        if msg == WM_DROPFILES:
            target["pending"].append(read_dropped_paths(ctypes, shell32, wparam))
            return 0
        return user32.CallWindowProcW(target["previous"], h, msg, wparam, lparam)

    for msg in (WM_DROPFILES, WM_COPYDATA, WM_COPYGLOBALDATA):
        user32.ChangeWindowMessageFilterEx(hwnd, msg, MSGFLT_ALLOW, None)
    shell32.DragAcceptFiles(hwnd, True)
    target["callback"] = wndproc_type(wndproc)
    target["previous"] = user32.SetWindowLongPtrW(
        hwnd, GWLP_WNDPROC, ctypes.cast(target["callback"], ctypes.c_void_p))
    return target
