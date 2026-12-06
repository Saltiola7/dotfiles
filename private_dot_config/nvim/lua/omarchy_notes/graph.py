"""Local graph transport. Only the parent Neovim process can resolve node IDs."""

import hmac
import os
import re
import secrets
import select
import signal
import sys
import tempfile
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from socket import socket
from types import FrameType


ASSETS = {
    "/": ("graph.html", "text/html; charset=utf-8"),
    "/graph.js": ("graph.js", "text/javascript; charset=utf-8"),
    "/graph.css": ("graph.css", "text/css; charset=utf-8"),
}


class GraphServer(HTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), GraphRequest)
        self.token = secrets.token_hex(32)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.timeout = 1
        self.expired = False
        self.bootstrap: Path | None = None

    def get_request(self) -> tuple[socket, tuple[str, int]]:
        connection, address = super().get_request()
        connection.settimeout(2)
        return connection, address

    def handle_error(self, request: socket, client_address: tuple[str, int]) -> None:
        # Never log request data, paths, or session tokens.
        pass

    def editor(self, command: str, limit: int) -> bytes:
        print(command, flush=True)
        if select.select([sys.stdin], [], [], 5)[0]:
            result = sys.stdin.buffer.readline(limit + 1)
            if result and len(result) <= limit and result.endswith(b"\n"):
                return result
        self.expired = True
        return b"null"


class GraphRequest(BaseHTTPRequestHandler):
    server: GraphServer

    def log_message(self, format: str, *args: object) -> None:
        pass

    def reply(self, status: int, data: bytes = b"", mime: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.headers.get("Host") != self.server.host or self.path not in ASSETS:
            self.reply(404)
            return
        filename, mime = ASSETS[self.path]
        self.reply(200, Path(__file__).with_name(filename).read_bytes(), mime)

    def do_POST(self) -> None:
        auth = self.headers.get("Authorization", "")
        if (
            self.headers.get("Host") != self.server.host
            or self.headers.get("Origin") != self.server.origin
            or not auth.isascii()
            or not hmac.compare_digest(auth, f"Bearer {self.server.token}")
            or self.headers.get("Transfer-Encoding")
        ):
            self.reply(403)
            return
        length = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,2}", length) or int(length) > 32:
            self.reply(400)
            return
        body = self.rfile.read(int(length))
        if self.path == "/snapshot" and not body:
            if self.server.bootstrap is not None:
                self.server.bootstrap.unlink(missing_ok=True)
                self.server.bootstrap = None
            result = self.server.editor("snapshot", 1024 * 1024)
            self.reply(503 if result.strip() == b"null" else 200, result)
        elif self.path == "/open" and re.fullmatch(rb"[0-9]{1,12}-[0-9]{1,4}", body):
            result = self.server.editor("open " + body.decode("ascii"), 32)
            self.reply(200 if result.strip() == b"true" else 409, result)
        else:
            self.reply(400)


def main() -> None:
    def stop(signum: int, frame: FrameType | None) -> None:
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    with GraphServer() as server:
        with tempfile.TemporaryDirectory(prefix="notes-graph-", dir=os.environ["XDG_RUNTIME_DIR"]) as directory:
            bootstrap = Path(directory) / "open.html"
            bootstrap.write_text(
                '<meta charset="utf-8"><title>Opening Notes Graph</title>'
                f'<script>location.replace("{server.origin}/#{server.token}")</script>',
                encoding="utf-8",
            )
            bootstrap.chmod(0o600)
            server.bootstrap = bootstrap
            print(f"browser {bootstrap}", flush=True)
            deadline = time.monotonic() + 1800
            while not server.expired and time.monotonic() < deadline:
                if select.select([sys.stdin], [], [], 0)[0]:
                    break
                server.handle_request()


if __name__ == "__main__":
    main()
