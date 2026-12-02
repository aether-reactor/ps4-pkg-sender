import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote

CHUNK_SIZE = 1 << 16
RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")


def parse_range(header, size):
    start, end = 0, size - 1
    m = RANGE_RE.match((header or "").strip())
    if not m or not (m.group(1) or m.group(2)):
        return start, end, False
    if m.group(1):
        start = int(m.group(1))
        if m.group(2):
            end = min(int(m.group(2)), size - 1)
    else:
        start = max(size - int(m.group(2)), 0)
    if start >= size or start > end:
        return None
    return start, end, True


class FileRegistry:
    def __init__(self):
        self._paths = {}
        self._sent = {}
        self._next_id = 1
        self._lock = threading.Lock()

    def register(self, path):
        with self._lock:
            for file_id, known in self._paths.items():
                if known == path:
                    return file_id
            file_id = self._next_id
            self._next_id += 1
            self._paths[file_id] = path
            self._sent[file_id] = 0
            return file_id

    def path_for(self, file_id):
        with self._lock:
            return self._paths.get(file_id)

    def count_sent(self, file_id, n):
        with self._lock:
            self._sent[file_id] = self._sent.get(file_id, 0) + n

    def bytes_sent(self, file_id):
        with self._lock:
            return self._sent.get(file_id, 0)

    def reset_count(self, file_id):
        with self._lock:
            self._sent[file_id] = 0


def make_handler(registry):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_GET(self):
            self._respond(include_body=True)

        def do_HEAD(self):
            self._respond(include_body=False)

        def _resolve(self):
            first = self.path.split("?")[0].lstrip("/").split("/", 1)[0]
            try:
                file_id = int(first)
            except ValueError:
                return None, None
            path = registry.path_for(file_id)
            if not path or not os.path.isfile(path):
                return None, None
            return file_id, path

        def _respond(self, include_body):
            file_id, path = self._resolve()
            if path is None:
                self.send_error(404)
                return
            size = os.path.getsize(path)
            span = parse_range(self.headers.get("Range"), size)
            if span is None:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            start, end, partial = span
            length = end - start + 1
            self.send_response(206 if partial else 200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(length))
            if partial:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if include_body:
                self._stream(file_id, path, start, length)

        def _stream(self, file_id, path, start, length):
            try:
                with open(path, "rb") as f:
                    f.seek(start)
                    left = length
                    while left > 0:
                        chunk = f.read(min(CHUNK_SIZE, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        registry.count_sent(file_id, len(chunk))
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    return Handler


class PkgServer:
    def __init__(self, port):
        self.registry = FileRegistry()
        self.httpd = ThreadingHTTPServer(("0.0.0.0", port), make_handler(self.registry))
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self):
        self.thread.start()

    def publish(self, path, host):
        file_id = self.registry.register(path)
        return file_id, f"http://{host}:{self.port}/{file_id}/{quote(os.path.basename(path))}"
