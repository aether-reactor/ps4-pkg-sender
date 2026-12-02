import ftplib
import json
import os
import re
import socket
import urllib.request

SPLIT_RE = re.compile(r"^(.*)_(\d+)\.pkg$", re.I)

GOLDHEN_FTP_PORT = 2121
GOLDHEN_PKG_DIR = "/data/pkg"


def local_ip_for(target):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((target, 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def send_install(ps4_host, ps4_port, urls, timeout=20):
    body = json.dumps({"type": "direct", "packages": list(urls)}).encode()
    req = urllib.request.Request(
        f"http://{ps4_host}:{ps4_port}/api/install",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode(errors="replace")


def send_to_goldhen_folder(ps4_host, paths, remote_dir=GOLDHEN_PKG_DIR, progress_cb=None,
                           port=GOLDHEN_FTP_PORT, timeout=10):
    ftp = ftplib.FTP(timeout=timeout)
    try:
        ftp.connect(ps4_host, port)
        ftp.login()
        _ensure_remote_dir(ftp, remote_dir)
        ftp.cwd(remote_dir)
        for path in paths:
            _upload_one(ftp, path, progress_cb)
    finally:
        try:
            ftp.quit()
        except ftplib.all_errors:
            ftp.close()


def _ensure_remote_dir(ftp, remote_dir):
    path = ""
    for part in [p for p in remote_dir.strip("/").split("/") if p]:
        path += "/" + part
        try:
            ftp.mkd(path)
        except ftplib.error_perm:
            pass


def _upload_one(ftp, path, progress_cb):
    name = os.path.basename(path)
    total = os.path.getsize(path)
    sent = 0

    def on_block(block):
        nonlocal sent
        sent += len(block)
        if progress_cb:
            progress_cb(name, sent, total)

    with open(path, "rb") as f:
        ftp.storbinary(f"STOR {name}", f, callback=on_block)


def is_reachable(host, port, timeout=1.5):
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


def group_split_parts(paths):
    groups, index = [], {}
    for p in paths:
        m = SPLIT_RE.match(os.path.basename(p))
        if m:
            key = (os.path.dirname(p), m.group(1).lower())
            if key not in index:
                index[key] = []
                groups.append(index[key])
            index[key].append((int(m.group(2)), p))
        else:
            groups.append([(0, p)])
    return [[p for _, p in sorted(g)] for g in groups]


def split_part_index(path):
    m = SPLIT_RE.match(os.path.basename(path))
    return int(m.group(2)) if m else None
